from pathlib import Path
import sys

if __package__ in {None, ""}:
    sys.path.append(str(Path(__file__).resolve().parents[1]))

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

from app.core.config import settings
from app.core.datastore import describe_store, get_store
from app.modules.auth.router import router as auth_router
from app.modules.roles.router import router as roles_router
from app.modules.users.router import router as users_router
from app.modules.vehicle_requests.router import router as vehicle_requests_router
from app.seeds.firestore_bootstrap import ensure_firestore_seed


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_firestore_seed(get_store())
    yield


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="API modular para Nutrir para sanar, sanar para crecer.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.effective_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health_check():
    store = get_store()
    return {"status": "ok", "datastore": describe_store(store)}


app.include_router(auth_router, prefix=settings.api_prefix)
app.include_router(roles_router, prefix=settings.api_prefix)
app.include_router(users_router, prefix=settings.api_prefix)
app.include_router(vehicle_requests_router, prefix=settings.api_prefix)


if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
    )
