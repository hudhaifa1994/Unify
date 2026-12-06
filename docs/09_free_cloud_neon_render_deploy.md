# النشر السحابي المجاني للأبد (Neon + Render) | Forever-Free Cloud Deployment

## نظرة عامة
هذا الدليل يشرح تشغيل **خادم العقاد المركزي عبر الإنترنت مجاناً للأبد** بربط:

| الخدمة | الدور | الخطة |
|---|---|---|
| **Neon.tech** | قاعدة بيانات PostgreSQL دائمة (لا تنتهي صلاحيتها ولا تُحذف) | Free (0.5 GB) |
| **Render.com** | تشغيل خادم FastAPI برابط HTTPS عام | Free Web Service |
| **Cron-Job.org** (اختياري) | إبقاء الخادم المجاني مستيقظاً 24/7 | Free |

> ⚠️ لا تستخدم قاعدة بيانات Render المجانية: Render يحذف قواعد البيانات المجانية بعد 30 يوماً، بينما Neon مجانية للأبد.

## بيانات المشروع
- **مشروع Neon:** `fancy-resonance-20480692`
- **المؤسسة (Organization):** `org-round-moon-46330110`
- **لوحة التحكم:** https://console.neon.tech/app/projects/fancy-resonance-20480692/

## خطوات النشر

### 1) الحصول على رابط الاتصال من Neon (لا تشاركه ولا ترفعه على Git)
1. افتح لوحة التحكم: https://console.neon.tech/app/projects/fancy-resonance-20480692/
2. اضغط **Connect** ← اختر **Connection string** ← **Copy**.
3. سيظهر رابط بالشكل:
   ```
   postgresql://neondb_owner:PASSWORD@ep-xxxx-pooler.aws.neon.tech/neondb?sslmode=require
   ```
   > استخدم رابط **Pooled connection** (يحتوي على `-pooler`) مع Render لأنه أفضل مع الخوادم ذات الاتصالات المتقطعة.
   > لا حاجة لتعديل `postgresql://` — التطبيق يحوّله تلقائياً إلى `postgresql+psycopg2://`.

### 2) النشر على Render عبر Blueprint
1. سجّل الدخول إلى https://render.com بحساب GitHub.
2. **New +** ← **Blueprint** ← اختر المستودع `hudhaifa1994/Unify` والفرع **`main`**.
3. الصق قيمة المتغير الوحيد المطلوب:
   - **`DATABASE_URL`** = رابط Neon الذي نسخته.
4. اضغط **Apply / Deploy**. سيقرأ Render ملف `render.yaml` تلقائياً:
   - `rootDir`: `backend`
   - `buildCommand`: `pip install -r requirements.txt`
   - `startCommand`: `alembic upgrade head && python -m app.cli init-db && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - `healthCheckPath`: `/api/v1/sync/ping`
   - `plan`: `free`
5. بعد ~دقيقتين يصبح الرابط جاهزاً، مثل:
   ```
   https://al-akkad-accounting-api.onrender.com
   ```

### 3) النشر اليدوي (بديل عن Blueprint)
| الإعداد | القيمة |
|---|---|
| Root Directory | `backend` |
| Runtime | Python 3 |
| Build Command | `pip install -r requirements.txt` |
| Start Command | `alembic upgrade head && python -m app.cli init-db && uvicorn app.main:app --host 0.0.0.0 --port $PORT` |
| Instance Type | Free |
| `DATABASE_URL` | رابط Neon (Pooled) |
| `ENVIRONMENT` | `production` |
| `CORS_ORIGINS` | `*` |
| `SECRET_KEY` | نص عشوائي طويل (32 حرفاً على الأقل) |

## ربط الأجهزة بعد النشر
1. افتح رابط Render في المتصفح ← تظهر صفحة عربية بها زر **«نسخ كود ربط الأجهزة (AKKAD-LINK)»**.
2. على جهاز المدير: تطبيق العقاد ← **«ربط الأجهزة»** ← الصق الكود ← **اختبار الاتصال والربط**.
3. اضغط **«رفع الحسابات المحلية للخادم»** لنقل بياناتك الحالية إلى السحابة.
4. أرسل نفس كود `AKKAD-LINK://...` للموظفين — وأي حساب جديد يُضاف سيظهر لديهم فوراً (مزامنة كل 15 ثانية).

## إبقاء الخادم المجاني مستيقظاً (اختياري)
1. سجّل في https://cron-job.org مجاناً.
2. **Create Cronjob** بالرابط:
   ```
   https://<your-app>.onrender.com/api/v1/sync/ping
   ```
3. التكرار: **كل 10 دقائق**.

## ملاحظات أمنية
- ملف `backend/.env` مُستثنى من Git عبر `.gitignore`. استخدم `backend/.env.example` كقالب محلي فقط.
- لا تلصق رابط قاعدة البيانات في المحادثات أو الصور أو المستودع.
- لتغيير كلمة مرور قاعدة البيانات: Neon Console ← Project ← **Roles** ← Reset password، ثم حدّث `DATABASE_URL` في Render.

## استكشاف الأخطاء
| المشكلة | الحل |
|---|---|
| `Connection refused` من Neon | تأكد من وجود `?sslmode=require` في نهاية الرابط |
| `too many connections` | استخدم رابط `-pooler` من Neon |
| الخادم بطيء عند أول طلب | الخطة المجانية تدخل وضع السكون بعد 15 دقيقة — استخدم Cron-Job.org |
| `alembic upgrade head` يفشل | تأكد أن `DATABASE_URL` صحيح في Environment Variables وليس في الكود |

---
**تصميم وتطوير:** المهندس / حذيفة الحميري — `+967776604099` — `@h_iaa94`
