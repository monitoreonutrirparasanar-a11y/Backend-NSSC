"""Importación de solicitudes de vehículo desde CSV/Excel (recuperación de datos)."""

from __future__ import annotations

import csv
import re
import unicodedata
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from app.core.datastore import FirestoreStore, InMemoryStore
from app.modules.vehicle_requests.schemas import ServiceVehicleType

# Encabezados esperados (exportación del tablero / grilla).
HEADER_ALIASES: dict[str, tuple[str, ...]] = {
    "id": ("id",),
    "requester_name": ("responsable", "responsab"),
    "requested_for_name": ("profesional",),
    "request_date": ("fecha solicitud", "fecha solicit", "fecha solici"),
    "service_date": ("fecha uso",),
    "service_start_time": ("hora inicio",),
    "service_end_time": ("hora fin",),
    "origin": ("origen",),
    "service_vehicle_type": ("tipo de servicio", "tipo de servi", "tipo de ser"),
    "destination": ("destino",),
    "contact": ("contacto",),
    "observations": ("observaciones", "observacione", "observacion"),
    "status": ("estado",),
}


@dataclass
class ImportResult:
    created: int = 0
    updated: int = 0
    skipped: int = 0
    errors: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def norm_name(value: str) -> str:
    text = unicodedata.normalize("NFD", (value or "").strip())
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return " ".join(text.upper().split())


def normalize_service_vehicle_type_import(raw: str) -> str:
    s = (raw or "").strip()
    if not s:
        return ServiceVehicleType.PICKUP_NO_DUMP.value
    low = s.lower()
    if "con volco" in low or low.startswith("camioneta co"):
        return ServiceVehicleType.PICKUP_WITH_DUMP.value
    if "sin volco" in low or low.startswith("camioneta si") or low.startswith("camioneta sin"):
        return ServiceVehicleType.PICKUP_NO_DUMP.value
    if low == "camioneta" or low == "camioneta ":
        return ServiceVehicleType.PICKUP_NO_DUMP.value
    if "camión" in low or (low.startswith("camion") and "camioneta" not in low):
        return ServiceVehicleType.TRUCK.value
    known = {m.value for m in ServiceVehicleType}
    if s in known:
        return s
    tail = s.split(".")[-1].strip()
    for m in ServiceVehicleType:
        if m.name == tail:
            return m.value
    return s


def _norm_header(cell: str) -> str:
    return " ".join((cell or "").strip().lower().split())


def _map_headers(header_row: list[str]) -> dict[str, int]:
    normalized = [_norm_header(h) for h in header_row]
    mapping: dict[str, int] = {}
    for key, aliases in HEADER_ALIASES.items():
        for alias in aliases:
            alias_n = _norm_header(alias)
            for i, col in enumerate(normalized):
                if col == alias_n or col.startswith(alias_n) or alias_n.startswith(col):
                    mapping[key] = i
                    break
            if key in mapping:
                break
    required = ("requester_name", "requested_for_name", "service_date")
    missing = [k for k in required if k not in mapping]
    if missing:
        raise ValueError(f"Faltan columnas obligatorias en el archivo: {', '.join(missing)}")
    return mapping


def read_rows_from_path(path: Path) -> list[dict[str, str]]:
    suffix = path.suffix.lower()
    if suffix in {".xlsx", ".xlsm", ".xls"}:
        return _read_xlsx(path)
    if suffix in {".csv", ".txt"}:
        return _read_csv(path)
    raise ValueError(f"Formato no soportado: {suffix}. Use .csv o .xlsx")


def _read_csv(path: Path) -> list[dict[str, str]]:
    raw = path.read_text(encoding="utf-8-sig")
    lines = raw.splitlines()
    if not lines:
        return []
    reader = csv.reader(lines)
    header_row = next(reader, None)
    if not header_row:
        return []
    col_map = _map_headers(header_row)
    rows: list[dict[str, str]] = []
    for line in reader:
        if not any(cell.strip() for cell in line):
            continue
        row: dict[str, str] = {}
        for key, idx in col_map.items():
            row[key] = line[idx].strip() if idx < len(line) else ""
        rows.append(row)
    return rows


def _read_xlsx(path: Path) -> list[dict[str, str]]:
    try:
        import openpyxl
    except ImportError as exc:
        raise RuntimeError("Instale openpyxl: pip install openpyxl") from exc

    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = wb.active
    rows_iter = ws.iter_rows(values_only=True)
    header_row = next(rows_iter, None)
    if not header_row:
        return []
    header = [str(c or "") for c in header_row]
    col_map = _map_headers(header)
    out: list[dict[str, str]] = []
    for cells in rows_iter:
        if not cells or not any(c is not None and str(c).strip() for c in cells):
            continue
        line = [str(c).strip() if c is not None else "" for c in cells]
        row = {key: line[idx] if idx < len(line) else "" for key, idx in col_map.items()}
        out.append(row)
    wb.close()
    return out


