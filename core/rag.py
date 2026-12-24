"""Local Knowledge Base chunking, SQLite FTS5 indexing, and management for Stage 9."""

from contextlib import closing
import hashlib
import json
import math
import re
import sqlite3

from core import db, llm, memory
from core.tokens import estimate_tokens
from engines.base import EngineError


def _split_oversized_unit(unit, max_tokens):
    """Split a single long paragraph or token into slices within max_tokens."""
    pieces = []
    start = 0
    while start < len(unit):
        low, high = start + 1, len(unit)
        best = start + 1
        while low <= high:
            mid = (low + high) // 2
            if estimate_tokens(unit[start:mid]) <= max_tokens:
                best = mid
                low = mid + 1
            else:
                high = mid - 1
        pieces.append(unit[start:best])
        start = best
    return pieces


def chunk_text(text, *, max_tokens=220, overlap_tokens=30):
    """Split document text into bounded chunks with optional trailing overlap."""
    if not isinstance(text, str) or not text.strip():
        return []
    if max_tokens < 1:
        raise ValueError("max_tokens must be positive")
    if overlap_tokens < 0 or overlap_tokens >= max_tokens:
        raise ValueError("overlap_tokens must be between 0 and max_tokens - 1")

    paragraphs = [" ".join(part.split()) for part in text.splitlines() if part.strip()]
    units = []
    for para in paragraphs:
        if estimate_tokens(para) <= max_tokens:
            units.append(para)
        else:
            units.extend(_split_oversized_unit(para, max_tokens))

    chunks = []
    current = []
    for unit in units:
        candidate = "\n".join([*current, unit]) if current else unit
        if estimate_tokens(candidate) <= max_tokens:
            current.append(unit)
            continue
        if current:
            chunks.append("\n".join(current))
            overlap = []
            for prev in reversed(current):
                trial = "\n".join([prev, *overlap]) if overlap else prev
                if estimate_tokens(trial) <= overlap_tokens:
                    overlap.insert(0, prev)
                else:
                    break
            while overlap and estimate_tokens("\n".join([*overlap, unit])) > max_tokens:
                overlap.pop(0)
            current = [*overlap, unit]
        else:
            current = [unit]

    if current:
        chunks.append("\n".join(current))
    return chunks


def _compute_embeddings(texts, embedder=None):
    """Return list of embedding vectors or None when embeddings are unavailable."""
    if not texts:
        return []
    fn = llm.embed_texts if embedder is None else embedder
    try:
        vectors = fn(texts)
    except EngineError:
        return None
    if not isinstance(vectors, list) or len(vectors) != len(texts):
        return None
    return vectors


def cosine_similarity(vec_a, vec_b):
    """Compute cosine similarity between two numeric vectors without external libs."""
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def index_document(filename, text, *, max_tokens=220, overlap_tokens=30, embedder=None, user_id=1):
    """Chunk, optionally embed, and store a document in the local SQLite Knowledge Base."""
    if not isinstance(filename, str) or not filename.strip():
        raise ValueError("filename must not be empty")
    chunks = chunk_text(text, max_tokens=max_tokens, overlap_tokens=overlap_tokens)
    if not chunks:
        raise ValueError("document contains no indexable text")
    source_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
    vectors = _compute_embeddings(chunks, embedder=embedder)

    with memory._WRITE_LOCK, closing(db.connect(memory.db_path(), memory.MEMORY_FILE)) as conn:
        conn.execute("BEGIN IMMEDIATE")
        try:
            cursor = conn.execute(
                "INSERT INTO kb_documents (user_id, filename, source_hash, chunk_count) VALUES (?, ?, ?, ?)",
                (user_id, filename.strip(), source_hash, len(chunks)),
            )
            doc_id = cursor.lastrowid
            conn.executemany(
                "INSERT INTO kb_chunks (document_id, chunk_index, content, token_estimate, embedding) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    (
                        doc_id,
                        idx,
                        chunk,
                        estimate_tokens(chunk),
                        json.dumps(vectors[idx]) if vectors is not None else None,
                    )
                    for idx, chunk in enumerate(chunks)
                ),
            )
            conn.execute("COMMIT")
        except BaseException:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
    return {
        "document_id": doc_id,
        "filename": filename.strip(),
        "source_hash": source_hash,
        "chunk_count": len(chunks),
        "embedded": vectors is not None,
    }


