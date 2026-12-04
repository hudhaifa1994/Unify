from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.auth import Permission, Role, RolePermission, User, UserRole
from app.models.program import ExpenseCategory
from app.models.system import Currency, ExchangeRate, SystemSetting
from app.models.team import JobRole
from app.models.treasury import ApprovalRule, TreasuryAccount

# Complete granular permission catalog (enforced server-side)
PERMISSIONS_CATALOG: list[tuple[str, str, str, str]] = [
    # (code, module, action, name_ar)
    ("dashboard.view", "dashboard", "view", "عرض لوحة التحكم"),
    ("programs.view", "programs", "view", "عرض البرامج والمشاريع"),
    ("programs.create", "programs", "create", "إنشاء برنامج جديد"),
    ("programs.edit", "programs", "edit", "تعديل بيانات البرنامج"),
    ("programs.archive", "programs", "archive", "أرشفة أو تغيير حالة البرنامج"),
    ("budgets.view", "budgets", "view", "عرض الميزانيات"),
    ("budgets.edit", "budgets", "edit", "تعديل بنود ومبالغ الميزانية"),
    ("budgets.approve", "budgets", "approve", "اعتماد ميزانيات البرامج"),
    ("budgets.override", "budgets", "override", "اعتماد تجاوز الميزانية الموثّق"),
    ("categories.manage", "budgets", "manage_categories", "إدارة بنود وتصنيفات الميزانية"),
    ("expenses.view", "expenses", "view", "عرض المصروفات"),
    ("expenses.create", "expenses", "create", "تسجيل مصروف أو طلب صرف"),
    ("expenses.edit", "expenses", "edit", "تعديل المصروفات غير المعتمدة"),
    ("expenses.approve", "expenses", "approve", "اعتماد المصروفات"),
    ("expenses.disburse", "expenses", "disburse", "صرف المصروفات وإصدار السندات"),
    ("expenses.reverse", "expenses", "reverse", "عكس المصروفات محاسبياً"),
    ("team.view", "team", "view", "عرض فريق العمل والمستحقات"),
    ("team.manage", "team", "manage", "إدارة أعضاء الفريق والعقود"),
    ("team.job_roles.manage", "team", "manage_roles", "إدارة الأدوار الوظيفية للفريق"),
    ("entitlements.create", "team", "create_entitlement", "إنشاء مستحقات مالية"),
    ("entitlements.approve", "team", "approve_entitlement", "اعتماد المستحقات والتعديلات"),
    ("entitlements.pay", "team", "pay_entitlement", "صرف دفعات المستحقات"),
    ("entitlements.cancel", "team", "cancel_entitlement", "إلغاء مستحق أو عكس دفعة"),
    ("advances.view", "advances", "view", "عرض السلف والتسويات"),
    ("advances.create", "advances", "create", "طلب أو إنشاء سلفة"),
    ("advances.approve", "advances", "approve", "اعتماد السلف"),
    ("advances.disburse", "advances", "disburse", "صرف السلف"),
    ("advances.settle", "advances", "settle", "تسوية السلف واسترداد المتبقي"),
    ("vouchers.view", "vouchers", "view", "عرض وطباعة سندات الصرف"),
    ("vouchers.reverse", "vouchers", "reverse", "عكس سند صرف"),
    ("approvals.view", "approvals", "view", "عرض طلبات الاعتماد"),
    ("approvals.decide", "approvals", "decide", "البت في طلبات الاعتماد"),
    ("reports.view", "reports", "view", "عرض التقارير المالية"),
    ("reports.export", "reports", "export", "تصدير التقارير PDF وExcel وCSV"),
    ("attachments.view", "attachments", "view", "عرض وتحميل المرفقات والأرشيف"),
    ("attachments.upload", "attachments", "upload", "رفع المستندات والمرفقات"),
    ("users.view", "users", "view", "عرض المستخدمين والأدوار"),
    ("users.manage", "users", "manage", "إدارة المستخدمين والأدوار والصلاحيات"),
    ("audit.view", "audit", "view", "الاطلاع على سجل التدقيق"),
    ("settings.view", "settings", "view", "عرض إعدادات النظام والعملات"),
    ("settings.manage", "settings", "manage", "تعديل الإعدادات وأسعار الصرف"),
    ("backup.manage", "backup", "manage", "إدارة النسخ الاحتياطي والاستعادة والترحيل"),
    ("notifications.view", "notifications", "view", "عرض الإشعارات"),
    # Phase 2: Treasury, Vendors, Revenues/P&L, Fiscal Locks & Tiered Approvals
    ("treasury.view", "treasury", "view", "عرض الخزينة والحسابات البنكية وحركتها"),
    ("treasury.manage", "treasury", "manage", "إدارة الخزائن والإيداع والسحب والتحويل"),
    ("vendors.view", "vendors", "view", "عرض دليل الموردين وشركات التأجير"),
    ("vendors.manage", "vendors", "manage", "إضافة وتعديل الموردين"),
    ("revenues.view", "revenues", "view", "عرض إيرادات البرامج وتقرير الربحية P&L"),
    ("revenues.manage", "revenues", "manage", "تسجيل وتحصيل إيرادات ورعايات البرامج"),
    ("governance.manage", "governance", "manage", "إقفال الفترات المالية ومصفوفة الاعتمادات"),
    ("debts.view", "debts", "view", "عرض ديون والتزامات البرامج"),
    ("debts.create", "debts", "create", "تسجيل ديون والتزامات على البرنامج"),
    ("debts.pay", "debts", "pay", "سداد ديون البرامج وإصدار سندات الصرف"),
]

