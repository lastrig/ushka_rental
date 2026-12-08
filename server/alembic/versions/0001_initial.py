"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-11-26
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TS = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(255), nullable=False),
        sa.Column("phone", sa.String(32)),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("is_active", sa.Boolean, nullable=False),
        sa.Column("created_at", TS, server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "passports",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("passport_number_enc", sa.Text, nullable=False),
        sa.Column("issued_by_enc", sa.Text, nullable=False),
        sa.Column("department_code_enc", sa.Text),
        sa.Column("issue_date", sa.Date, nullable=False),
        sa.Column("birth_date", sa.Date, nullable=False),
        sa.Column("address_enc", sa.Text, nullable=False),
        sa.Column("updated_at", TS, server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("user_id"),
    )

    op.create_table(
        "bike_models",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("description", sa.Text, nullable=False),
        sa.Column("base_price_per_day", sa.Integer, nullable=False),
        sa.Column("is_active", sa.Boolean, nullable=False),
        sa.UniqueConstraint("name"),
    )

    op.create_table(
        "battery_options",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("model_id", sa.Integer, sa.ForeignKey("bike_models.id", ondelete="CASCADE"), nullable=False),
        sa.Column("voltage", sa.Integer, nullable=False),
        sa.Column("capacity_ah", sa.Integer, nullable=False),
        sa.Column("extra_price_per_day", sa.Integer, nullable=False),
        sa.UniqueConstraint("model_id", "voltage", "capacity_ah"),
    )

    op.create_table(
        "bikes",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("serial_number", sa.String(64), nullable=False),
        sa.Column("model_id", sa.Integer, sa.ForeignKey("bike_models.id"), nullable=False),
        sa.Column("battery_option_id", sa.Integer, sa.ForeignKey("battery_options.id"), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("notes", sa.Text),
        sa.UniqueConstraint("serial_number"),
    )
    op.create_index("ix_bikes_status", "bikes", ["status"])

    op.create_table(
        "rental_requests",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("model_id", sa.Integer, sa.ForeignKey("bike_models.id"), nullable=False),
        sa.Column("battery_option_id", sa.Integer, sa.ForeignKey("battery_options.id"), nullable=False),
        sa.Column("start_date", sa.Date, nullable=False),
        sa.Column("days", sa.Integer, nullable=False),
        sa.Column("price_per_day", sa.Integer, nullable=False),
        sa.Column("price_total", sa.Integer, nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("customer_comment", sa.Text),
        sa.Column("manager_comment", sa.Text),
        sa.Column("processed_by_id", sa.Integer, sa.ForeignKey("users.id")),
        sa.Column("created_at", TS, server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_rental_requests_status", "rental_requests", ["status"])

    op.create_table(
        "rentals",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("request_id", sa.Integer, sa.ForeignKey("rental_requests.id"), nullable=False),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("bike_id", sa.Integer, sa.ForeignKey("bikes.id"), nullable=False),
        sa.Column("issued_by_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("start_at", TS, nullable=False),
        sa.Column("end_at", TS, nullable=False),
        sa.Column("returned_at", TS),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("price_total", sa.Integer, nullable=False),
        sa.Column("notes", sa.Text),
        sa.UniqueConstraint("request_id"),
    )
    op.create_index("ix_rentals_end_at", "rentals", ["end_at"])
    op.create_index("ix_rentals_status", "rentals", ["status"])

    op.create_table(
        "audit_log",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("actor_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("action", sa.String(50), nullable=False),
        sa.Column("target_user_id", sa.Integer, sa.ForeignKey("users.id")),
        sa.Column("created_at", TS, server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    for t in ("audit_log", "rentals", "rental_requests", "bikes", "battery_options", "bike_models", "passports", "users"):
        op.drop_table(t)
