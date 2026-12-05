import base64
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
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


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def root_status_page(request: Request):
    proto = request.headers.get("x-forwarded-proto") or request.url.scheme
    host = request.headers.get("x-forwarded-host") or request.url.netloc
    api_base = f"{proto}://{host}{settings.API_V1_PREFIX}"
    link_code = "AKKAD-LINK://" + base64.urlsafe_b64encode(api_base.encode("utf-8")).decode("ascii")
    return f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>خادم نظام العقاد المحاسبي المركزي</title>
  <style>
    body {{ font-family: Tahoma, Arial, sans-serif; background: #071D49; color: #fff; margin: 0; padding: 24px; display: flex; align-items: center; justify-content: center; min-height: 100vh; box-sizing: border-box; }}
    .card {{ background: #fff; color: #0F172A; max-width: 580px; width: 100%; border-radius: 16px; padding: 28px; box-shadow: 0 20px 50px rgba(0,0,0,.35); }}
    .badge {{ display: inline-block; background: #DCFCE7; color: #166534; padding: 6px 14px; border-radius: 999px; font-weight: 700; font-size: 13px; }}
    h1 {{ margin: 14px 0 6px; color: #071D49; font-size: 22px; }}
    p {{ color: #475569; font-size: 14px; line-height: 1.7; }}
    .code {{ background: #F1F5F9; border: 1px solid #CBD5E1; border-radius: 10px; padding: 12px; font-family: monospace; font-size: 13px; word-break: break-all; direction: ltr; text-align: left; margin: 12px 0; }}
    button {{ background: #0755B8; color: #fff; border: none; padding: 12px 18px; border-radius: 10px; font-weight: 700; font-size: 14px; cursor: pointer; width: 100%; }}
    button:hover {{ background: #064599; }}
    .footer {{ margin-top: 18px; padding-top: 12px; border-top: 1px solid #E2E8F0; font-size: 12.5px; color: #64748B; }}
  </style>
</head>
<body>
  <div class="card">
    <span class="badge">● الخادم المركزي يعمل بنجاح عبر الإنترنت</span>
    <h1>العقاد – النظام المحاسبي (v{settings.APP_VERSION})</h1>
    <p>خادم المزامنة الفورية لربط جميع أجهزة ويندوز والأندرويد والآيفون والويب. انسخ كود الربط أدناه وألصقه داخل تطبيق العقاد في خانة <strong>«ربط الأجهزة»</strong>:</p>
    <div class="code" id="linkCode">{link_code}</div>
    <button onclick="navigator.clipboard.writeText(document.getElementById('linkCode').innerText); this.innerText='تم نسخ كود الربط بنجاح ✓';">نسخ كود ربط الأجهزة (AKKAD-LINK)</button>
    <p style="font-size:12.5px;margin-top:12px;">رابط API المباشر: <code dir="ltr">{api_base}</code></p>
    <div class="footer">
      تصميم وتطوير: <strong>المهندس / حذيفة الحميري</strong> &nbsp;|&nbsp; <span dir="ltr">+967776604099 &nbsp;|&nbsp; @h_iaa94</span>
    </div>
  </div>
</body>
</html>"""


@app.get("/api/health", tags=["الحالة | Health"])
def health_check():
    return {
        "status": "ok",
        "system": "AL AKKAD – ACCOUNTING SYSTEM",
        "system_ar": "العقاد – النظام المحاسبي",
        "version": settings.APP_VERSION,
    }
