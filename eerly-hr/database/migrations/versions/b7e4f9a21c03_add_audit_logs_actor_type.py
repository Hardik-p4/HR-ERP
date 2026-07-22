"""Add actor_type to audit_logs for system vs user attribution

Revision ID: b7e4f9a21c03
Revises: 060b92436493
Create Date: 2026-07-16 09:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "b7e4f9a21c03"
down_revision: Union[str, Sequence[str], None] = "060b92436493"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ZERO_ACTOR_ID = "00000000-0000-0000-0000-000000000000"


def upgrade() -> None:
    # actor_id is already nullable; re-assert so the intent is explicit in migrations.
    op.alter_column(
        "audit_logs",
        "actor_id",
        existing_type=sa.Uuid(),
        nullable=True,
    )

    op.add_column(
        "audit_logs",
        sa.Column(
            "actor_type",
            sa.String(length=20),
            nullable=False,
            server_default="user",
        ),
    )

    # Normalize any sentinel zero-UUID rows to NULL + system attribution.
    op.execute(
        f"""
        UPDATE audit_logs
        SET actor_id = NULL, actor_type = 'system'
        WHERE actor_id = '{ZERO_ACTOR_ID}'::uuid
        """
    )
    op.execute(
        """
        UPDATE audit_logs
        SET actor_type = 'system'
        WHERE actor_id IS NULL
        """
    )

    op.alter_column("audit_logs", "actor_type", server_default=None)


def downgrade() -> None:
    op.drop_column("audit_logs", "actor_type")
