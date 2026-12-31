"""record why reading failed"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "11040b4653ef"
down_revision = "b6ffdffc2a80"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("documents", sa.Column("error", sa.Text(), nullable=True))
    op.add_column(
        "documents",
        sa.Column(
            "picture_pages", postgresql.ARRAY(sa.Integer()), server_default="{}", nullable=False
        ),
    )
    # Alembic does not notice a new check constraint, so this part is written by hand.
    op.create_check_constraint(
        op.f("ck_documents_failed_has_error"),
        "documents",
        "(status = 'failed') = (error IS NOT NULL)",
    )


def downgrade() -> None:
    op.drop_constraint(op.f("ck_documents_failed_has_error"), "documents", type_="check")
    op.drop_column("documents", "picture_pages")
    op.drop_column("documents", "error")