def list_documents(user_id=1):
    """Return indexed Knowledge Base documents ordered newest first."""
    with closing(db.connect(memory.db_path(), memory.MEMORY_FILE)) as conn:
        rows = conn.execute(
            "SELECT id, filename, source_hash, chunk_count, created_at FROM kb_documents WHERE user_id = ? ORDER BY id DESC",
            (user_id,),
        ).fetchall()
    return [
        {
            "id": doc_id,
            "filename": filename,
            "source_hash": source_hash,
            "chunk_count": chunk_count,
            "created_at": created_at,
        }
        for doc_id, filename, source_hash, chunk_count, created_at in rows
    ]


def get_document_chunks(document_id, user_id=None):
    """Return ordered chunks for one Knowledge Base document."""
    with closing(db.connect(memory.db_path(), memory.MEMORY_FILE)) as conn:
        if user_id is None:
            rows = conn.execute(
                "SELECT id, chunk_index, content, token_estimate FROM kb_chunks WHERE document_id = ? ORDER BY chunk_index",
                (document_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT kb_chunks.id, kb_chunks.chunk_index, kb_chunks.content, kb_chunks.token_estimate
                FROM kb_chunks
                JOIN kb_documents ON kb_documents.id = kb_chunks.document_id
                WHERE kb_chunks.document_id = ? AND kb_documents.user_id = ?
                ORDER BY kb_chunks.chunk_index
                """,
                (document_id, user_id),
            ).fetchall()
    return [
        {
            "id": chunk_id,
            "chunk_index": chunk_index,
            "content": content,
            "token_estimate": token_estimate,
        }
        for chunk_id, chunk_index, content, token_estimate in rows
    ]


def delete_document(document_id, user_id=None):
    """Delete a Knowledge Base document, purge FTS segments, and checkpoint WAL."""
    with memory._WRITE_LOCK, closing(db.connect(memory.db_path(), memory.MEMORY_FILE)) as conn:
        if user_id is None:
            cursor = conn.execute("DELETE FROM kb_documents WHERE id = ?", (document_id,))
        else:
            cursor = conn.execute(
                "DELETE FROM kb_documents WHERE id = ? AND user_id = ?",
                (document_id, user_id),
            )
        if cursor.rowcount == 1:
            db.purge_search_index(conn)
            db.checkpoint_wal(conn)
    return cursor.rowcount == 1


_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does",
    "for", "from", "how", "in", "is", "it", "of", "on", "or", "that", "the",
    "this", "to", "was", "what", "when", "where", "which", "who", "why", "with",
}


def _fts_or_query(query):
    """Build a safe FTS5 OR query from plain words so natural questions match relevant chunks."""
    words = re.findall(r"[A-Za-z0-9_]+|[^\x00-\x7f\s.,!?;:\"'()\[\]{}]+", query or "")
    terms = [f'"{w}"*' for w in words if len(w) >= 2 and w.lower() not in _STOPWORDS]
    if not terms:
        terms = [f'"{w}"*' for w in words if len(w) >= 2]
    return " OR ".join(terms[:12])


def search_chunks_fts(query, *, limit=5, user_id=None):
    """Search Knowledge Base chunks safely using FTS5 plain-word matching."""
    fts_query = _fts_or_query(query)
    if not fts_query or limit < 1:
        return []
    with closing(db.connect(memory.db_path(), memory.MEMORY_FILE)) as conn:
        try:
            sql = """
                SELECT
                    kb_chunks.id,
                    kb_chunks.document_id,
                    kb_documents.filename,
                    kb_chunks.chunk_index,
                    kb_chunks.content,
                    kb_chunks.token_estimate
                FROM kb_chunks_fts
                JOIN kb_chunks ON kb_chunks.id = kb_chunks_fts.rowid
                JOIN kb_documents ON kb_documents.id = kb_chunks.document_id
                WHERE kb_chunks_fts MATCH ?
            """
            params = [fts_query]
            if user_id is not None:
                sql += " AND kb_documents.user_id = ?"
                params.append(user_id)
            sql += " ORDER BY rank LIMIT ?"
            params.append(limit)
            rows = conn.execute(sql, tuple(params)).fetchall()
        except sqlite3.OperationalError:
            return []
    return [
        {
            "chunk_id": chunk_id,
            "document_id": document_id,
            "filename": filename,
            "chunk_index": chunk_index,
            "content": content,
            "token_estimate": token_estimate,
        }
        for chunk_id, document_id, filename, chunk_index, content, token_estimate in rows
    ]


def search_kb(query, *, limit=5, embedder=None, user_id=None):
    """Retrieve relevant Knowledge Base chunks using hybrid vector + FTS5 scoring."""
    if not isinstance(query, str) or not query.strip() or limit < 1:
        return []
    fts_hits = search_chunks_fts(query, limit=max(limit * 3, 10), user_id=user_id)
    candidates = {}
    for rank_idx, item in enumerate(fts_hits):
        fts_score = 1.0 / (rank_idx + 1)
        candidates[item["chunk_id"]] = {
            **item,
            "score": fts_score * 0.4,
            "match_type": "fts",
        }

    query_vecs = _compute_embeddings([query.strip()], embedder=embedder)
    if query_vecs:
        q_vec = query_vecs[0]
        with closing(db.connect(memory.db_path(), memory.MEMORY_FILE)) as conn:
            sql = """
                SELECT
                    kb_chunks.id,
                    kb_chunks.document_id,
                    kb_documents.filename,
                    kb_chunks.chunk_index,
                    kb_chunks.content,
                    kb_chunks.token_estimate,
                    kb_chunks.embedding
                FROM kb_chunks
                JOIN kb_documents ON kb_documents.id = kb_chunks.document_id
                WHERE kb_chunks.embedding IS NOT NULL
            """
            params = []
            if user_id is not None:
                sql += " AND kb_documents.user_id = ?"
                params.append(user_id)
            rows = conn.execute(sql, tuple(params)).fetchall()
        for chunk_id, doc_id, filename, chunk_index, content, token_estimate, raw_emb in rows:
            try:
                vec = json.loads(raw_emb)
            except (TypeError, json.JSONDecodeError):
                continue
            sim = cosine_similarity(q_vec, vec)
            if sim <= 0.0:
                continue
            if chunk_id in candidates:
                candidates[chunk_id]["score"] += sim * 0.6
                candidates[chunk_id]["match_type"] = "hybrid"
            else:
                candidates[chunk_id] = {
                    "chunk_id": chunk_id,
                    "document_id": doc_id,
                    "filename": filename,
                    "chunk_index": chunk_index,
                    "content": content,
                    "token_estimate": token_estimate,
                    "score": sim * 0.6,
                    "match_type": "vector",
                }

    ranked = sorted(candidates.values(), key=lambda item: item["score"], reverse=True)
    return ranked[:limit]


def format_kb_context(hits, *, max_tokens=1024):
    """Format retrieved KB chunks with source citations within a token budget."""
    if not hits or max_tokens < 1:
        return ""
    blocks = []
    used_tokens = 0
    for item in hits:
        block = f"[Source: {item['filename']}, chunk #{item['chunk_index'] + 1}]\n{item['content']}"
        tokens = estimate_tokens(block)
        if blocks and used_tokens + tokens > max_tokens:
            break
        if not blocks and tokens > max_tokens:
            blocks.append(block[: max(1, max_tokens * 3)])
            break
        blocks.append(block)
        used_tokens += tokens
    return "\n\n".join(blocks)