# 7 Standard Enterprise Roles (Section 8)
ROLES_CATALOG: dict[str, tuple[str, str, str, list[str]]] = {
    "system_admin": (
        "مدير النظام",
        "System Administrator",
        "صلاحيات كاملة لإدارة النظام والمستخدمين والصلاحيات والإعدادات والنسخ الاحتياطي.",
        [p[0] for p in PERMISSIONS_CATALOG],
    ),
    "general_manager": (
        "المدير العام",
        "General Manager",
        "الاطلاع على كافة المؤشرات والتقارير واعتماد الميزانيات والمصروفات والمستحقات والسلف وتجاوزات الميزانية.",
        [
            "dashboard.view",
            "programs.view",
            "programs.create",
            "programs.edit",
            "programs.archive",
            "budgets.view",
            "budgets.approve",
            "budgets.override",
            "expenses.view",
            "expenses.approve",
            "team.view",
            "entitlements.approve",
            "advances.view",
            "advances.approve",
            "vouchers.view",
            "approvals.view",
            "approvals.decide",
            "reports.view",
            "reports.export",
            "attachments.view",
            "audit.view",
            "notifications.view",
            "treasury.view",
            "vendors.view",
            "revenues.view",
            "governance.manage",
            "debts.view",
            "debts.create",
            "debts.pay",
        ],
    ),
    "financial_manager": (
        "المدير المالي",
        "Financial Manager",
        "إدارة الميزانيات والمصروفات والمستحقات والسلف والسندات والتقارير المالية وأسعار الصرف.",
        [
            "dashboard.view",
            "programs.view",
            "programs.edit",
            "budgets.view",
            "budgets.edit",
            "budgets.approve",
            "budgets.override",
            "categories.manage",
            "expenses.view",
            "expenses.create",
            "expenses.edit",
            "expenses.approve",
            "expenses.disburse",
            "expenses.reverse",
            "team.view",
            "team.manage",
            "entitlements.create",
            "entitlements.approve",
            "treasury.view",
            "treasury.manage",
            "vendors.view",
            "vendors.manage",
            "revenues.view",
            "revenues.manage",
            "governance.manage",
            "debts.view",
            "debts.create",
            "debts.pay",
            "entitlements.pay",
            "entitlements.cancel",
            "advances.view",
            "advances.create",
            "advances.approve",
            "advances.disburse",
            "advances.settle",
            "vouchers.view",
            "vouchers.reverse",
            "approvals.view",
            "approvals.decide",
            "reports.view",
            "reports.export",
            "attachments.view",
            "attachments.upload",
            "audit.view",
            "settings.view",
            "settings.manage",
            "notifications.view",
        ],
    ),
    "accountant": (
        "المحاسب",
        "Accountant",
        "تسجيل المصروفات والسلف والتسويات وإعداد سندات الصرف وصرف الدفعات المعتمدة.",
        [
            "dashboard.view",
            "programs.view",
            "budgets.view",
            "expenses.view",
            "expenses.create",
            "expenses.edit",
            "expenses.disburse",
            "team.view",
            "entitlements.create",
            "entitlements.pay",
            "advances.view",
            "advances.create",
            "advances.disburse",
            "advances.settle",
            "vouchers.view",
            "approvals.view",
            "reports.view",
            "reports.export",
            "attachments.view",
            "attachments.upload",
            "settings.view",
            "notifications.view",
            "treasury.view",
            "treasury.manage",
            "vendors.view",
            "vendors.manage",
            "revenues.view",
            "debts.view",
            "debts.create",
            "debts.pay",
        ],
    ),
    "program_production_manager": (
        "مدير إنتاج برنامج",
        "Program Production Manager",
        "صلاحية محصورة بالبرنامج المُسند إليه فقط لعرض وتسجيل مصروفات وديون البرنامج مع المزامنة التلقائية الفورية لحساب المدير.",
        [
            "programs.view",
            "budgets.view",
            "expenses.view",
            "expenses.create",
            "expenses.edit",
            "debts.view",
            "debts.create",
            "notifications.view",
        ],
    ),
    "production_manager": (
        "مدير الإنتاج",
        "Production Manager",
        "إدارة البرامج وفريق العمل والعقود وطلبات المصروفات والسلف الخاصة بالإنتاج.",
        [
            "dashboard.view",
            "programs.view",
            "programs.create",
            "programs.edit",
            "budgets.view",
            "budgets.edit",
            "expenses.view",
            "expenses.create",
            "expenses.edit",
            "team.view",
            "team.manage",
            "team.job_roles.manage",
            "entitlements.create",
            "advances.view",
            "advances.create",
            "vouchers.view",
            "approvals.view",
            "reports.view",
            "attachments.view",
            "attachments.upload",
            "notifications.view",
            "debts.view",
            "debts.create",
        ],
    ),
    "employee": (
        "الموظف",
        "Employee",
        "تسجيل طلبات الصرف والسلف ورفع الفواتير والاطلاع على حالة المعاملات المسموح بها.",
        [
            "dashboard.view",
            "programs.view",
            "expenses.view",
            "expenses.create",
            "advances.view",
            "advances.create",
            "attachments.view",
            "attachments.upload",
            "notifications.view",
        ],
    ),
    "auditor": (
        "المراجع",
        "Auditor",
        "صلاحيات قراءة شاملة لمراجعة العمليات والتقارير وسجل التدقيق دون أي صلاحية تعديل.",
        [
            "dashboard.view",
            "programs.view",
            "budgets.view",
            "expenses.view",
            "team.view",
            "advances.view",
            "vouchers.view",
            "approvals.view",
            "reports.view",
            "reports.export",
            "attachments.view",
            "audit.view",
            "settings.view",
            "notifications.view",
            "treasury.view",
            "vendors.view",
            "revenues.view",
            "debts.view",
        ],
    ),
}

