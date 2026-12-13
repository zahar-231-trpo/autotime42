"""add user avatar filename

Revision ID: a6b0f24c1d93
Revises: 1197fc539265
Create Date: 2026-12-13
"""

from alembic import op
import sqlalchemy as sa


revision = "a6b0f24c1d93"
down_revision = "1197fc539265"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("users", sa.Column("avatar_filename", sa.String(length=255), nullable=True))


def downgrade():
    op.drop_column("users", "avatar_filename")
