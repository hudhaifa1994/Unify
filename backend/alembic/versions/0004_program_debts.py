"""Phase 4: Per-Program Debts table for Program Production Manager workflow.

Revision ID: 0004_program_debts
Revises: 0003_phase3_episodes_and_2fa
Create Date: 2026-12-03
"""
from alembic import op
import sqlalchemy as sa


revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "program_debts",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("code", sa.String(length=48), nullable=False),
        sa.Column("program_id", sa.Integer(), nullable=False),
        sa.Column("budget_item_id", sa.Integer(), nullable=True),
        sa.Column("vendor_id", sa.Integer(), nullable=True),
        sa.Column("creditor_name", sa.String(length=200), nullable=False),
        sa.Column("debt_type", sa.String(length=32), nullable=False, server_default="supplier"),
        sa.Column("amount", sa.Numeric(precision=18, scale=2), nullable=False),
        sa.Column("currency_code", sa.String(length=10), nullable=False, server_default="SAR"),
        sa.Column("exchange_rate_used", sa.Numeric(precision=18, scale=6), nullable=False, server_default="1.000000"),
        sa.Column("rate_date", sa.Date(), nullable=False),
        sa.Column("amount_base", sa.Numeric(precision=18, scale=2), nullable=False),
        sa.Column("paid_amount", sa.Numeric(precision=18, scale=2), nullable=False, server_default="0.00"),
        sa.Column("remaining_amount", sa.Numeric(precision=18, scale=2), nullable=False),
        sa.Column("debt_date", sa.Date(), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="open"),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["budget_item_id"], ["budget_items.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["currency_code"], ["currencies.code"]),
        sa.ForeignKeyConstraint(["program_id"], ["programs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["vendor_id"], ["vendors.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_index("ix_program_debts_code", "program_debts", ["code"])
    op.create_index("ix_program_debts_program_id", "program_debts", ["program_id"])
    op.create_index("ix_program_debts_budget_item_id", "program_debts", ["budget_item_id"])
    op.create_index("ix_program_debts_vendor_id", "program_debts", ["vendor_id"])
    op.create_index("ix_program_debts_debt_date", "program_debts", ["debt_date"])
    op.create_index("ix_program_debts_due_date", "program_debts", ["due_date"])
    op.create_index("ix_program_debts_status", "program_debts", ["status"])


def downgrade() -> None:
    op.drop_table("program_debts")
