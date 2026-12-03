# العقاد – النظام المحاسبي (AL AKKAD – ACCOUNTING SYSTEM)

منظومة محاسبية ومالية متكاملة لإدارة تكاليف وميزانيات الإنتاج الإعلامي والفني لصالح **شركة العقاد للإنتاج الإعلامي والفني**، أُعيد بناؤها بالكامل انطلاقاً من تحليل النموذج الأولي (`legacy/akkad_accounting_prototype.html`) والشعار الرسمي المعتمد (`assets/branding/logo_original.png`).

---

## مكونات المنظومة في المستودع

| المسار | الوصف |
| :--- | :--- |
| `backend/` | الخادم المركزي الإنتاجي: **Python 3.11 + FastAPI + SQLAlchemy 2.0 + Alembic + Pydantic v2** مع RBAC خادمي كامل، JWT/Refresh Rotation، Idempotency، تقارير PDF/Excel/CSV، أرشيف مرفقات، نسخ احتياطي واستعادة، وترحيل بيانات النموذج الأولي |
| `apps/flutter_app/` | التطبيق متعدد المنصات (**Flutter**): واجهة مخصصة لسطح المكتب (**Windows DesktopShell**) وواجهة لمسية مخصصة للهاتف (**Android / iOS MobileShell**) مع قائمة مزامنة محلية عند انقطاع الاتصال (`OfflineSyncService`) |
| `apps/web/` | واجهة الويب المؤسسية (**React 18 + TypeScript + Vite + Recharts**) العربية (RTL) المتصلة بالخادم المركزي، متاحة للمعاينة والتشغيل المباشر |
| `assets/branding/` | الشعار الأصلي دون أي تعديل + جميع الاشتقاقات التقنية الرسمية (PNG, WebP, Windows `.ico`, Android `mipmap-*`, iOS `AppIcon.appiconset`) المولّدة عبر `scripts/generate_brand_assets.py` |
| `assets/fonts/` | خطوط عربية كاملة (`DejaVuSans.ttf`, `DejaVuSans-Bold.ttf`) لطباعة تقارير وسندات PDF العربية بدقة |
| `docs/` | الوثائق الهندسية والتشغيلية الكاملة (7 مستندات: التحليل والفجوات، المواصفات، المعمارية، ERD، التثبيت، دليل المستخدم العربي، دليل المدير والنسخ الاحتياطي) |
| `deploy/` | ملفات النشر (`docker-compose.yml`, `Dockerfile`, `nginx.conf`, `.env.example`, `backup_postgres.sh`) وسكربتات بناء Windows EXE / Android APK+AAB / iOS IPA |
| `.github/workflows/` | خط CI/CD آلي للاختبارات وبناء الحزم عبر Windows / Linux / macOS |
| `legacy/` | نسخة أرشيفية محفوظة من النموذج الأولي الأصلي والشعار المرجعي |

---

## حالة التحقق والاختبار الفعلي (بكل شفافية)

| البند | الحالة | التفاصيل |
| :--- | :--- | :--- |
| **اختبارات الخادم المركزي (`pytest`)** | تم التنفيذ والنجاح | 7 حزم شاملة تغطي كافة القواعد المحاسبية الـ 10، RBAC، التشفير، التقارير، النسخ/الاستعادة، والترحيل — **تغطية 86%** |
| **ترحيلات قاعدة البيانات (`alembic upgrade head`)** | تم التنفيذ والنجاح | 35 جدولاً مع قيود تكامل وفهارس ومفاتيح فريدة |
| **بناء واجهة الويب (`tsc && vite build`)** | تم التنفيذ والنجاح | تجميع TypeScript وحزمة الإنتاج بدون أخطاء |
| **توليد أصول الشعار الرسمية** | تم التنفيذ والنجاح | مشتقة تقنياً 100% من `logo_original.png` دون أي تعديل بصري |
| **حزم التوزيع الأصلية (`EXE / APK / AAB / IPA`)** | كود وسكربتات جاهزة (لم تُبنَ محلياً) | بيئة Linux الحالية لا تحتوي على Flutter SDK / MSVC / Android SDK / Xcode؛ البناء يتم عبر `deploy/build_windows.ps1` و`deploy/build_mobile.sh` أو `.github/workflows/ci_and_release.yml` |

---

## التشغيل السريع

### 1. الخادم المركزي (Backend)
```bash
cd backend
pip install -r requirements.txt
alembic upgrade head
# (اختياري للتقييم فقط: بيانات تجريبية منفصلة)
python scripts/seed_demo_data.py
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

### 2. واجهة الويب (Live Preview)
```bash
cd apps/web
npm install
npm run dev
```

### 3. التشغيل الإنتاجي الكامل عبر Docker
```bash
cd deploy
cp .env.example .env
docker compose up -d --build
```
