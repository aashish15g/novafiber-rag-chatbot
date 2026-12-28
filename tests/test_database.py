import sqlite3

from app.config import Settings
from app.db.database import Database
from app.db.documents import DocumentRepository
from app.db.users import UserRepository


def test_legacy_sqlite_records_are_preserved(tmp_path):
    path = tmp_path / "app.sqlite3"
    with sqlite3.connect(path) as db:
        db.executescript("""
            CREATE TABLE documents (
                document_id TEXT PRIMARY KEY, filename TEXT NOT NULL,
                storage_path TEXT NOT NULL, file_sha256 TEXT NOT NULL,
                uploaded_at TEXT NOT NULL, status TEXT NOT NULL,
                chunk_count INTEGER NOT NULL DEFAULT 0, error TEXT,
                metadata_json TEXT NOT NULL DEFAULT '{}'
            );
            CREATE INDEX documents_hash ON documents(file_sha256);
            CREATE TABLE users (
                user_id TEXT PRIMARY KEY, email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('admin', 'user')),
                created_at TEXT NOT NULL
            );
            INSERT INTO documents VALUES ('doc1','policy.pdf','doc1.pdf','hash',
                '2026-10-08','ready',5,NULL,'{"company":"NovaFiber"}');
            INSERT INTO users VALUES ('user1','user@example.com','existing-hash','user','2026-10-08');
        """)
    settings = Settings(_env_file=None, data_dir=tmp_path)
    database = Database(settings.database_url)
    try:
        documents = DocumentRepository(database)
        users = UserRepository(database)
        assert documents.get("doc1")["metadata"] == {"company": "NovaFiber"}
        assert documents.duplicate("hash")["chunk_count"] == 5
        assert users.by_email("USER@example.com")["user_id"] == "user1"
        documents.update("doc1", "ready", 6)
        assert documents.get("doc1")["chunk_count"] == 6
        users.create("new@example.com", "test-hash")
        assert users.by_email("new@example.com") is not None
    finally:
        database.close()
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT chunk_count FROM documents WHERE document_id='doc1'").fetchone() == (6,)
        assert db.execute("SELECT COUNT(*) FROM users").fetchone() == (2,)


def test_database_url_can_be_overridden(tmp_path):
    settings = Settings(_env_file=None, data_dir=tmp_path,
                        database_url="postgresql+psycopg://user:password@localhost/nova")
    assert settings.database_url == "postgresql+psycopg://user:password@localhost/nova"
