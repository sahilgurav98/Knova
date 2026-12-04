# backend/app/routes/documents.py
import os
import uuid
from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from werkzeug.utils import secure_filename
from ..ai.rag import get_vector_store_manager
from ..document_processing import pipeline
from ..extensions import db
from ..models import Document

docs_bp = Blueprint("documents", __name__)
ALLOWED_EXTENSIONS = {"pdf", "ppt", "pptx", "docx", "txt", "png", "jpg", "jpeg"}


@docs_bp.post("/upload")
@jwt_required()
def upload_document():
    user_id = int(get_jwt_identity())
    if "file" not in request.files:
        return jsonify({"error": "VALIDATION_ERROR", "message": "No file field provided."}), 400

    file = request.files["file"]
    if not file or not file.filename:
        return jsonify({"error": "VALIDATION_ERROR", "message": "No selected file."}), 400

    safe_name = secure_filename(file.filename)
    if "." not in safe_name:
        return jsonify({"error": "VALIDATION_ERROR", "message": "File must have an extension."}), 400

    ext = safe_name.rsplit(".", 1)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        return jsonify({
            "error": "UNSUPPORTED_FILE_TYPE",
            "message": f"Unsupported file type '.{ext}'. Allowed: PDF, PPT, PPTX, DOCX, TXT, PNG, JPG, JPEG.",
        }), 400

    user_dir = os.path.join(current_app.config["UPLOAD_STORAGE_DIR"], f"user_{user_id}")
    os.makedirs(user_dir, exist_ok=True)
    disk_name = f"{uuid.uuid4().hex}_{safe_name}"
    full_path = os.path.join(user_dir, disk_name)
    file.save(full_path)

    file_size = os.path.getsize(full_path)
    max_bytes = current_app.config["MAX_UPLOAD_SIZE_MB"] * 1024 * 1024
    if file_size <= 0:
        os.remove(full_path)
        return jsonify({"error": "VALIDATION_ERROR", "message": "Uploaded file is empty."}), 400
    if file_size > max_bytes:
        os.remove(full_path)
        return jsonify({
            "error": "FILE_TOO_LARGE",
            "message": f"File exceeds {current_app.config['MAX_UPLOAD_SIZE_MB']} MB limit.",
        }), 400

    doc = Document(
        user_id=user_id,
        filename=safe_name,
        file_path=full_path,
        file_type=ext,
        file_size_bytes=file_size,
        status="uploaded",
    )
    db.session.add(doc)
    db.session.commit()

    pipeline.enqueue_document_processing(doc.id)
    return jsonify({"document": doc.to_dict()}), 201


@docs_bp.get("")
@jwt_required()
def list_documents():
    user_id = int(get_jwt_identity())
    docs = Document.query.filter_by(user_id=user_id).order_by(Document.created_at.desc()).all()
    return jsonify({"documents": [d.to_dict() for d in docs]})


@docs_bp.get("/<int:doc_id>")
@jwt_required()
def get_document(doc_id: int):
    user_id = int(get_jwt_identity())
    doc = Document.query.filter_by(id=doc_id, user_id=user_id).first()
    if not doc:
        return jsonify({"error": "NOT_FOUND", "message": "Document not found."}), 404
    return jsonify({"document": doc.to_dict()})


@docs_bp.get("/<int:doc_id>/status")
@jwt_required()
def get_document_status(doc_id: int):
    user_id = int(get_jwt_identity())
    doc = Document.query.filter_by(id=doc_id, user_id=user_id).first()
    if not doc:
        return jsonify({"error": "NOT_FOUND", "message": "Document not found."}), 404
    return jsonify({
        "id": doc.id,
        "status": doc.status,
        "chunk_count": doc.chunk_count,
        "error_message": doc.error_message,
    })


@docs_bp.post("/<int:doc_id>/retry")
@jwt_required()
def retry_document(doc_id: int):
    user_id = int(get_jwt_identity())
    doc = Document.query.filter_by(id=doc_id, user_id=user_id).first()
    if not doc:
        return jsonify({"error": "NOT_FOUND", "message": "Document not found."}), 404
    doc.status = "uploaded"
    doc.error_message = None
    db.session.commit()
    pipeline.enqueue_document_processing(doc.id)
    return jsonify({"document": doc.to_dict()})


@docs_bp.delete("/<int:doc_id>")
@jwt_required()
def delete_document(doc_id: int):
    user_id = int(get_jwt_identity())
    doc = Document.query.filter_by(id=doc_id, user_id=user_id).first()
    if not doc:
        return jsonify({"error": "NOT_FOUND", "message": "Document not found."}), 404

    try:
        get_vector_store_manager().delete_document_vectors(user_id=user_id, document_id=doc.id)
    except Exception:
        pass

    if doc.file_path and os.path.exists(doc.file_path):
        try:
            os.remove(doc.file_path)
        except OSError:
            pass

    db.session.delete(doc)
    db.session.commit()
    return jsonify({"deleted": True, "id": doc_id})
