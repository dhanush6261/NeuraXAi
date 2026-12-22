"""Local Knowledge Base chunking, SQLite FTS5 indexing, and management for Stage 9."""

from contextlib import closing
import hashlib
import sqlite3

from core import db, memory
from core.tokens import estimate_tokens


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


def index_document(filename, text, *, max_tokens=220, overlap_tokens=30):
    """Chunk and store a document in the local SQLite Knowledge Base."""
    if not isinstance(filename, str) or not filename.strip():
        raise ValueError("filename must not be empty")
    chunks = chunk_text(text, max_tokens=max_tokens, overlap_tokens=overlap_tokens)
    if not chunks:
        raise ValueError("document contains no indexable text")
    source_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()

    with memory._WRITE_LOCK, closing(db.connect(memory.db_path(), memory.MEMORY_FILE)) as conn:
        conn.execute("BEGIN IMMEDIATE")
        try:
            cursor = conn.execute(
                "INSERT INTO kb_documents (filename, source_hash, chunk_count) VALUES (?, ?, ?)",
                (filename.strip(), source_hash, len(chunks)),
            )
            doc_id = cursor.lastrowid
            conn.executemany(
                "INSERT INTO kb_chunks (document_id, chunk_index, content, token_estimate) VALUES (?, ?, ?, ?)",
                ((doc_id, idx, chunk, estimate_tokens(chunk)) for idx, chunk in enumerate(chunks)),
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
    }


def list_documents():
    """Return indexed Knowledge Base documents ordered newest first."""
    with closing(db.connect(memory.db_path(), memory.MEMORY_FILE)) as conn:
        rows = conn.execute(
            "SELECT id, filename, source_hash, chunk_count, created_at FROM kb_documents ORDER BY id DESC"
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


def get_document_chunks(document_id):
    """Return ordered chunks for one Knowledge Base document."""
    with closing(db.connect(memory.db_path(), memory.MEMORY_FILE)) as conn:
        rows = conn.execute(
            "SELECT id, chunk_index, content, token_estimate FROM kb_chunks WHERE document_id = ? ORDER BY chunk_index",
            (document_id,),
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


def delete_document(document_id):
    """Delete a Knowledge Base document, purge FTS segments, and checkpoint WAL."""
    with memory._WRITE_LOCK, closing(db.connect(memory.db_path(), memory.MEMORY_FILE)) as conn:
        cursor = conn.execute("DELETE FROM kb_documents WHERE id = ?", (document_id,))
        if cursor.rowcount == 1:
            db.purge_search_index(conn)
            db.checkpoint_wal(conn)
    return cursor.rowcount == 1


def search_chunks_fts(query, *, limit=5):
    """Search Knowledge Base chunks safely using FTS5 plain-word matching."""
    fts_query = memory._fts_query(query)
    if not fts_query or limit < 1:
        return []
    with closing(db.connect(memory.db_path(), memory.MEMORY_FILE)) as conn:
        try:
            rows = conn.execute(
                """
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
                ORDER BY rank
                LIMIT ?
                """,
                (fts_query, limit),
            ).fetchall()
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
