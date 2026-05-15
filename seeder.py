#!/usr/bin/env python3
"""Seeder local: importa solicitudes de vehículo a Firestore sin desplegar la app.

No forma parte del servidor en producción; ejecútelo solo en su máquina.

Preparación
-----------
1. Copie su Excel del tablero junto a este archivo, por ejemplo:
     backend/vehicle_requests_import.xlsx
   o en app/seeds/vehicle_requests_import.xlsx

2. Configure backend/.env con credenciales de Firebase (igual que para run.py).

Uso (desde la carpeta backend/)
-------------------------------
  pip install openpyxl
  python seeder.py --dry-run
  python seeder.py
  python seeder.py --file "C:\\ruta\\a\\exportacion.xlsx"
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.datastore import FirestoreStore, get_store
from app.modules.vehicle_requests.import_recovery import import_vehicle_requests

# Rutas buscadas por defecto (en orden)
DEFAULT_CANDIDATES = (
    BACKEND_ROOT / "vehicle_requests_import.xlsx",
    BACKEND_ROOT / "vehicle_requests_import.csv",
    BACKEND_ROOT / "vehicle_requests.xlsx",
    BACKEND_ROOT / "app" / "seeds" / "vehicle_requests_import.xlsx",
    BACKEND_ROOT / "app" / "seeds" / "vehicle_requests_import.csv",
)


def resolve_input_file(explicit: Path | None) -> Path | None:
    if explicit is not None:
        return explicit if explicit.is_file() else None
    for candidate in DEFAULT_CANDIDATES:
        if candidate.is_file():
            return candidate
    return None


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Seeder local: importar solicitudes de vehículo a Firestore.",
    )
    parser.add_argument(
        "--file",
        "-f",
        type=Path,
        help="CSV o Excel exportado del tablero.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Simula sin escribir en Firestore.",
    )
    args = parser.parse_args()

    file_path = resolve_input_file(args.file)
    if file_path is None:
        print("No se encontró archivo de importación.\n", file=sys.stderr)
        print("Coloque uno de estos archivos y vuelva a ejecutar:", file=sys.stderr)
        for p in DEFAULT_CANDIDATES:
            print(f"  - {p}", file=sys.stderr)
        print('\nO indique la ruta: python seeder.py --file "ruta\\archivo.xlsx"', file=sys.stderr)
        return 1

    store = get_store()
    if not isinstance(store, FirestoreStore):
        print(
            "Se requiere Firestore. Revise FIREBASE_PROJECT_ID y credenciales en backend/.env",
            file=sys.stderr,
        )
        return 1

    print("NSSC — seeder local de solicitudes de vehículo")
    print(f"Archivo: {file_path}")
    print(f"Firestore: conectado\n")
    if args.dry_run:
        print("Modo simulación (--dry-run): no se escribirá en la base.\n")

    result = import_vehicle_requests(store, file_path, dry_run=args.dry_run)

    print("— Resultado —")
    print(f"  Creadas:     {result.created}")
    print(f"  Actualizadas: {result.updated}")
    if result.notes:
        print("\nSimulación:")
        for line in result.notes[:20]:
            print(f"  {line}")
        if len(result.notes) > 20:
            print(f"  … y {len(result.notes) - 20} filas más")
    if result.errors:
        print("\nErrores / avisos:")
        for line in result.errors:
            print(f"  {line}")

    fatal = any(
        kw in e.lower()
        for e in result.errors
        for kw in ("no encontrado", "inválida", "faltan columnas", "vacío", "no existe")
    )
    if fatal and not args.dry_run:
        print("\nCorrija los errores y ejecute de nuevo.", file=sys.stderr)
        return 1
    if not args.dry_run and result.created + result.updated > 0:
        print("\nListo. Revise las solicitudes en la app o en /tablero.")
    elif args.dry_run and not fatal:
        print("\nSimulación OK. Ejecute sin --dry-run para importar.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
