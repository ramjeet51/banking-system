import uuid
from pathlib import Path

from app.core.config import get_settings
from app.core.exceptions import BusinessRuleError, NotFoundError
from app.core.security import FieldCipher
from app.models import Document
from app.repositories.repositories import DocumentRepository, LoanRepository
from app.services.base import BaseService

SIGNATURES = {b"%PDF-": "application/pdf", b"\x89PNG\r\n\x1a\n": "image/png",
              b"\xff\xd8\xff": "image/jpeg"}
KINDS = {"identity", "address_proof", "income_proof", "property_papers", "vehicle_quotation",
         "admission_letter"}


class DocumentService(BaseService):
    """Files are type-checked by content, encrypted at rest and stored under random names."""

    def __init__(self, db, ctx=None):
        super().__init__(db, ctx)
        self.repo = DocumentRepository(db)

    def upload(self, customer_id: int, kind: str, filename: str, data: bytes,
               loan_id: int | None = None) -> Document:
        if kind not in KINDS:
            raise BusinessRuleError("Unknown document type")
        if not data or len(data) > get_settings().MAX_UPLOAD_BYTES:
            raise BusinessRuleError("File is empty or too large")
        content_type = next((t for sig, t in SIGNATURES.items() if data.startswith(sig)), None)
        if content_type is None:
            raise BusinessRuleError("Only PDF, PNG and JPEG files are accepted")
        if loan_id is not None:
            LoanRepository(self.db).require_owned(loan_id, customer_id)
        if self.repo.count(Document.customer_id == customer_id) >= 50:
            raise BusinessRuleError("Document limit reached")
        key = uuid.uuid4().hex
        directory = Path(get_settings().UPLOAD_DIR)
        directory.mkdir(parents=True, exist_ok=True)
        (directory / key).write_bytes(FieldCipher.encrypt_bytes(data))
        safe_name = "".join(c for c in Path(filename).name if c.isalnum() or c in " ._-")[:200]
        document = self.repo.add(Document(customer_id=customer_id, loan_id=loan_id, kind=kind,
                                          filename=safe_name or "document",
                                          content_type=content_type, storage_key=key))
        self.audit.record(customer_id, "document.uploaded", "document", document.id, kind=kind)
        self.commit()
        return document

    def list_for(self, customer_id: int) -> list[Document]:
        return self.repo.list(Document.customer_id == customer_id)

    def read(self, document_id: int, viewer_id: int, is_staff: bool) -> tuple[Document, bytes]:
        document = self.repo.require(document_id)
        if not is_staff and document.customer_id != viewer_id:
            raise NotFoundError("Document not found")
        path = Path(get_settings().UPLOAD_DIR) / document.storage_key
        if not path.exists():
            raise NotFoundError("File is missing from storage")
        self.audit.record(viewer_id, "document.viewed", "document", document.id)
        self.commit()
        return document, FieldCipher.decrypt_bytes(path.read_bytes())
