import json

from sqlalchemy import select

from app.db.models import Document


class DocumentRepository:
    """Manage document records through SQLAlchemy sessions."""

    def __init__(self, database):
        self.Session = database.Session

    @staticmethod
    def record(document):
        if document is None:
            return None
        return {
            "document_id": document.document_id,
            "filename": document.filename,
            "storage_path": document.storage_path,
            "file_sha256": document.file_sha256,
            "uploaded_at": document.uploaded_at,
            "status": document.status,
            "chunk_count": document.chunk_count,
            "error": document.error,
            "metadata": json.loads(document.metadata_json),
        }

    def all(self) -> list[dict]:
        with self.Session() as db:
            return [self.record(doc) for doc in db.scalars(
                select(Document).order_by(Document.uploaded_at.desc()))]

    def get(self, document_id: str) -> dict | None:
        with self.Session() as db:
            return self.record(db.get(Document, document_id))

    def duplicate(self, digest: str) -> dict | None:
        with self.Session() as db:
            document = db.scalars(select(Document).where(
                Document.file_sha256 == digest, Document.status == "ready")).first()
            return self.record(document)

    def insert(self, record: dict):
        fields = {key: value for key, value in record.items() if key != "metadata"}
        with self.Session.begin() as db:
            db.add(Document(**fields, metadata_json=json.dumps(record.get("metadata", {}))))

    def update(self, document_id: str, status: str, count: int = 0, error: str | None = None):
        with self.Session.begin() as db:
            document = db.get(Document, document_id)
            if document:
                document.status = status
                document.chunk_count = count
                document.error = error

    def delete(self, document_id: str):
        with self.Session.begin() as db:
            document = db.get(Document, document_id)
            if document:
                db.delete(document)
