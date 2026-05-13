from __future__ import annotations

from copy import deepcopy
from functools import lru_cache
from pathlib import Path
from uuid import uuid4

from app.core.config import settings
from app.seeds.bootstrap import build_seed_data

try:
    import firebase_admin
    from firebase_admin import credentials, firestore
    from google.cloud.firestore_v1.base_query import FieldFilter
except ImportError:  # pragma: no cover - optional at runtime
    firebase_admin = None
    credentials = None
    firestore = None
    FieldFilter = None  # type: ignore[misc, assignment]


class InMemoryStore:
    def __init__(self) -> None:
        self._collections = build_seed_data()

    def list(self, collection: str) -> list[dict]:
        return [deepcopy(item) for item in self._collections[collection].values()]

    def get(self, collection: str, document_id: str) -> dict | None:
        document = self._collections[collection].get(document_id)
        return deepcopy(document) if document else None

    def find_one(self, collection: str, field_name: str, value: str) -> dict | None:
        for document in self._collections[collection].values():
            if document.get(field_name) == value:
                return deepcopy(document)
        return None

    def create(self, collection: str, payload: dict) -> dict:
        document_id = payload.get("id") or str(uuid4())
        document = deepcopy(payload) | {"id": document_id}
        self._collections[collection][document_id] = document
        return deepcopy(document)

    def update(self, collection: str, document_id: str, payload: dict) -> dict:
        current_document = self._collections[collection][document_id]
        current_document.update(payload)
        return deepcopy(current_document)


class FirestoreStore:
    def __init__(self, project_id: str, credentials_path: str) -> None:
        if firebase_admin is None or credentials is None or firestore is None:
            raise RuntimeError("firebase-admin no está instalado.")

        if not firebase_admin._apps:
            firebase_admin.initialize_app(
                credentials.Certificate(credentials_path),
                {"projectId": project_id},
            )

        self._client = firestore.client()

    def list(self, collection: str) -> list[dict]:
        return [document.to_dict() | {"id": document.id} for document in self._client.collection(collection).stream()]

    def get(self, collection: str, document_id: str) -> dict | None:
        document = self._client.collection(collection).document(document_id).get()
        if not document.exists:
            return None
        return document.to_dict() | {"id": document.id}

    def find_one(self, collection: str, field_name: str, value: str) -> dict | None:
        query = self._client.collection(collection)
        if FieldFilter is not None:
            documents = query.where(filter=FieldFilter(field_name, "==", value)).limit(1).stream()
        else:
            documents = query.where(field_name, "==", value).limit(1).stream()
        document = next(iter(documents), None)
        if not document:
            return None
        return document.to_dict() | {"id": document.id}

    def create(self, collection: str, payload: dict) -> dict:
        document_id = payload.get("id") or str(uuid4())
        document = payload | {"id": document_id}
        self._client.collection(collection).document(document_id).set(document)
        return document

    def update(self, collection: str, document_id: str, payload: dict) -> dict:
        self._client.collection(collection).document(document_id).set(payload, merge=True)
        document = self.get(collection, document_id)
        if not document:
            raise KeyError(f"No existe el documento {document_id} en {collection}.")
        return document


def _resolve_credentials_path(raw: str) -> str:
    path = Path(raw)
    if path.is_absolute():
        return str(path)
    backend_dir = Path(__file__).resolve().parents[2]
    return str((backend_dir / path).resolve())


@lru_cache
def get_store() -> InMemoryStore | FirestoreStore:
    if settings.firebase_credentials_path:
        try:
            return FirestoreStore(
                project_id=settings.firebase_project_id,
                credentials_path=_resolve_credentials_path(settings.firebase_credentials_path),
            )
        except Exception:
            return InMemoryStore()

    return InMemoryStore()
