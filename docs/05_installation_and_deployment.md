# دليل التثبيت والتشغيل والنشر — العقاد: النظام المحاسبي
**Al Akkad Accounting System — Installation, Deployment & Build Guide**

---

## 1. المتطلبات الأساسية
| المكوّن | الحد الأدنى للإنتاج |
| :--- | :--- |
| **الخادم المركزي (Backend)** | Linux Ubuntu 22.04+ أو Docker، Python 3.11+، PostgreSQL 16 (أو SQLite للتشغيل المحلي/التجريبي) |
| **تطبيق الويب (Web Client)** | Node.js 20+ (للبناء) + Nginx |
| **تطبيق سطح المكتب (Windows)** | Windows 10/11 (64-bit)، Flutter 3.24+، Visual Studio 2022 (Desktop C++)، Inno Setup 6 |
| **تطبيق Android** | Flutter 3.24+، Android SDK API 34، Java 17 |
| **تطبيق iOS** | macOS 14+، Xcode 15+، CocoaPods، حساب Apple Developer للتوقيع |

---

## 2. التشغيل الإنتاجي باستخدام Docker Compose (الموصى به)
1. انتقل إلى مجلد `deploy/` وانسخ ملف المتغيرات البيئية:
   ```bash
   cd deploy
   cp .env.example .env
   ```
2. عدّل القيم الحساسة داخل `.env` (`SECRET_KEY`, `POSTGRES_PASSWORD`, `DEFAULT_ADMIN_PASSWORD`, `CORS_ORIGINS`).
3. شغّل المنظومة (PostgreSQL + Backend + Alembic Migrations + Nginx Web):
   ```bash
   docker compose up -d --build
   ```
4. تحقق من صحة التشغيل:
   - فحص الصحة: `http://<SERVER_HOST>:8000/api/health`
   - توثيق OpenAPI التفاعلي: `http://<SERVER_HOST>:8000/api/docs`
   - واجهة الويب: `http://<SERVER_HOST>:8080`
5. في الإنتاج الفعلي: ضع شهادة SSL/TLS (Let's Encrypt أو Reverse Proxy مؤسسي مثل Nginx/Caddy) أمام المنفذ 443.

---

## 3. التشغيل المحلي المباشر (بدون Docker)
### أ. الخادم المركزي (FastAPI)
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# ترحيل قاعدة البيانات
alembic upgrade head

# (اختياري للتقييم فقط - بيانات تجريبية منفصلة)
python scripts/seed_demo_data.py

# تشغيل الخادم
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

### ب. واجهة الويب المؤسسية (React + TypeScript)
```bash
cd apps/web
npm install
npm run dev   # التطوير على المنفذ 5173 مع Proxy تلقائي لـ /api
npm run build # البناء الإنتاجي داخل dist/
```

---

## 4. بناء وتوزيع التطبيقات الأصلية (Flutter Multi-Platform)
> **ملاحظة شفافة**: في بيئة التطوير السحابية Linux لا تتوفر أدوات بناء Windows MSVC أو Android SDK أو macOS/Xcode محلياً، لذلك تم توفير كامل الشيفرة، الأصول الرسمية المشتقة بدقة من شعار العقاد، وسكربتات البناء الجاهزة وخط GitHub Actions CI/CD في `.github/workflows/ci_and_release.yml`.

### أ. بناء تطبيق Windows Desktop (`.exe` + مثبّت Inno Setup)
على جهاز Windows مُثبّت عليه Flutter وVisual Studio 2022 وInno Setup 6:
```powershell
cd deploy
.\build_windows.ps1 -ApiBaseUrl "https://accounting.alakkad-media.com/api/v1"
```
- ينسخ السكربت أيقونة ويندوز الرسمية (`assets/branding/windows_app_icon.ico`) إلى `windows/runner/resources/app_icon.ico`.
- ينتج ملف التثبيت `dist/windows/AlAkkadAccounting_Setup_1.0.0.exe`.

### ب. بناء تطبيق Android (`.apk` / `.aab`)
```bash
cd deploy
./build_mobile.sh "https://accounting.alakkad-media.com/api/v1" android
```
- ملفات الأيقونات الرسمية متوفرة مسبقاً في `apps/flutter_app/android/app/src/main/res/mipmap-*`.
- الناتج: `app-release.apk` و`app-release.aab` (جاهز للرفع على Google Play بعد إضافة `key.properties`).

### ج. بناء تطبيق iOS (`.ipa`)
على جهاز macOS مع Xcode 15+:
```bash
cd deploy
./build_mobile.sh "https://accounting.alakkad-media.com/api/v1" ios
```
- أصول `AppIcon.appiconset` الرسمية متوفرة مسبقاً في `apps/flutter_app/ios/Runner/Assets.xcassets/AppIcon.appiconset/`.

---

## 5. التحقق الآلي والاختبارات
```bash
# اختبارات Backend + قياس التغطية (>= 80%)
cd backend
pytest -v --cov=app --cov-report=term-missing

# اختبارات Flutter (على جهاز يحتوي Flutter SDK)
cd apps/flutter_app
flutter test
```
