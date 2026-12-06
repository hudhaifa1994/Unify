"""
SEPARATE Test / Demonstration Dataset Loader (NOT loaded automatically in production!).
Run explicitly when setting up a demo/evaluation environment:
    python scripts/seed_demo_data.py
"""
import sys
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select
from app.core.database import Base, SessionLocal, engine
from app.core.security import hash_password, utcnow
import app.models  # noqa: F401
from app.models.auth import Role, User, UserRole
from app.models.program import BudgetItem, ExpenseCategory, Program, ProgramBudget
from app.models.team import JobRole, ProgramTeamMember, TeamMember
from app.services.advance_service import approve_advance, create_advance, disburse_advance, settle_advance
from app.services.currency_service import convert_to_base
from app.services.entitlement_service import (
    approve_entitlement,
    create_contract_and_entitlement,
    disburse_entitlement_payment,
    generate_team_member_code,
)
from app.services.expense_service import approve_expense, create_expense, disburse_expense
from app.services.seed_service import seed_core_reference_data
from app.services.voucher_service import get_or_create_beneficiary


def seed_demo() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_core_reference_data(db)
        admin = db.scalar(select(User).where(User.username == "admin"))
        if db.scalar(select(Program).where(Program.code == "PRG-DEMO-01")):
            print("Demo dataset already loaded.")
            return

        # Additional Demo Users per Role (passwords clearly documented in admin guide)
        roles = {r.code: r for r in db.scalars(select(Role)).all()}
        demo_users = [
            ("gm", "gm@alakkad.media", "أ. طارق العقاد (المدير العام)", "Gm@2026!", "general_manager"),
            ("finance", "finance@alakkad.media", "أ. سارة المنصور (المدير المالي)", "Fin@2026!", "financial_manager"),
            ("accountant", "acc@alakkad.media", "أ. خالد الحربي (المحاسب)", "Acc@2026!", "accountant"),
            ("producer", "prod@alakkad.media", "أ. فهد العتيبي (مدير الإنتاج)", "Prod@2026!", "production_manager"),
            ("auditor", "audit@alakkad.media", "أ. نورة السالم (المراجع الداخلي)", "Audit@2026!", "auditor"),
        ]
        for uname, email, fname, pwd, rcode in demo_users:
            if not db.scalar(select(User).where(User.username == uname)):
                u = User(username=uname, email=email, full_name=fname, password_hash=hash_password(pwd), is_active=True)
                db.add(u)
                db.flush()
                db.add(UserRole(user_id=u.id, role_id=roles[rcode].id, program_id=None, assigned_by_id=admin.id))

        cats = {c.code: c for c in db.scalars(select(ExpenseCategory)).all()}
        job_roles = {jr.name_ar: jr for jr in db.scalars(select(JobRole)).all()}

        # Program 1: رحّالة – الموسم الثالث (SAR)
        p1 = Program(
            code="PRG-DEMO-01",
            name="برنامج رحّالة – الموسم الثالث",
            description="برنامج وثائقي ميداني يوثّق التراث والقصص الإنسانية في 15 حلقة.",
            channel="قناة العقاد الفضائية",
            episodes_count=15,
            start_date=date(2026, 9, 1),
            expected_end_date=date(2027, 1, 31),
            manager_name="أ. فهد العتيبي",
            status="in_progress",
            currency_code="SAR",
            notes="بيانات تجريبية للاختبار والعرض.",
            created_by_id=admin.id,
        )
        db.add(p1)
        db.flush()
        pb1 = ProgramBudget(program_id=p1.id, currency_code="SAR", status="approved", approved_by_id=admin.id, approved_at=utcnow())
        db.add(pb1)
        db.flush()

        p1_alloc = {
            "transport": Decimal("25000.00"),
            "catering": Decimal("18000.00"),
            "wages": Decimal("140000.00"),
            "petty_cash": Decimal("12000.00"),
            "contingency": Decimal("15000.00"),
            "coordination": Decimal("10000.00"),
            "prizes": Decimal("20000.00"),
        }
        p1_items: dict[str, BudgetItem] = {}
        for code, amt in p1_alloc.items():
            amt_b, rate, _ = convert_to_base(db, amt, "SAR")
            bi = BudgetItem(
                program_budget_id=pb1.id,
                program_id=p1.id,
                category_id=cats[code].id,
                approved_amount=amt,
                approved_amount_base=amt_b,
                exchange_rate_used=rate,
                sort_order=cats[code].sort_order,
            )
            db.add(bi)
            db.flush()
            p1_items[code] = bi

        # Program 2: وثائقي ذاكرة المكان (USD)
        p2 = Program(
            code="PRG-DEMO-02",
            name="وثائقي ذاكرة المكان",
            description="سلسلة وثائقية دولية من 8 حلقات بالدولار الأمريكي.",
            channel="منصة العقاد الرقمية",
            episodes_count=8,
            start_date=date(2026, 10, 15),
            expected_end_date=date(2027, 2, 28),
            manager_name="أ. فهد العتيبي",
            status="in_progress",
            currency_code="USD",
            created_by_id=admin.id,
        )
        db.add(p2)
        db.flush()
        pb2 = ProgramBudget(program_id=p2.id, currency_code="USD", status="approved", approved_by_id=admin.id, approved_at=utcnow())
        db.add(pb2)
        db.flush()
        p2_alloc = {
            "transport": Decimal("4000.00"),
            "catering": Decimal("3000.00"),
            "wages": Decimal("22000.00"),
            "petty_cash": Decimal("1500.00"),
            "contingency": Decimal("2500.00"),
            "coordination": Decimal("2000.00"),
            "prizes": Decimal("0.00"),
        }
        p2_items: dict[str, BudgetItem] = {}
        for code, amt in p2_alloc.items():
            amt_b, rate, _ = convert_to_base(db, amt, "USD")
            bi = BudgetItem(
                program_budget_id=pb2.id,
                program_id=p2.id,
                category_id=cats[code].id,
                approved_amount=amt,
                approved_amount_base=amt_b,
                exchange_rate_used=rate,
                sort_order=cats[code].sort_order,
            )
            db.add(bi)
            db.flush()
            p2_items[code] = bi

        # Unified Team Members (one participates in BOTH programs!)
        crew_specs = [
            ("م. عمر الشريف", "+966501112233", "المخرج"),
            ("أ. ليلى الدوسري", "+966504445566", "مدير التصوير"),
            ("أ. يوسف الغامدي", "+966507778899", "المونتير"),
            ("أ. عبدالله القحطاني", "+966509991122", "المذيع أو مقدم البرنامج"),
        ]
        members: list[TeamMember] = []
        for fname, phone, rname in crew_specs:
            ben = get_or_create_beneficiary(db, fname, beneficiary_type="team_member", phone=phone)
            m = TeamMember(
                internal_code=generate_team_member_code(db),
                full_name=fname,
                phone=phone,
                default_job_role_id=job_roles[rname].id,
                beneficiary_id=ben.id,
                created_by_id=admin.id,
            )
            db.add(m)
            db.flush()
            members.append(m)

        # Assign Director (Omar) to Program 1 (per_episode: 3000 x 15 = 45,000 SAR)
        ptm1 = ProgramTeamMember(program_id=p1.id, team_member_id=members[0].id, job_role_id=job_roles["المخرج"].id, start_date=date(2026, 9, 1), status="active", created_by_id=admin.id)
        db.add(ptm1)
        db.flush()
        _, ent1 = create_contract_and_entitlement(
            db,
            program_team_member=ptm1,
            contract_type="per_episode",
            currency_code="SAR",
            unit_rate=Decimal("3000.00"),
            quantity=Decimal("15"),
            agreed_total_override=None,
            manual_override_reason=None,
            start_date=date(2026, 9, 1),
            end_date=date(2027, 1, 31),
            due_date=date(2026, 12, 20),
            installments=[
                {"title": "الدفعة الأولى – التعاقد", "amount": Decimal("15000.00"), "due_date": date(2026, 10, 1)},
                {"title": "الدفعة الثانية – منتصف التصوير", "amount": Decimal("15000.00"), "due_date": date(2026, 11, 15)},
                {"title": "الدفعة الثالثة – التسليم النهائي", "amount": Decimal("15000.00"), "due_date": date(2026, 12, 25)},
            ],
            notes="عقد إخراج 15 حلقة",
            actor=admin,
            submit_for_approval=True,
        )
        approve_entitlement(db, ent1, admin)
        disburse_entitlement_payment(
            db,
            ent1,
            amount=Decimal("15000.00"),
            payment_date=date(2026, 10, 5),
            payment_method="bank_transfer",
            actor=admin,
            installment_id=ent1.installments[0].id,
            notes="صرف الدفعة الأولى للمخرج",
        )

        # Assign DOP (Layla) to Program 1 (daily: 1200 x 20 days = 24,000 SAR) - Approved & Overdue!
        ptm2 = ProgramTeamMember(program_id=p1.id, team_member_id=members[1].id, job_role_id=job_roles["مدير التصوير"].id, start_date=date(2026, 9, 10), status="active", created_by_id=admin.id)
        db.add(ptm2)
        db.flush()
        _, ent2 = create_contract_and_entitlement(
            db,
            program_team_member=ptm2,
            contract_type="daily",
            currency_code="SAR",
            unit_rate=Decimal("1200.00"),
            quantity=Decimal("20"),
            agreed_total_override=None,
            manual_override_reason=None,
            start_date=date(2026, 9, 10),
            end_date=date(2026, 11, 15),
            due_date=date.today() - timedelta(days=5),
            installments=None,
            notes="تصوير ميداني 20 يوم عمل",
            actor=admin,
            submit_for_approval=True,
        )
        approve_entitlement(db, ent2, admin)

        # Assign Director (Omar) ALSO to Program 2 (same person across 2 programs!)
        ptm3 = ProgramTeamMember(program_id=p2.id, team_member_id=members[0].id, job_role_id=job_roles["المخرج"].id, start_date=date(2026, 10, 15), status="active", created_by_id=admin.id)
        db.add(ptm3)
        db.flush()
        _, ent3 = create_contract_and_entitlement(
            db,
            program_team_member=ptm3,
            contract_type="fixed",
            currency_code="USD",
            unit_rate=Decimal("8000.00"),
            quantity=Decimal("1"),
            agreed_total_override=None,
            manual_override_reason=None,
            start_date=date(2026, 10, 15),
            end_date=date(2027, 2, 15),
            due_date=date(2026, 12, 30),
            installments=None,
            notes="إخراج السلسلة الوثائقية",
            actor=admin,
            submit_for_approval=True,
        )
        approve_entitlement(db, ent3, admin)
        disburse_entitlement_payment(
            db,
            ent3,
            amount=Decimal("3000.00"),
            payment_date=date(2026, 11, 1),
            payment_method="bank_transfer",
            actor=admin,
            notes="دفعة مقدمة",
        )

        # Direct Expenses on Program 1
        e1 = create_expense(
            db,
            program_id=p1.id,
            budget_item_id=p1_items["transport"].id,
            amount=Decimal("8500.00"),
            currency_code="SAR",
            expense_date=date(2026, 10, 12),
            receiver_name="شركة المسار لتأجير المركبات",
            payment_method="bank_transfer",
            description="تأجير حافلات ومعدات نقل طاقم التصوير للمنطقة الجنوبية",
            actor=admin,
        )
        approve_expense(db, e1, admin)
        disburse_expense(db, e1, admin)

        e2 = create_expense(
            db,
            program_id=p1.id,
            budget_item_id=p1_items["catering"].id,
            amount=Decimal("6400.00"),
            currency_code="SAR",
            expense_date=date(2026, 11, 3),
            receiver_name="مطاعم الضيافة العربية",
            payment_method="cash",
            description="إعاشة وتغذية فريق التصوير خلال 10 أيام ميدانية",
            actor=admin,
        )
        approve_expense(db, e2, admin)
        disburse_expense(db, e2, admin)

        # Pending expense awaiting approval
        create_expense(
            db,
            program_id=p1.id,
            budget_item_id=p1_items["coordination"].id,
            amount=Decimal("3200.00"),
            currency_code="SAR",
            expense_date=date(2026, 11, 25),
            receiver_name="مكتب التنسيق الميداني",
            payment_method="bank_transfer",
            description="تصاريح تصوير وتنسيق مواقع الحلقات 10 إلى 15",
            actor=admin,
        )

        # Advance on Program 1 (partially settled with expense + cash return -> ZERO double counting)
        adv = create_advance(
            db,
            program_id=p1.id,
            budget_item_id=p1_items["petty_cash"].id,
            beneficiary_name="أ. فهد العتيبي",
            amount=Decimal("5000.00"),
            currency_code="SAR",
            advance_date=date(2026, 11, 10),
            due_settlement_date=date(2026, 11, 30),
            purpose="عهدة نثريات تصوير ميداني للطاقم",
            actor=admin,
        )
        approve_advance(db, adv, admin)
        disburse_advance(db, adv, admin)
        settle_advance(
            db,
            adv,
            settlement_type="expense",
            amount=Decimal("2800.00"),
            settlement_date=date(2026, 11, 20),
            description="فواتير مستلزمات تصوير ومطبوعات ميدانية",
            actor=admin,
            budget_item_id=p1_items["petty_cash"].id,
            receipt_number="INV-8821",
        )
        settle_advance(
            db,
            adv,
            settlement_type="cash_return",
            amount=Decimal("700.00"),
            settlement_date=date(2026, 11, 22),
            description="إرجاع جزئي نقدي إلى الصندوق",
            actor=admin,
        )

        # Per-Program Production Managers (scoped strictly to their single program)
        from app.models.treasury import ProgramDebt
        pm_role = db.scalar(select(Role).where(Role.code == "program_production_manager"))
        if pm_role:
            for uname, email, fname, prog in [
                ("prod_rahala", "prod1@alakkad.media", "أ. طارق السالم (مدير إنتاج البرنامج 1)", p1),
                ("prod_podcast", "prod2@alakkad.media", "أ. ماجد الحربي (مدير إنتاج البرنامج 2)", p2),
            ]:
                if not db.scalar(select(User).where(User.username == uname)):
                    u = User(
                        username=uname,
                        email=email,
                        full_name=fname,
                        password_hash=hash_password("Prod@2026!"),
                        is_active=True,
                    )
                    db.add(u)
                    db.flush()
                    db.add(UserRole(user_id=u.id, role_id=pm_role.id, program_id=prog.id))

        # Sample Program Debts for each program
        if not db.scalar(select(ProgramDebt.id).limit(1)):
            db.add(
                ProgramDebt(
                    code="AKD-DBT-2026-0001",
                    program_id=p1.id,
                    budget_item_id=p1_items["transport"].id,
                    creditor_name="شركة أضواء الخليج لتأجير الإضاءة",
                    debt_type="equipment",
                    amount=Decimal("6500.00"),
                    currency_code="SAR",
                    exchange_rate_used=Decimal("1.000000"),
                    rate_date=date(2026, 11, 18),
                    amount_base=Decimal("6500.00"),
                    paid_amount=Decimal("2000.00"),
                    remaining_amount=Decimal("4500.00"),
                    debt_date=date(2026, 11, 18),
                    due_date=date(2026, 12, 25),
                    status="partial",
                    description="إيجار معدات إضاءة خارجية بالأجل لتصوير الحلقات 1-5",
                    created_by_id=admin.id,
                )
            )
            db.add(
                ProgramDebt(
                    code="AKD-DBT-2026-0002",
                    program_id=p2.id,
                    budget_item_id=p2_items["locations"].id,
                    creditor_name="استوديو الصوت الذهبي",
                    debt_type="location",
                    amount=Decimal("1200.00"),
                    currency_code="USD",
                    exchange_rate_used=Decimal("3.750000"),
                    rate_date=date(2026, 11, 24),
                    amount_base=Decimal("4500.00"),
                    paid_amount=Decimal("0.00"),
                    remaining_amount=Decimal("1200.00"),
                    debt_date=date(2026, 11, 24),
                    due_date=date(2026, 12, 20),
                    status="open",
                    description="حجز استوديو تسجيل صوتي آجل للسلسلة الوثائقية",
                    created_by_id=admin.id,
                )
            )

        db.commit()
        print("Demo dataset seeded successfully (2 programs, 4 team members, entitlements, payments, expenses, advance, program production managers & debts).")
    finally:
        db.close()


if __name__ == "__main__":
    seed_demo()
