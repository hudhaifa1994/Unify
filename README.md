# العقاد – النظام المحاسبي (AL AKKAD – ACCOUNTING SYSTEM)

منظومة محاسبية ومالية مؤسسية متكاملة لإدارة تكاليف وميزانيات الإنتاج الإعلامي والفني لصالح **شركة العقاد للإنتاج الإعلامي والفني**، مبنية على معمارية حديثة متعددة المنصات (Web + Windows + Android + iOS) مع الشعار الرسمي المعتمد دون أي تعديل (`assets/branding/logo_original.png`).

---

## القدرات والوحدات المكتملة (Phases 1 + 2 + 3 + Production Hardening)

### 1. النواة المحاسبية والرقابية (Zero Double-Counting)
- **البرامج والميزانيات**: ميزانيات تفصيلية لكل برنامج مع فصل صارم بين **المصروف الفعلي (`actual_spent`)** و**الالتزامات غير المدفوعة (`committed_unpaid`)** و**السلف المحجوزة (`reserved_advances`)**، ودعم التحويلات بين البنود وتجاوزات الميزانية الموثّقة.
- **فريق العمل والمستحقات والعقود**: ملف موحّد للعضو عبر جميع البرامج، عقود بالحلقة/اليوم/الشهر/المقطوع مع جدول دفعات، **وتوليد عقود العمل الرسمية PDF تلقائياً** بالعربية RTL مع الشعار الأصلي وشريط QR.
- **المصروفات والسلف والتسويات وسندات الصرف**: سير اعتماد متعدد المستويات (`ApprovalRule`)، منع تكرار الصرف (`Idempotency-Key`)، تسويات السلف بالمصروف أو بالإرجاع النقدي، وتوليد **سندات صرف PDF رسمية بتوقيع رقمي HMAC-SHA256 ورمز QR قابل للتحقق الفوري** (`/api/v1/vouchers/verify/{voucher_number}`).
- **تحليل تكلفة الحلقات وأيام التصوير**: ربط المصروفات اختيارياً بـ `episode_number` و`shooting_day` مع تقرير مقارنة المخطط مقابل الفعلي لكل حلقة وتنبيه فوري للحلقات المتجاوزة للميزانية.

### 2. الخزينة والموردون والربحية ودفتر الأستاذ العام
- **الخزينة والبنوك**: إدارة الصناديق والحسابات البنكية، إيداع/سحب/تحويلات بين الحسابات، وربط تلقائي مع المصروفات والدفعات والسلف والإيرادات.
- **دليل الموردين وشركات التأجير**: ربط المصروفات بالموردين وكشف حساب مورد رسمي PDF.
- **الإيرادات والربحية (Program P&L)**: تسجيل عقود الرعاية والبث والتحصيلات وتقرير صافي الربح وهامش الربح لكل برنامج.
- **دفتر الأستاذ العام وميزان المراجعة بالقيد المزدوج (Double-Entry GL)**: قيود يومية مزدوجة متوازنة رياضياً (`إجمالي المدين == إجمالي الدائن`) مشتقة مباشرة من الدفتر المعتمد مع تصدير **ميزان المراجعة PDF**.
- **الحوكمة والأمان**: إقفال الفترات المالية (Fiscal Period Locks)، صلاحيات RBAC خادمية دقيقة (7 أدوار قياسية + أدوار مخصصة)، **المصادقة الثنائية TOTP 2FA (RFC 6238)**، تغيير كلمة المرور الذاتي مع إلغاء الجلسات القديمة، سجل تدقيق شامل، تنبيهات بريد إلكتروني اختيارية عبر SMTP، ونسخ احتياطي واستعادة مع التحقق بـ SHA-256.

### 3. تجربة متعددة المنصات مع الوضع الليلي (Dark Mode)
- **واجهة الويب المؤسسية (`apps/web/`)**: React 18 + TypeScript + Vite + Recharts مع الوضع النهاري/الليلي `[data-theme="dark"]`.
- **تطبيق Flutter أصيل (`apps/flutter_app/`)**: واجهة مخصصة لسطح المكتب (**Windows DesktopShell**) وواجهة لمسية للهاتف (**Android / iOS MobileShell**)، مع الوضع الليلي (`AkkadTheme.dark()`), إعداد رابط خادم الشركة من شاشة الدخول، ومزامنة محلية آمنة عند انقطاع الإنترنت (`OfflineSyncService`).

---

## مكونات المستودع