# 7 Mandatory Default Budget Categories (Section 7.3)
DEFAULT_EXPENSE_CATEGORIES = [
    ("transport", "المواصلات", "Transportation", False, 1),
    ("catering", "التغذية والإعاشة", "Catering & Subsistence", False, 2),
    ("wages", "الأجور", "Wages & Crew Entitlements", True, 3),
    ("petty_cash", "النثريات", "Petty Cash & Miscellaneous", False, 4),
    ("contingency", "المخاطر والطوارئ", "Risks & Contingency", False, 5),
    ("coordination", "التنسيق", "Coordination", False, 6),
    ("prizes", "الجوائز", "Prizes & Awards", False, 7),
]

# 17 Mandatory Default Production Job Roles (Section 7.5.ب)
DEFAULT_JOB_ROLES = [
    ("المنتج التنفيذي", "Executive Producer"),
    ("مدير الإنتاج", "Production Manager"),
    ("المخرج", "Director"),
    ("مساعد المخرج", "Assistant Director"),
    ("مدير التصوير", "Director of Photography"),
    ("المصور", "Camera Operator"),
    ("مهندس الصوت", "Sound Engineer"),
    ("فني الإضاءة", "Lighting Technician"),
    ("المونتير", "Video Editor"),
    ("كاتب المحتوى والسيناريو", "Content & Script Writer"),
    ("المذيع أو مقدم البرنامج", "Host / Presenter"),
    ("المراسل", "Correspondent / Reporter"),
    ("المعدّون", "Program Researchers / Producers"),
    ("المصمم الجرافيكي", "Graphic Designer"),
    ("مسؤول منصات التواصل الاجتماعي", "Social Media Manager"),
    ("الفنيون وعمال الإنتاج", "Production Crew & Technicians"),
    ("أدوار أخرى", "Other Roles"),
]


