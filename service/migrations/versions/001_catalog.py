"""Каталог, авторы и значения метрик."""

import sqlalchemy as sa
from alembic import op

revision = "001"
down_revision = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("username", sa.String(64), nullable=False, unique=True),
        sa.Column("password_hash", sa.String, nullable=False),
    )
    op.create_table(
        "methods",
        sa.Column("code", sa.String, primary_key=True),
        sa.Column("name", sa.String, nullable=False),
        sa.Column("description", sa.String, nullable=False),
        sa.Column("computable", sa.Boolean, nullable=False),
    )
    op.create_table(
        "experiments",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String, nullable=False),
        sa.Column("hypothesis", sa.String, nullable=False),
        sa.Column("model", sa.String, sa.ForeignKey("methods.code"), nullable=False, index=True),
        sa.Column("config", sa.JSON, nullable=False),
        sa.Column("dataset", sa.String, nullable=False),
        sa.Column("protocol", sa.String, nullable=False),
        sa.Column("horizon", sa.Integer, nullable=False),
        sa.Column("status", sa.String, nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("source", sa.String, nullable=False),
        sa.Column("builtin", sa.Boolean, nullable=False),
        sa.Column("owner_id", sa.Integer, sa.ForeignKey("users.id"), index=True),
        sa.Column("seed_key", sa.String, unique=True),
        sa.CheckConstraint("horizon BETWEEN 1 AND 500"),
        sa.CheckConstraint("hypothesis IN ('H1','H2')"),
        sa.CheckConstraint("status='completed'"),
        sa.CheckConstraint(
            "(builtin AND owner_id IS NULL AND seed_key IS NOT NULL) OR (NOT builtin AND owner_id IS NOT NULL AND seed_key IS NULL)"
        ),
    )
    op.create_index(
        "ix_comparison", "experiments", ["hypothesis", "protocol", "horizon", "dataset"]
    )
    op.create_table(
        "metrics",
        sa.Column(
            "experiment_id",
            sa.Integer,
            sa.ForeignKey("experiments.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("name", sa.String, primary_key=True),
        sa.Column("value", sa.Float),
    )


def downgrade() -> None:
    for name in ("metrics", "experiments", "methods", "users"):
        op.drop_table(name)