| المسار | الوصف |
| :--- | :--- |
| `backend/` | الخادم المركزي: **Python 3.11 + FastAPI + SQLAlchemy 2.0 (41 جدولاً) + Alembic (هجرات `0001..0003`) + Pydantic v2** |
| `apps/web/` | تطبيق الويب المؤسسي العربي RTL (**React 18 + TypeScript + Vite**) |
| `apps/flutter_app/` | تطبيق **Flutter** الأصيل لأنظمة **Windows / Android / iOS** |
| `assets/branding/` | الشعار الرسمي الأصلي (`logo_original.png`) وجميع الاشتقاقات التقنية الرسمية (`Windows .ico`, `Android mipmap`, `iOS AppIcon`) |
| `assets/fonts/` | خطوط عربية كاملة لطباعة تقارير وسندات وعقود PDF |
| `deploy/` | Docker Compose + Nginx + `.env.example` + النسخ الاحتياطي + سكربت مُثبّت ويندوز الرسمي `deploy/windows/al_akkad_installer.iss` |
| `.github/workflows/ci_and_release.yml` | خط CI/CD متكامل (5 وظائف): اختبارات الخادم، بناء الويب، بناء Android APK/AAB، بناء Windows x64 + مثبّت `.exe`، وتحقق بناء iOS |
| `docs/` | الوثائق الهندسية والتشغيلية (7 مستندات كاملة) |

---

## حالة الاختبارات والتحقق

| البند | الحالة | التفاصيل |
| :--- | :--- | :--- |
| **اختبارات الخادم المركزي (`pytest`)** | **13 / 13 ناجحة** | تغطية **86%** شاملة للقواعد المحاسبية، الخزينة، الموردين، P&L، الحلقات، العقود، ميزان المراجعة، 2FA، تغيير كلمة المرور، التهيئة الإنتاجية، وSMTP |
| **بناء واجهة الويب (`tsc && vite build`)** | **ناجح (0 أخطاء)** | حزمة إنتاجية كاملة |
| **خط GitHub Actions CI/CD** | **5 / 5 وظائف ناجحة** | يبني ويرفع تلقائياً `al-akkad-windows-x64` و`al-akkad-windows-installer-exe` (`AlAkkadAccountingSetup-x64.exe`) و`al-akkad-android-release` ويتحقق من `iOS Release` |

---

## دليل التشغيل والإطلاق الإنتاجي

### 1. التشغيل الإنتاجي النظيف عبر Docker (مستحسن للإطلاق الفعلي)
```bash
cd deploy
cp .env.example .env
# عدّل .env لتعيين SECRET_KEY وكلمة مرور PostgreSQL وCORS_ORIGINS وإعدادات SMTP (اختياري)
docker compose up -d --build

# تهيئة قاعدة بيانات إنتاجية نظيفة تماماً (بدون أي بيانات تجريبية) مع حساب مدير الشركة:
docker compose exec backend python -m app.cli init-production \
  --admin-username admin \
  --admin-email admin@alakkad-media.com \
  --admin-password 'YourStrongPassword!2026' \
  --company-name 'شركة العقاد للإنتاج الإعلامي والفني' \
  --base-currency SAR
```

### 2. التشغيل المحلي للتجربة والتقييم (مع بيانات تجريبية منفصلة)
```bash
# الخادم المركزي
cd backend
pip install -r requirements.txt
alembic upgrade head
python scripts/seed_demo_data.py
uvicorn app.main:app --host 0.0.0.0 --port 8000

# واجهة الويب (في طرفية أخرى)
cd apps/web
npm install
npm run dev
```

### 3. تحميل حزم Windows وAndroid الجاهزة
- تُبنى حزم **Windows Installer (`AlAkkadAccountingSetup-x64.exe`)** و**Windows Portable x64** و**Android APK / AAB** تلقائياً في كل تشغيل لـ GitHub Actions ويمكن تحميلها مباشرة من تبويب **Actions → Artifacts**، كما يمكن تعديل رابط خادم الشركة من داخل شاشة تسجيل الدخول في التطبيق دون الحاجة لإعادة البناء.

### 4. النشر السحابي المجاني للأبد عبر الإنترنت (Neon + Render)
- **قاعدة البيانات:** Neon PostgreSQL (مشروع `fancy-resonance-20480692` — مجانية للأبد ولا تُحذف): https://console.neon.tech/app/projects/fancy-resonance-20480692/
- **الخادم:** Render.com Blueprint من ملف `render.yaml` (خطة Free) على الفرع `main`.
- الصق رابط Neon في متغير البيئة `DATABASE_URL` فقط، وسيقوم Render بتشغيل `alembic upgrade head && python -m app.cli init-db` ثم الخادم.
- الدليل الكامل خطوة بخطوة: [`docs/09_free_cloud_neon_render_deploy.md`](docs/09_free_cloud_neon_render_deploy.md)

