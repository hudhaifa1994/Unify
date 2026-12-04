# التصميم المعماري للنظام (System Architecture)
**النظام:** العقاد – النظام المحاسبي (`AL AKKAD – ACCOUNTING SYSTEM`)

---

## 1. النظرة المعمارية الشاملة

```text
+-----------------------------------+      +------------------------------------+      +-----------------------------------+
|  Flutter Desktop App (Windows)    |      |  Flutter Mobile App (Android/iOS)  |      |  Enterprise Web App (React/Vite)  |
|  - Dedicated Sidebar & Tables     |      |  - Touch-First Bottom Navigation   |      |  - Immediate Browser Live Access  |
|  - Riverpod + Dio + RTL Material3 |      |  - Offline Cache + Sync Queue      |      |  - Full 12 Modules & 8 Prog Tabs  |
+-----------------+-----------------+      +-----------------+------------------+      +-----------------+-----------------+
                  |                                          |                                           |
                  +------------------------------------------+-------------------------------------------+
                                                             | HTTPS / REST API (JSON + Bearer JWT + Idempotency-Key)
                                                             v
                  +--------------------------------------------------------------------------------------+
                  |                     FastAPI Central Backend (Python 3.11+)                           |
                  |  +------------------+  +------------------+  +------------------+  +---------------+ |
                  |  | Auth & RBAC Guard|  | Idempotency Layer|  | Accounting Engine|  | Audit Logger  | |
                  |  +------------------+  +------------------+  +------------------+  +---------------+ |
                  |  +------------------+  +------------------+  +------------------+  +---------------+ |
                  |  | Approval Engine  |  | Reports PDF/XLSX |  | Storage (S3/FS)  |  | Backup/Restore| |
                  |  +------------------+  +------------------+  +------------------+  +---------------+ |
                  +------------------------------------------+-------------------------------------------+
                                                             | SQLAlchemy 2.0 (Atomic ACID Transactions) + Alembic
                                                             v
                  +------------------------------------------+-------------------------------------------+
                  |     PostgreSQL 16 (Production) / SQLite (Local & Automated Testing)                  |
                  |     + Organized Attachment Storage (storage/{program_id}/{year}/{doc_type}/...)      |
                  +--------------------------------------------------------------------------------------+
```

---

## 2. محرك الحسابات والفصل المحاسبي الصارم

يعتمد المحرك المحاسبي في `backend/app/services/accounting.py` على معادلات منفصلة ودقيقة على مستوى **كل بند ميزانية** وعلى مستوى **البرنامج بالكامل** (بالعملة الأساسية للنظام وبالعملة الأصلية للبرنامج):

1. **الميزانية المعتمدة (`approved_budget`):**  
   مجموع `BudgetItem.approved_amount` للبنود الفعالة في البرنامج.
2. **المصروفات الفعلية (`actual_spent`):**  
   مجموع `Expense.amount_base` للحركات ذات الحالة `disbursed` فقط (بما يشمل الصرف المباشر `direct`، ودفعات فريق العمل المصروفة `entitlement_payment`، ومصروفات تسوية السلف `advance_settlement`، مع استبعاد الحركات المعكوسة `reversed`).  
   - **قاعدة منع الازدواجية:** يوجد قيد فريد `(source_type, source_ref_id)` يضمن استحالة تسجيل أي دفعة مستحق أو تسوية سلفة كمصروف فعلي أكثر من مرة.
3. **الالتزامات / المستحقات المعتمدة غير المدفوعة (`committed_unpaid`):**  
   - لبند «الأجور»: مجموع `(net_approved_amount - paid_amount)` لجميع `Entitlement` بحالة `approved`, `partially_paid`, `overdue`.
   - لباقي البنود: مجموع `Expense` المعتمدة التي لم تُصرف بعد (`status == 'approved'`).
4. **السلف المصروفة غير المسوّاة المحجوزة (`reserved_advances`):**  
   مجموع `Advance.remaining_unsettled_amount` للسلف بحالة `disbursed`, `settling`, `partially_settled`.  
   - **منع ازدواجية السلف:** عند صرف سلفة بقيمة `A`، لا يرتفع `actual_spent` بل يرتفع `reserved_advances` بـ `A`. عند تسوية `E` كمصروف فعلي بفواتير، يرتفع `actual_spent` بـ `E` وينخفض `reserved_advances` بـ `E`. وعند إرجاع `R` نقداً، ينخفض `reserved_advances` بـ `R` دون أي أثر على `actual_spent`.
5. **التمييز بين الرصيدين المتبقيين (متطلب إلزامي — القسم 13):**
   - **الرصيد المتاح للصرف النقدي من الميزانية (`remaining_cash_budget`):**  
     `= approved_budget - actual_spent`
   - **الرصيد المتاح للالتزامات الجديدة (`remaining_available_for_commitment`):**  
     `= approved_budget - actual_spent - committed_unpaid - reserved_advances`
6. **نسبة الاستهلاك الفعلي (`actual_consumption_pct`)** ونسبة **إجمالي الارتباط (`total_utilization_pct`)**: تُحسبان منفصلتين بوضوح لتنبيه الإدارة قبل تجاوز الميزانية.

---

## 3. المزامنة والعمل دون اتصال في تطبيق الهاتف (`Offline-First Queue`)

1. يخزّن التطبيق محلياً (عبر `shared_preferences` / `sqflite` مشفرة لكل مستخدم) لقطات القراءة المصرّح بها فقط وفق صلاحيات المستخدم.
2. أي عملية إنشاء (طلب مصروف، إرفاق صورة فاتورة، طلب سلفة) في غياب الشبكة تُحفظ محلياً بحالة **`بانتظار المزامنة (Pending Sync)`** مع مفتاح `Idempotency-Key` (UUID v4) مُولّد محلياً.
3. **لا تُعرض العملية أبداً كمعتمدة أو مصروفة قبل استجابة الخادم المركزي وتأكيدها.**
4. عند عودة الاتصال، ينفّذ `OfflineSyncService` قائمة الانتظار تسلسلياً مع التحقق من التعارضات (`409 Conflict` / تغير حالة البرنامج أو الميزانية) وإعادة المحاولة الآمنة دون أي تكرار مالي بفضل `Idempotency-Key`.

---

## 4. الأمان والصلاحيات (Defense in Depth)

- **المصادقة:** `JWT Access Token` قصير العمر + `Refresh Token` محفوظ بتجزئة `SHA-256` في جدول `refresh_tokens` لدعم التدوير وإلغاء الجلسات.
- **كلمات المرور:** تجزئة `bcrypt` مع قفل تلقائي للحساب بعد 5 محاولات فاشلة خلال 15 دقيقة.
- **الصلاحيات على الخادم:** جميع المسارات محمية عبر `Depends(require_permission("..."))` + فحص نطاق البرامج المصرّح بها للمستخدم (`UserProgramScope`).
- **سجل التدقيق غير القابل للتعديل (`audit_logs`):** يُسجّل كل عملية إنشاء/تعديل/اعتماد/صرف/عكس/تصدير/نسخ احتياطي مع `before_data`, `after_data`, `actor_id`, `ip_address`, `timestamp` دون أي مسار API للتعديل أو الحذف.
- **عدم الحذف النهائي:** أي معاملة مالية معتمدة أو مصروفة لا تُحذف نهائياً بل تُعكس محاسبياً بحالة `reversed` وسجل عكس مرتبط مع سبب إلزامي.