def build_user_lookup(users: list[dict]) -> tuple[dict[str, dict], list[dict]]:
    by_norm: dict[str, dict] = {}
    for user in users:
        by_norm[norm_name(user.get("full_name", ""))] = user
    return by_norm, users


def resolve_user_by_name(name: str, by_norm: dict[str, dict], users: list[dict]) -> dict | None:
    needle = norm_name(name)
    if not needle:
        return None
    if needle in by_norm:
        return by_norm[needle]
    prefix_hits = [u for u in users if norm_name(u.get("full_name", "")).startswith(needle)]
    if len(prefix_hits) == 1:
        return prefix_hits[0]
    words = needle.split()
    if len(words) >= 2:
        token_hits: list[dict] = []
        for user in users:
            parts = norm_name(user.get("full_name", "")).split()
            if len(parts) >= 2 and parts[0].startswith(words[0]) and parts[1].startswith(words[1]):
                token_hits.append(user)
        if len(token_hits) == 1:
            return token_hits[0]
    return None


def _resolve_document_id(raw_id: str) -> str:
    text = (raw_id or "").strip()
    if not text:
        return str(uuid.uuid4())
    try:
        return str(uuid.UUID(text))
    except ValueError:
        pass
    if re.fullmatch(r"[0-9a-fA-F-]{8,36}", text):
        padded = text + "0" * (36 - len(text))
        try:
            return str(uuid.UUID(padded[:36]))
        except ValueError:
            pass
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"nssc-vehicle-request:{text}"))


def _date_only(value: str) -> str:
    s = (value or "").strip()
    if len(s) >= 10 and s[4] == "-" and s[7] == "-":
        return s[:10]
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", s)
    return m.group(0) if m else ""


def _time_hm(value: str) -> str:
    s = (value or "").strip()
    m = re.match(r"^(\d{1,2}):(\d{2})", s)
    if not m:
        return ""
    return f"{int(m.group(1)):02d}:{m.group(2)}"


def row_to_document(row: dict[str, str], users: list[dict], by_norm: dict[str, dict]) -> tuple[dict | None, str | None]:
    requester = resolve_user_by_name(row.get("requester_name", ""), by_norm, users)
    if not requester:
        return None, f"Responsable no encontrado: «{row.get('requester_name', '')}»"
    requested_for = resolve_user_by_name(row.get("requested_for_name", ""), by_norm, users)
    if not requested_for:
        return None, f"Profesional no encontrado: «{row.get('requested_for_name', '')}»"

    service_date = _date_only(row.get("service_date", ""))
    if not service_date:
        return None, f"Fecha de uso inválida en fila ID «{row.get('id', '')}»"

    request_date = _date_only(row.get("request_date", "")) or service_date
    doc_id = _resolve_document_id(row.get("id", ""))
    contact = (row.get("contact") or "").strip() or (requested_for.get("phone") or "").strip()

    document = {
        "id": doc_id,
        "requester_user_id": requester["id"],
        "requested_for_user_id": requested_for["id"],
        "status": (row.get("status") or "").strip() or "Creada",
        "request_date": request_date,
        "service_date": service_date,
        "service_start_time": _time_hm(row.get("service_start_time", "")),
        "service_end_time": _time_hm(row.get("service_end_time", "")),
        "origin": (row.get("origin") or "").strip() or "Medellín",
        "destination": (row.get("destination") or "").strip(),
        "contact": contact,
        "service_vehicle_type": normalize_service_vehicle_type_import(row.get("service_vehicle_type", "")),
        "purpose": "Solicitud de vehículo",
        "observations": (row.get("observations") or "").strip(),
        "is_deleted": False,
        "deleted_at": "",
        "deleted_by_user_id": "",
        "deleted_by_name": "",
    }
    if not document["destination"]:
        return None, f"Destino vacío en fila ID «{doc_id}»"
    return document, None


def import_vehicle_requests(
    store: FirestoreStore | InMemoryStore,
    file_path: Path,
    *,
    dry_run: bool = False,
) -> ImportResult:
    result = ImportResult()
    if not file_path.is_file():
        result.errors.append(f"No existe el archivo: {file_path}")
        return result

    try:
        rows = read_rows_from_path(file_path)
    except (ValueError, RuntimeError) as exc:
        result.errors.append(str(exc))
        return result

    if not rows:
        result.errors.append("El archivo no tiene filas de datos.")
        return result

    users = store.list("users")
    by_norm, user_list = build_user_lookup(users)

    for i, row in enumerate(rows, start=2):
        document, err = row_to_document(row, user_list, by_norm)
        if err:
            result.errors.append(f"Fila {i}: {err}")
            continue
        assert document is not None
        doc_id = document["id"]
        existing = store.get("vehicle_requests", doc_id)
        if dry_run:
            action = "actualizaría" if existing else "crearía"
            result.notes.append(f"Fila {i}: [dry-run] se {action} {doc_id}")
            if existing:
                result.updated += 1
            else:
                result.created += 1
            continue
        if existing:
            store.update("vehicle_requests", doc_id, document)
            result.updated += 1
        else:
            store.create("vehicle_requests", document)
            result.created += 1

    return result
