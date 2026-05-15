from __future__ import annotations

import base64
import json
import logging
import os
from copy import deepcopy
from functools import lru_cache
from pathlib import Path
from uuid import uuid4

from app.core.config import settings

logger = logging.getLogger(__name__)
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

    def delete(self, collection: str, document_id: str) -> None:
        if document_id not in self._collections[collection]:
            raise KeyError(f"No existe el documento {document_id} en {collection}.")
        del self._collections[collection][document_id]


class FirestoreStore:
    def __init__(
        self,
        project_id: str,
        *,
        credentials_path: str | None = None,
        credentials_dict: dict[str, object] | None = None,
    ) -> None:
        if firebase_admin is None or credentials is None or firestore is None:
            raise RuntimeError("firebase-admin no está instalado.")

        if credentials_dict is not None:
            cred = credentials.Certificate(credentials_dict)
        elif credentials_path:
            cred = credentials.Certificate(credentials_path)
        else:
            raise ValueError("Se requiere credentials_path o credentials_dict.")

        if not firebase_admin._apps:
            firebase_admin.initialize_app(cred, {"projectId": project_id})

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

    def delete(self, collection: str, document_id: str) -> None:
        ref = self._client.collection(collection).document(document_id)
        snapshot = ref.get()
        if not snapshot.exists:
            raise KeyError(f"No existe el documento {document_id} en {collection}.")
        ref.delete()


def _resolve_credentials_path(raw: str) -> str:
    path = Path(raw)
    if path.is_absolute():
        return str(path)
    backend_dir = Path(__file__).resolve().parents[2]
    return str((backend_dir / path).resolve())


def _parse_service_account_payload(raw: str) -> dict[str, object] | None:
    """Acepta JSON en texto plano o el mismo JSON codificado en base64."""
    text = raw.strip()
    if not text:
        return None
    if text.startswith("{"):
        try:
            parsed = json.loads(text)
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            return None
    try:
        decoded = base64.b64decode(text).decode("utf-8")
        parsed = json.loads(decoded)
        return parsed if isinstance(parsed, dict) else None
    except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
        return None


def _service_account_dict_from_settings() -> dict[str, object] | None:
    raw_json = settings.firebase_service_account_json.strip()
    if raw_json:
        creds = _parse_service_account_payload(raw_json)
        if creds:
            return creds

    raw_b64 = settings.firebase_service_account_b64.strip()
    if raw_b64:
        return _parse_service_account_payload(raw_b64)

    return None


def _running_on_render() -> bool:
    return bool(os.getenv("RENDER_EXTERNAL_URL"))


@lru_cache
def get_store() -> InMemoryStore | FirestoreStore:
    cred_dict = _service_account_dict_from_settings()
    cred_path: str | None = None
    if cred_dict is None and settings.firebase_credentials_path.strip():
        cred_path = _resolve_credentials_path(settings.firebase_credentials_path.strip())

    if cred_dict is None and cred_path is None:
        if _running_on_render():
            raise RuntimeError(
                "En Render debe configurar FIREBASE_SERVICE_ACCOUNT_JSON o "
                "FIREBASE_SERVICE_ACCOUNT_B64 (y FIREBASE_PROJECT_ID=nssc-ac270). "
                "Sin credenciales el API no puede usar la misma base que el seeder local."
            )
        logger.warning(
            "Sin credenciales Firebase: usando InMemoryStore (solo desarrollo local). "
            "Los datos del seeder en Firestore no se verán aquí."
        )
        return InMemoryStore()

    try:
        store = FirestoreStore(
            settings.firebase_project_id,
            credentials_path=cred_path,
            credentials_dict=cred_dict,
        )
        logger.info("Firestore conectado (proyecto %s).", settings.firebase_project_id)
        return store
    except Exception as exc:
        if _running_on_render():
            raise RuntimeError(f"No se pudo conectar a Firestore: {exc}") from exc
        logger.warning("Firestore no disponible, usando InMemoryStore: %s", exc)
        return InMemoryStore()


def describe_store(store: InMemoryStore | FirestoreStore) -> dict[str, str | int]:
    """Metadatos para diagnóstico (health)."""
    if isinstance(store, FirestoreStore):
        try:
            count = len(store.list("vehicle_requests"))
        except Exception:
            count = -1
        return {
            "backend": "firestore",
            "firebase_project_id": settings.firebase_project_id,
            "vehicle_requests_count": count,
        }
    return {
        "backend": "memory",
        "firebase_project_id": settings.firebase_project_id,
        "vehicle_requests_count": len(store.list("vehicle_requests")),
        "warning": (
            "API en memoria: no es la misma base que Firestore. "
            "Configure credenciales Firebase en el servidor."
        ),
    }
