from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes.sessions import router as sessions_router
from app.config import settings
from app.database import Base, engine

Base.metadata.create_all(bind=engine)

app = FastAPI(title=settings.app_name)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

if not settings.use_gcs:
    app.mount("/media", StaticFiles(directory=settings.media_dir), name="media")
app.include_router(sessions_router)


@app.get("/health")
def healthcheck() -> dict[str, str]:
    return {"status": "ok"}
