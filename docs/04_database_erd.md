# مخطط قاعدة البيانات والعلاقات (Database ERD & Data Dictionary)
**محرك قاعدة البيانات الإنتاجي:** PostgreSQL 16 (عبر SQLAlchemy 2.0 + Alembic)  
**الالتزام بدقة الأرقام:** جميع الحقول المالية من نوع `NUMERIC(18, 2)` وأسعار الصرف `NUMERIC(18, 6)` — لا يوجد أي حقل مالي من نوع `FLOAT`.

---

## 1. مخطط العلاقات الرئيسي (ERD)

```mermaid
erDiagram
    USERS ||--o{ USER_ROLES : has
    ROLES ||--o{ USER_ROLES : assigned
    ROLES ||--o{ ROLE_PERMISSIONS : grants
    PERMISSIONS ||--o{ ROLE_PERMISSIONS : includes
    USERS ||--o{ REFRESH_TOKENS : owns
    USERS ||--o{ NOTIFICATIONS : receives
    USERS ||--o{ AUDIT_LOGS : performs

    CURRENCIES ||--o{ EXCHANGE_RATES : converts
    CURRENCIES ||--o{ PROGRAMS : denominated_in

    PROGRAMS ||--|| PROGRAM_BUDGETS : has_budget
    PROGRAM_BUDGETS ||--o{ BUDGET_ITEMS : contains
    EXPENSE_CATEGORIES ||--o{ BUDGET_ITEMS : classifies
    BUDGET_ITEMS ||--o{ BUDGET_REVISION_LOGS : audited_by

    TEAM_MEMBERS ||--o{ PROGRAM_TEAM_MEMBERS : participates_in
    PROGRAMS ||--o{ PROGRAM_TEAM_MEMBERS : includes
    JOB_ROLES ||--o{ PROGRAM_TEAM_MEMBERS : defines_role
    PROGRAM_TEAM_MEMBERS ||--o{ CONTRACTS : governed_by
    CONTRACTS ||--o{ ENTITLEMENTS : generates
    ENTITLEMENTS ||--o{ ENTITLEMENT_INSTALLMENTS : scheduled_as
    ENTITLEMENTS ||--o{ ENTITLEMENT_ADJUSTMENTS : adjusted_by
    ENTITLEMENTS ||--o{ PAYMENTS : paid_via
    ENTITLEMENT_INSTALLMENTS ||--o{ PAYMENTS : settles

    PROGRAMS ||--o{ EXPENSES : incurs
    BUDGET_ITEMS ||--o{ EXPENSES : charged_to
    BENEFICIARIES ||--o{ EXPENSES : paid_to
    PAYMENT_VOUCHERS ||--o| EXPENSES : evidences
    PAYMENT_VOUCHERS ||--o| PAYMENTS : evidences

    PROGRAMS ||--o{ ADVANCES : issues
    BUDGET_ITEMS ||--o{ ADVANCES : reserves_on
    BENEFICIARIES ||--o{ ADVANCES : held_by
    ADVANCES ||--o{ ADVANCE_SETTLEMENTS : settled_by
    ADVANCE_SETTLEMENTS ||--o| EXPENSES : creates_when_expense

    APPROVAL_REQUESTS ||--o{ APPROVAL_ACTIONS : decided_by
```

---

## 2. قاموس الجداول الأساسية (28 كياناً مترابطاً)

| # | الجدول | الوصف والغرض المحاسبي |
|---|---|---|
| 1 | `users` | حسابات المستخدمين، حالة التفعيل، محاولات الدخول الفاشلة، وقت القفل |
| 2 | `roles` | الأدوار (7 أدوار قياسية + أدوار مخصصة قابلة للإنشاء) |
| 3 | `permissions` | الصلاحيات الذرية على مستوى الوحدة والعملية والاعتماد والتصدير |
| 4 | `role_permissions` | جدول ربط الأدوار بالصلاحيات |
| 5 | `user_roles` | جدول ربط المستخدمين بالأدوار مع دعم تقييد الصلاحية على برنامج محدد (`program_id`) |
| 6 | `refresh_tokens` | رموز التحديث المجزأة لإدارة الجلسات وإلغائها |
| 7 | `currencies` | العملات المدعومة (`SAR`, `USD`, `YER`) والعملة الأساسية للنظام |
| 8 | `exchange_rates` | سجل أسعار الصرف التاريخية دون تعديل السجلات السابقة |
| 9 | `programs` | البرامج والمشاريع الإنتاجية، القناة، الحلقات، التواريخ، المدير، الحالة |
| 10 | `program_budgets` | رأس ميزانية كل برنامج وحالة اعتمادها |
| 11 | `expense_categories` | فئات/بنود الميزانية (الـ 7 الأساسية + البنود المخصصة) مع علامة `is_wages` لربط بند الأجور |
| 12 | `budget_items` | تفاصيل المبلغ المعتمد لكل بند داخل ميزانية البرنامج |
| 13 | `budget_revision_logs` | سجل تاريخي لكل تعديل في مبالغ أو أسماء بنود الميزانية |
| 14 | `beneficiaries` | سجل موحد للمستفيدين (أفراد/موردين/أعضاء فريق) لإصدار كشف حساب المستفيد |
| 15 | `job_roles` | الأدوار الوظيفية للإنتاج الإعلامي (17 دوراً قابلة للتخصيص) |
| 16 | `team_members` | الملف المركزي الموحد للشخص (لا يتكرر عند مشاركته في أكثر من برنامج) |
| 17 | `program_team_members` | مشاركة الشخص في برنامج محدد بدوره الوظيفي وتواريخه وحالته |
| 18 | `contracts` | عقد العضو داخل البرنامج ونوع التعاقد (`fixed`, `per_episode`, `daily`, `monthly`, `per_task`, `installments`) ومعاملات الاحتساب |
| 19 | `entitlements` | المستحقات المالية المرتبطة بالعقد وبند الأجور مع `approved_amount`, `adjusted_amount`, `paid_amount`, `status` |
| 20 | `entitlement_installments` | جدولة دفعات المستحق وتواريخ الاستحقاق |
| 21 | `entitlement_adjustments` | الخصومات أو التسويات الموثقة على المستحق مع سبب التعديل والمعتمد |
| 22 | `payments` | حركات الصرف الفعلية لمستحقات الفريق مرتبطة بذرية مع سند الصرف وحركة المصروف |
| 23 | `payment_vouchers` | سندات الصرف الموحدة ذات الترقيم الفريد وحالة الاعتماد والعكس |
| 24 | `expenses` | سجل المصروفات الفعلية والمعتمدة (مع `source_type` و`source_ref_id` لمنع التكرار والعكس المحاسبي) |
| 25 | `advances` | السلف/العهد المالية، المبلغ، المسوّى كمصروف، المسترد نقداً، والحالة |
| 26 | `advance_settlements` | تفاصيل تسويات السلفة (`expense` أو `cash_return`) مع ربط المصروف والفاتورة |
| 27 | `approval_requests` / `approval_actions` | طلبات الاعتماد وسلسلة الموافقات والرفض مع الأسباب |
| 28 | `attachments` / `notifications` / `audit_logs` / `idempotency_records` / `system_settings` / `backup_records` | الأرشفة، الإشعارات، التدقيق غير القابل للتعديل، منع التكرار، إعدادات النظام، وسجل النسخ الاحتياطية |
