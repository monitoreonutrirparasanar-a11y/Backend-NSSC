"""Personal NSSC: líderes que solicitan vehículo y profesionales asignados (carga en BD / seed)."""

from __future__ import annotations

from pathlib import Path

from app.core.security import hash_password

ROLE_COORD_GENERAL = "role-coord-general"
ROLE_LIDER_SOLICITA = "role-lider-solicita"
ROLE_PROF_OPERATIVO = "role-prof-zonal"

# (nombre, perfil institucional, teléfono, correo, documento CC con puntos) — catálogo oficial de líderes solicitantes.
VEHICLE_REQUEST_LEADERS: list[tuple[str, str, str, str, str]] = [
    ("JUAN DAVID RODRIGUEZ LOAIZA", "Coordinador general", "3116091459", "infanciasaludmed@gmail.com", "98.672.076"),
    (
        "STEFANNY FRASSER QUIÑONES",
        "Coordinador administrativo y financiero",
        "3206070374",
        "stefyfrasser@hotmail.com",
        "1.152.435.797",
    ),
    (
        "MARÍA PAULINA GÓMEZ CARMONA",
        "Profesional unidad integral zonal – Líder zonal",
        "3222444279",
        "mariapaulinagomez8@gmail.com",
        "1.040.047.275",
    ),
    (
        "KATHERINE CADAVID OSPINA",
        "Profesional unidad integral zonal – Líder zonal",
        "3006149441",
        "Katherine.cadavidos@gmail.com",
        "1.017.128.600",
    ),
    (
        "SARAH LUCÍA ORTIZ CALDERÓN",
        "Profesional unidad integral zonal – Líder zonal",
        "3146882103",
        "sahorca@gmail.com",
        "1.037.629.970",
    ),
    (
        "EIMY YARITZA CUESTA CAICEDO",
        "Profesional unidad integral zonal – Líder zonal",
        "3207207824",
        "eimycuesta.ca@gmail.com",
        "1.037.645.975",
    ),
    ("JUAN CAMILO ALVAREZ GARRIDO", "Coordinador técnico", "3022664550", "juank421@gmail.com", "71.260.488"),
    (
        "LAURA CRISTINA OROZCO ARBELAEZ",
        "Profesional unidad integral zonal – Líder zonal",
        "3216762426",
        "lacrisorozco99@hotmail.com",
        "1.036.965.177",
    ),
    (
        "ALEJANDRA SANCHEZ SANGUINO",
        "Profesional unidad integral zonal – Líder zonal",
        "3218906352",
        "alejasan32@gmail.com",
        "1.017.263.199",
    ),
    (
        "HOMARA YURLEY PULGARIN PEÑA",
        "Profesional unidad integral zonal – Líder zonal",
        "3163756809",
        "mara980pbc@gmail.com",
        "1.047.503.403",
    ),
    (
        "ANA SOFIA OSORIO GIRALDO",
        "Profesional unidad integral zonal – Líder zonal",
        "3023579001",
        "Anasofya22@gmail.com",
        "1.017.127.823",
    ),
    (
        "ARBEY ANDRES HINCAPIE SALAZAR",
        "Líder de Unidad de análisis",
        "3117907101",
        "arbey.hincapies@gmail.com",
        "1.041.233.649",
    ),
    ("NATALIA ROHENES QUEVEDO", "Coordinador técnico", "3184561556", "natyrohenes@gmail.com", "1.037.577.166"),
    (
        "JUAN ESTEBAN GALLEGO MARIN",
        "Profesional unidad integral zonal – Líder zonal",
        "3125116854",
        "juanestebangallegom96@gmail.com",
        "1.036.958.430",
    ),
    (
        "VERÓNICA GARCÍA VALLEJO",
        "Profesional unidad integral zonal – Líder zonal",
        "3148383682",
        "ndhicm.veronicagarcia@gmail.com",
        "1.036.945.429",
    ),
    (
        "JOSÉ ALEJANDRO ZAPATA ZAPATA",
        "Profesional unidad integral zonal – Líder zonal",
        "3204527312",
        "zapatalejandro@gmail.com",
        "70.195.877",
    ),
    (
        "XIMENA HOLGUÍN ORTÍZ",
        "Profesional unidad integral zonal – Líder zonal",
        "3002772419",
        "ximenaholguin@gmail.com",
        "1.035.418.857",
    ),
    ("VALERIA CARVAJAL BARRERA", "Coordinador jurídico", "3104337243", "valek2008@hotmail.com", "43.189.494"),
    (
        "BEATRIZ ELENA ARENAS MONSALVE",
        "Profesional en Desarrollo Familiar",
        "3146753429",
        "beatrize.arenas@gmail.com",
        "43.553.882",
    ),
]


