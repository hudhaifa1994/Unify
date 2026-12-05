from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.database import Base, SessionLocal, engine
import app.models  # noqa: F401
from app.services.seed_service import seed_core_reference_data


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_core_reference_data(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "النظام المحاسبي المتخصص لإدارة ميزانيات البرامج والمشاريع الإنتاجية، "
        "المصروفات، فريق العمل والمستحقات، السلف والتسويات، وسندات الصرف — "
        "شركة العقاد للإنتاج الإعلامي والفني."
    ),
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)

origins = [o.strip() for o in settings.CORS_ORIGINS.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix=settings.API_V1_PREFIX)

branding_path = Path(settings.BRANDING_DIR)
if branding_path.exists():
    app.mount("/branding", StaticFiles(directory=str(branding_path)), name="branding")


@app.get("/api/health", tags=["الحالة | Health"])
def health_check():
    return {
        "status": "ok",
        "system": "AL AKKAD – ACCOUNTING SYSTEM",
        "system_ar": "العقاد – النظام المحاسبي",
        "version": settings.APP_VERSION,
    }
