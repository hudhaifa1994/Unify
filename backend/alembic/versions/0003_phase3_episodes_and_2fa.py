"""phase3_episodes_and_2fa

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-03 03:15:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(sa.Column("totp_secret", sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column("totp_enabled", sa.Boolean(), nullable=False, server_default=sa.false()))

    with op.batch_alter_table("expenses") as batch_op:
        batch_op.add_column(sa.Column("episode_number", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("shooting_day", sa.Integer(), nullable=True))
        batch_op.create_index("ix_expenses_episode_number", ["episode_number"])
        batch_op.create_index("ix_expenses_shooting_day", ["shooting_day"])


def downgrade() -> None:
    with op.batch_alter_table("expenses") as batch_op:
        batch_op.drop_index("ix_expenses_shooting_day")
        batch_op.drop_index("ix_expenses_episode_number")
        batch_op.drop_column("shooting_day")
        batch_op.drop_column("episode_number")

    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_column("totp_enabled")
        batch_op.drop_column("totp_secret")
