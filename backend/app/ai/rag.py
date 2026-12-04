import json
import os
from threading import Lock
import chromadb
from flask import current_app
from ..models import Document
from ..utils.resilience import AIServiceError
from .providers.embedding_provider import get_embedding_provider

_CHROMA_LOCK = Lock()
_STORE_CACHE: dict[tuple[str, str, str, str], "VectorStoreManager"] = {}


class VectorStoreManager:
    def __init__(self, persist_dir: str, collection_name: str, provider_name: str, model_name: str):
        os.makedirs(persist_dir, exist_ok=True)
        self.persist_dir = persist_dir
        self.collection_name = collection_name
        self.provider_name = provider_name
        self.model_name = model_name
        self._client = chromadb.PersistentClient(path=persist_dir)
        self._collection = self._client.get_or_create_collection(name=collection_name)

    def _meta_file_path(self) -> str:
        return os.path.join(self.persist_dir, f"{self.collection_name}_embedding_meta.json")

    def _read_stored_meta(self) -> dict | None:
        path = self._meta_file_path()
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        meta = self._collection.metadata or {}
        if meta.get("embedding_provider") and meta.get("embedding_model"):
            return {
                "embedding_provider": meta.get("embedding_provider"),
                "embedding_model": meta.get("embedding_model"),
                "dimension": meta.get("dimension"),
            }
        return None

    def _write_stored_meta(self, dimension: int) -> None:
        payload = {
            "embedding_provider": self.provider_name,
            "embedding_model": self.model_name,
            "dimension": dimension,
        }
        with open(self._meta_file_path(), "w", encoding="utf-8") as f:
            json.dump(payload, f)

    def ensure_compatible_embedding_model(self, query_dimension: int | None = None) -> None:
        stored = self._read_stored_meta()
        if not stored:
            return
        if (
            stored.get("embedding_provider") != self.provider_name
            or stored.get("embedding_model") != self.model_name
        ):
            raise AIServiceError(
                f"Embedding model mismatch: collection uses ({stored.get('embedding_provider')}/{stored.get('embedding_model')}), "
                f"but configuration specifies ({self.provider_name}/{self.model_name}). Re-embed documents before querying.",
                status_code=409,
                error_code="EMBEDDING_MODEL_MISMATCH",
            )
        if query_dimension is not None and stored.get("dimension") and int(stored["dimension"]) != int(query_dimension):
            raise AIServiceError(
                f"Embedding dimension mismatch: expected {stored['dimension']}, got {query_dimension}.",
                status_code=409,
                error_code="EMBEDDING_DIMENSION_MISMATCH",
            )

    def add_document_chunks(
        self,
        user_id: int,
        document_id: int,
        document_name: str,
        chunks: list[dict],
    ) -> int:
        if not chunks:
            return 0
        emb_provider = get_embedding_provider()
        texts = [c["text"] for c in chunks]
        vectors = emb_provider.embed_documents(texts)
        dim = len(vectors[0])

        with _CHROMA_LOCK:
            self.ensure_compatible_embedding_model(query_dimension=dim)
            self._write_stored_meta(dimension=dim)

            ids = [f"u{user_id}_d{document_id}_c{c['chunk_index']}" for c in chunks]
            metadatas = [
                {
                    "user_id": int(user_id),
                    "document_id": int(document_id),
                    "document_name": document_name,
                    "page_number": int(c["page_number"]) if c.get("page_number") is not None else -1,
                    "section": str(c.get("section") or "General"),
                    "chunk_id": f"u{user_id}_d{document_id}_c{c['chunk_index']}",
                    "embedding_provider": self.provider_name,
                    "embedding_model": self.model_name,
                }
                for c in chunks
            ]
            self._collection.upsert(ids=ids, embeddings=vectors, documents=texts, metadatas=metadatas)
        return len(ids)

    def delete_document_vectors(self, user_id: int, document_id: int) -> None:
        with _CHROMA_LOCK:
            self._collection.delete(
                where={
                    "$and": [
                        {"user_id": {"$eq": int(user_id)}},
                        {"document_id": {"$eq": int(document_id)}},
                    ]
                }
            )

    def search_user_documents(
        self,
        user_id: int,
        query: str,
        top_k: int = 5,
        document_id: int | None = None,
    ) -> list[dict]:
        ready_docs = Document.query.filter_by(user_id=user_id, status="ready").all()
        ready_doc_ids = {d.id for d in ready_docs}
        if not ready_doc_ids:
            return []
        if document_id is not None and document_id not in ready_doc_ids:
            return []

        emb_provider = get_embedding_provider()
        query_vec = emb_provider.embed_query(query)
        self.ensure_compatible_embedding_model(query_dimension=len(query_vec))

        where_filter = (
            {"$and": [{"user_id": {"$eq": int(user_id)}}, {"document_id": {"$eq": int(document_id)}}]}
            if document_id is not None
            else {"user_id": {"$eq": int(user_id)}}
        )

        with _CHROMA_LOCK:
            total_count = self._collection.count()
            if total_count == 0:
                return []
            results = self._collection.query(
                query_embeddings=[query_vec],
                n_results=min(top_k, total_count),
                where=where_filter,
                include=["documents", "metadatas", "distances"],
            )

        docs_list = (results.get("documents") or [[]])[0]
        metas_list = (results.get("metadatas") or [[]])[0]
        dists_list = (results.get("distances") or [[]])[0]

        items: list[dict] = []
        for idx, text in enumerate(docs_list):
            meta = metas_list[idx] if idx < len(metas_list) else {}
            if int(meta.get("user_id", -1)) != int(user_id):
                continue
            if int(meta.get("document_id", -1)) not in ready_doc_ids:
                continue
            page_val = meta.get("page_number")
            items.append({
                "chunk_id": meta.get("chunk_id", f"chunk_{idx}"),
                "document_id": meta.get("document_id"),
                "document_name": meta.get("document_name", "Uploaded Document"),
                "page_number": page_val if isinstance(page_val, int) and page_val > 0 else None,
                "section": meta.get("section") or None,
                "content": text,
                "distance": dists_list[idx] if idx < len(dists_list) else None,
            })
        return items


def get_vector_store_manager() -> VectorStoreManager:
    persist_dir = os.path.abspath(current_app.config["CHROMA_PERSIST_DIRECTORY"])
    collection_name = current_app.config["CHROMA_COLLECTION"]
    provider_name = current_app.config["EMBEDDING_PROVIDER"]
    model_name = current_app.config["EMBEDDING_MODEL"]
    cache_key = (persist_dir, collection_name, provider_name, model_name)
    with _CHROMA_LOCK:
        mgr = _STORE_CACHE.get(cache_key)
        if mgr is None:
            mgr = VectorStoreManager(
                persist_dir=persist_dir,
                collection_name=collection_name,
                provider_name=provider_name,
                model_name=model_name,
            )
            _STORE_CACHE[cache_key] = mgr
        return mgr