def seed_core_reference_data(db: Session) -> None:
    """Idempotently initialize required reference data (safe to run at every startup)."""
    # 1. Permissions
    perm_map: dict[str, Permission] = {}
    for code, module, action, name_ar in PERMISSIONS_CATALOG:
        perm = db.scalar(select(Permission).where(Permission.code == code))
        if not perm:
            perm = Permission(code=code, module=module, action=action, name_ar=name_ar)
            db.add(perm)
            db.flush()
        perm_map[code] = perm

    # 2. Roles & RolePermissions
    role_map: dict[str, Role] = {}
    for code, (name_ar, name_en, desc, perm_codes) in ROLES_CATALOG.items():
        role = db.scalar(select(Role).where(Role.code == code))
        if not role:
            role = Role(code=code, name_ar=name_ar, name_en=name_en, description=desc, is_system=True)
            db.add(role)
            db.flush()
            for p_code in perm_codes:
                db.add(RolePermission(role_id=role.id, permission_id=perm_map[p_code].id))
        else:
            existing_pids = set(
                db.scalars(select(RolePermission.permission_id).where(RolePermission.role_id == role.id)).all()
            )
            for p_code in perm_codes:
                pid = perm_map[p_code].id
                if pid not in existing_pids:
                    db.add(RolePermission(role_id=role.id, permission_id=pid))
        role_map[code] = role

    # 3. Currencies (SAR base, USD, YER)
    currencies = [
        ("SAR", "ريال سعودي", "Saudi Riyal", "ر.س", True),
        ("USD", "دولار أمريكي", "US Dollar", "$", False),
        ("YER", "ريال يمني", "Yemeni Rial", "ر.ي", False),
    ]
    for code, name_ar, name_en, symbol, is_base in currencies:
        cur = db.scalar(select(Currency).where(Currency.code == code))
        if not cur:
            db.add(Currency(code=code, name_ar=name_ar, name_en=name_en, symbol=symbol, is_base=is_base, is_active=True))
    db.flush()

    # 4. Initial Reference Exchange Rates (to base SAR; editable in Settings without altering historical records)
    initial_rates = [
        ("USD", "SAR", Decimal("3.750000"), "سعر الصرف المرجعي الافتراضي"),
        ("YER", "SAR", Decimal("0.007000"), "سعر الصرف المرجعي الافتراضي (قابل للتعديل من الإعدادات)"),
        ("SAR", "USD", Decimal("0.266667"), "سعر الصرف المرجعي الافتراضي"),
    ]
    for f_code, t_code, rate_val, note in initial_rates:
        exists = db.scalar(
            select(ExchangeRate).where(
                ExchangeRate.from_currency_code == f_code,
                ExchangeRate.to_currency_code == t_code,
            )
        )
        if not exists:
            db.add(
                ExchangeRate(
                    from_currency_code=f_code,
                    to_currency_code=t_code,
                    rate=rate_val,
                    effective_date=date(2026, 1, 1),
                    notes=note,
                )
            )

    # 5. Default 7 Expense Categories
    for code, name_ar, name_en, is_wages, sort_order in DEFAULT_EXPENSE_CATEGORIES:
        cat = db.scalar(select(ExpenseCategory).where(ExpenseCategory.code == code))
        if not cat:
            db.add(
                ExpenseCategory(
                    code=code,
                    name_ar=name_ar,
                    name_en=name_en,
                    is_wages=is_wages,
                    is_default=True,
                    sort_order=sort_order,
                    is_active=True,
                )
            )

    # 6. Default 17 Production Job Roles
    for idx, (name_ar, name_en) in enumerate(DEFAULT_JOB_ROLES, start=1):
        jr = db.scalar(select(JobRole).where(JobRole.name_ar == name_ar))
        if not jr:
            db.add(JobRole(name_ar=name_ar, name_en=name_en, is_default=True, is_active=True, sort_order=idx))

    # 7. Default System Settings
    default_settings = [
        ("company_name_ar", "شركة العقاد للإنتاج الإعلامي والفني", "اسم الشركة بالعربية"),
        ("company_name_en", "AL AKKAD MEDIA & ARTISTIC PRODUCTION", "اسم الشركة بالإنجليزية"),
        ("system_name_ar", "العقاد – النظام المحاسبي", "اسم البرنامج بالعربية"),
        ("system_name_en", "AL AKKAD – ACCOUNTING SYSTEM", "اسم البرنامج بالإنجليزية"),
        ("base_currency", "SAR", "العملة الأساسية للنظام"),
        ("budget_warning_threshold_pct", "85", "نسبة التنبيه عند الاقتراب من تجاوز الميزانية (%)"),
        ("voucher_prefix", "AKD-PV", "بادئة ترقيم سندات الصرف"),
        ("advance_prefix", "AKD-ADV", "بادئة ترقيم السلف"),
    ]
    for key, val, desc in default_settings:
        s = db.scalar(select(SystemSetting).where(SystemSetting.key == key))
        if not s:
            db.add(SystemSetting(key=key, value=val, description=desc))

    # 8. Default Treasury Accounts (Cashbox & Main Bank)
    if not db.scalar(select(TreasuryAccount.id).limit(1)):
        db.add(
            TreasuryAccount(
                code="CASH-MAIN",
                name_ar="الصندوق النقدي الرئيسي – العقاد",
                account_type="cashbox",
                currency_code="SAR",
                opening_balance=Decimal("250000.00"),
                is_default=True,
                is_active=True,
                notes="الصندوق الافتراضي للمصروفات النقدية والسلف واسترداد العهد.",
            )
        )
        db.add(
            TreasuryAccount(
                code="BANK-MAIN",
                name_ar="الحساب البنكي الرئيسي – شركة العقاد",
                account_type="bank",
                currency_code="SAR",
                bank_name="مصرف الراجحي – حساب الشركة",
                iban="SA0000000000000000000000",
                opening_balance=Decimal("1000000.00"),
                is_default=True,
                is_active=True,
                notes="الحساب البنكي الافتراضي للتحويلات والشيكات وتحصيل الإيرادات.",
            )
        )

    # 9. Default Tiered Approval Matrix Rules
    if not db.scalar(select(ApprovalRule.id).limit(1)):
        db.add(
            ApprovalRule(
                entity_type="expense",
                step_order=1,
                min_amount_base=Decimal("0.00"),
                max_amount_base=None,
                required_role_code="financial_manager",
                description_ar="المستوى الأول: اعتماد المدير المالي لكافة المصروفات",
                is_active=True,
            )
        )
        db.add(
            ApprovalRule(
                entity_type="expense",
                step_order=2,
                min_amount_base=Decimal("25000.00"),
                max_amount_base=None,
                required_role_code="general_manager",
                description_ar="المستوى الثاني: اعتماد المدير العام للمصروفات التي تبلغ 25,000 فأكثر",
                is_active=True,
            )
        )

    # 10. Default System Admin account (only if no users exist yet)
    any_user = db.scalar(select(User.id).limit(1))
    if not any_user:
        admin = User(
            username="admin",
            email="admin@alakkad.media",
            full_name="مدير النظام – العقاد",
            password_hash=hash_password("Admin@2026!"),
            is_active=True,
            is_superuser=True,
        )
        db.add(admin)
        db.flush()
        db.add(UserRole(user_id=admin.id, role_id=role_map["system_admin"].id, program_id=None))

    db.commit()
