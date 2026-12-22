"""Stage 9 Task 37 tests for KB schema migration, chunking, indexing, and FTS5 search."""

from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest import mock

from core import config, db, memory, rag


class RagKnowledgeBaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.data_dir = Path(self.temp.name) / "data"
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.db_file = self.data_dir / "neuraxai.db"
        patcher = mock.patch.object(config, "DATA_DIR", str(self.data_dir))
        patcher.start()
        self.addCleanup(patcher.stop)
        mem_patcher = mock.patch.object(memory, "MEMORY_FILE", str(self.data_dir / "memory.json"))
        mem_patcher.start()
        self.addCleanup(mem_patcher.stop)

    def test_fresh_db_creates_v5_kb_schema(self):
        with closing(db.connect(self.db_file)) as conn:
            version = conn.execute("PRAGMA user_version").fetchone()[0]
            tables = {
                row[0]
                for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            }
        self.assertEqual(version, 5)
        self.assertTrue({"kb_documents", "kb_chunks", "kb_chunks_fts"}.issubset(tables))

    def test_v4_database_migrates_to_v5_preserving_existing_data(self):
        with closing(sqlite3.connect(self.db_file)) as conn:
            conn.execute("CREATE TABLE sessions (id INTEGER PRIMARY KEY, title TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)")
            conn.execute("CREATE TABLE messages (id INTEGER PRIMARY KEY AUTOINCREMENT, session_id INTEGER NOT NULL, role TEXT NOT NULL, content TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)")
            conn.execute("CREATE TABLE facts (key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)")
            conn.execute("CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            conn.execute("INSERT INTO sessions (id, title) VALUES (1, 'Default')")
            conn.execute("CREATE VIRTUAL TABLE message_search USING fts5(content, session_id UNINDEXED)")
            conn.execute("CREATE TABLE session_summaries (session_id INTEGER PRIMARY KEY, content TEXT NOT NULL, through_message_id INTEGER NOT NULL)")
            conn.execute("CREATE TABLE request_stats (id INTEGER PRIMARY KEY AUTOINCREMENT, model TEXT NOT NULL, first_token_ms REAL, total_ms REAL NOT NULL, tokens_per_second REAL, success INTEGER NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)")
            conn.execute("PRAGMA user_version = 4")
            conn.commit()

        with closing(db.connect(self.db_file)) as conn:
            version = conn.execute("PRAGMA user_version").fetchone()[0]
            tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        self.assertEqual(version, 5)
        self.assertIn("kb_documents", tables)
        self.assertIn("kb_chunks_fts", tables)

    def test_chunk_text_splits_paragraphs_and_oversized_tokens(self):
        self.assertEqual(rag.chunk_text("   "), [])
        text = "\n\n".join(f"Paragraph {idx} explains NeuraXAi local retrieval." for idx in range(12))
        chunks = rag.chunk_text(text, max_tokens=40, overlap_tokens=10)
        self.assertGreater(len(chunks), 1)
        long_word = "A" * 400
        long_chunks = rag.chunk_text(long_word, max_tokens=20, overlap_tokens=0)
        self.assertGreater(len(long_chunks), 1)
        self.assertEqual("".join(long_chunks), long_word)

    def test_index_search_delete_and_clear_memory(self):
        doc = rag.index_document(
            "architecture.md",
            "SQLite WAL mode improves concurrency.\n\nBandit scans Python code for security issues.",
            max_tokens=15,
            overlap_tokens=0,
        )
        self.assertEqual(doc["chunk_count"], 2)
        docs = rag.list_documents()
        self.assertEqual(len(docs), 1)
        self.assertEqual(len(rag.get_document_chunks(doc["document_id"])), 2)

        hits = rag.search_chunks_fts("Bandit security")
        self.assertEqual(len(hits), 1)
        self.assertIn("Bandit", hits[0]["content"])
        self.assertEqual(rag.search_chunks_fts("C++ (syntax)"), [])

        self.assertTrue(rag.delete_document(doc["document_id"]))
        self.assertEqual(rag.list_documents(), [])
        self.assertEqual(rag.search_chunks_fts("Bandit"), [])

        rag.index_document("temp.txt", "SECRET-KB-TOKEN-991")
        memory.clear_memory()
        self.assertEqual(rag.list_documents(), [])
        raw_bytes = b"".join(p.read_bytes() for p in self.data_dir.glob("neuraxai.db*") if p.is_file())
        self.assertNotIn(b"SECRET-KB-TOKEN-991", raw_bytes)


if __name__ == "__main__":
    unittest.main()
