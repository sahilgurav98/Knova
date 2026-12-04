import os
from threading import Thread
from flask import current_app
from langchain_text_splitters import RecursiveCharacterTextSplitter
from ..ai.rag import get_vector_store_manager
from ..extensions import db
from ..models import Document, utcnow
from ..utils.resilience import AIServiceError
from .extractors import extract_document_pages


def chunk_pages(pages, chunk_size: int = 900, chunk_overlap: int = 150) -> list[dict]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    chunks: list[dict] = []
    idx = 0
    for page in pages:
        if not page.text.strip():
            continue
        splits = splitter.split_text(page.text)
        for piece in splits:
            cleaned = piece.strip()
            if not cleaned:
                continue
            chunks.append({
                "chunk_index": idx,
                "text": cleaned,
                "page_number": page.page_number,
                "section": page.section or "General",
            })
            idx += 1
    return chunks


def process_document_job(app, document_id: int) -> None:
    with app.app_context():
        doc = db.session.get(Document, document_id)
        if not doc:
            return
        try:
            doc.status = "processing"
            doc.error_message = None
            doc.updated_at = utcnow()
            db.session.commit()

            rag_mgr = get_vector_store_manager()
            rag_mgr.ensure_compatible_embedding_model()

            from ..ai.providers.vision_provider import get_vision_provider

            vision = get_vision_provider() if current_app.config.get("GEMINI_API_KEY") else None
            pages = extract_document_pages(doc.file_path, doc.file_type, vision_provider=vision)
            if not pages:
                raise AIServiceError(
                    "No readable text or content could be extracted from this file.",
                    status_code=422,
                    error_code="EMPTY_EXTRACTION",
                )

            chunks = chunk_pages(pages)
            if not chunks:
                raise AIServiceError("Document produced zero chunks.", status_code=422, error_code="EMPTY_CHUNKS")

            rag_mgr.delete_document_vectors(user_id=doc.user_id, document_id=doc.id)
            stored_count = rag_mgr.add_document_chunks(
                user_id=doc.user_id,
                document_id=doc.id,
                document_name=doc.filename,
                chunks=chunks,
            )

            doc.chunk_count = stored_count
            doc.embedding_provider = current_app.config.get("EMBEDDING_PROVIDER")
            doc.embedding_model = current_app.config.get("EMBEDDING_MODEL")
            doc.extracted_summary = pages[0].text[:600]
            doc.status = "ready"
            doc.error_message = None
            doc.updated_at = utcnow()
            db.session.commit()
        except Exception as exc:
            db.session.rollback()
            failed_doc = db.session.get(Document, document_id)
            if failed_doc:
                failed_doc.status = "failed"
                failed_doc.error_message = getattr(exc, "message", None) or "Document processing failed."
                failed_doc.updated_at = utcnow()
                db.session.commit()


def enqueue_document_processing(document_id: int) -> None:
    """Runs ingestion asynchronously in a background daemon thread so HTTP requests return promptly."""
    app_obj = current_app._get_current_object()
    worker = Thread(target=process_document_job, args=(app_obj, document_id), daemon=True)
    worker.start()