"""photos for bike models

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-26
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("bike_models", sa.Column("image_mime", sa.String(50)))
    op.add_column("bike_models", sa.Column("image_data", sa.LargeBinary))
    op.add_column("bike_models", sa.Column("image_version", sa.Integer, nullable=False, server_default="0"))


def downgrade() -> None:
    op.drop_column("bike_models", "image_version")
    op.drop_column("bike_models", "image_data")
    op.drop_column("bike_models", "image_mime")
