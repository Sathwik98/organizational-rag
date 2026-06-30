"""Create jobs table — MySQL compatible.

Revision ID: 001
Revises:
Create Date: 2025-06-21
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create table first WITHOUT the generated column
    op.create_table(
        "jobs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("document_id", sa.String(255), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="queued"),
        sa.Column("stage", sa.String(30), nullable=True),
        sa.Column("force_reindex", sa.Boolean(), server_default=sa.text("0")),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("retry_count", sa.Integer(), server_default=sa.text("0")),
        sa.Column("created_at", sa.TIMESTAMP(), server_default=sa.func.now()),
        sa.Column("started_at", sa.TIMESTAMP(), nullable=True),
        sa.Column("finished_at", sa.TIMESTAMP(), nullable=True),
        sa.Column("active_document_id", sa.String(255), nullable=True),
    )
    op.create_index("ix_jobs_document_id", "jobs", ["document_id"])

    # Add generated column via raw SQL — MySQL requires it in CREATE, not ALTER.
    # Drop and recreate with the generated column added.
    op.execute("DROP TABLE jobs")
    op.execute("""
        CREATE TABLE jobs (
            id VARCHAR(36) PRIMARY KEY,
            document_id VARCHAR(255) NOT NULL,
            status VARCHAR(20) NOT NULL DEFAULT 'queued',
            stage VARCHAR(30) NULL,
            force_reindex BOOLEAN DEFAULT 0,
            error_message TEXT NULL,
            retry_count INT DEFAULT 0,
            active_document_id VARCHAR(255) GENERATED ALWAYS AS (
                CASE WHEN status IN ('queued', 'processing') THEN document_id END
            ) VIRTUAL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            started_at TIMESTAMP NULL,
            finished_at TIMESTAMP NULL,
            INDEX ix_jobs_document_id (document_id),
            UNIQUE INDEX ix_jobs_active_document_id (active_document_id)
        )
    """)


def downgrade() -> None:
    op.drop_table("jobs")