def _digits(phone: str) -> str:
    return "".join(c for c in phone if c.isdigit())


def _normalize_document(raw: str) -> str:
    """CC colombiano: solo dígitos (quita puntos y espacios)."""
    return "".join(c for c in raw if c.isdigit())


def _load_professionals_psv() -> list[tuple[str, str, str, str, str]]:
    path = Path(__file__).with_name("professionals_seed.psv")
    rows: list[tuple[str, str, str, str, str]] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line:
            continue
        parts = line.split("|", 4)
        if len(parts) != 5:
            raise ValueError(f"Línea inválida en professionals_seed.psv ({len(parts)} campos): {line[:100]}")
        name, profession, cargo, phone, email = (p.strip() for p in parts)
        rows.append((name, profession, cargo, phone, email))
    return rows


def _user_document(
    *,
    full_name: str,
    document_number: str,
    email: str,
    phone: str,
    role_id: str,
    profession: str | None = None,
    cargo: str | None = None,
) -> dict:
    doc: dict = {
        "id": f"user-{document_number}",
        "full_name": full_name,
        "document_type": "CC",
        "document_number": document_number,
        "email": email.strip().lower(),
        "phone": phone.strip(),
        "role_id": role_id,
        "password_hash": hash_password(document_number),
        "must_change_password": False,
        "is_active": True,
    }
    if profession:
        doc["profession"] = profession
    if cargo:
        doc["cargo"] = cargo
    return doc


def build_nssc_personnel_users() -> dict[str, dict]:
    """Usuarios derivados de líderes (documento CC) + archivo PSV de profesionales (deduplicado por documento = teléfono)."""
    users: dict[str, dict] = {}
    leader_docs: set[str] = set()
    leader_emails: set[str] = {email.strip().lower() for (_, _, _, email, _) in VEHICLE_REQUEST_LEADERS}

    for full_name, cargo, phone_raw, email, document_raw in VEHICLE_REQUEST_LEADERS:
        doc = _normalize_document(document_raw)
        if not doc:
            raise ValueError(f"Líder sin documento válido: {full_name}")
        if doc in leader_docs:
            raise ValueError(f"Documento duplicado en líderes: {doc}")
        leader_docs.add(doc)
        role_id = ROLE_COORD_GENERAL if cargo.strip() == "Coordinador general" else ROLE_LIDER_SOLICITA
        users[f"user-{doc}"] = _user_document(
            full_name=full_name,
            document_number=doc,
            email=email,
            phone=phone_raw,
            role_id=role_id,
            cargo=cargo,
        )

    for full_name, profession, cargo, phone_raw, email in _load_professionals_psv():
        if email.strip().lower() in leader_emails:
            continue
        pdoc = _digits(phone_raw)
        if not pdoc:
            raise ValueError(f"Profesional sin teléfono válido: {full_name}")
        if pdoc in leader_docs:
            continue
        uid = f"user-{pdoc}"
        if uid in users:
            raise ValueError(f"Teléfono duplicado entre profesionales: {pdoc} ({full_name})")
        users[uid] = _user_document(
            full_name=full_name,
            document_number=pdoc,
            email=email,
            phone=phone_raw,
            role_id=ROLE_PROF_OPERATIVO,
            profession=profession,
            cargo=cargo,
        )

    return users
