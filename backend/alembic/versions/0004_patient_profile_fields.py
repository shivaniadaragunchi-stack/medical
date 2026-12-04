"""Add detailed patient profile, emergency contact, and clinical summary columns

Revision ID: 0004_patient_profile_fields
Revises: 0003_auth_tokens
Create Date: 2026-12-04 03:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0004_patient_profile_fields"
down_revision: Union[str, None] = "0003_auth_tokens"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("patients") as batch_op:
        batch_op.add_column(sa.Column("address", sa.String(length=300), nullable=True))
        batch_op.add_column(
            sa.Column("emergency_contact_name", sa.String(length=160), nullable=True)
        )
        batch_op.add_column(
            sa.Column("emergency_contact_phone", sa.String(length=40), nullable=True)
        )
        batch_op.add_column(
            sa.Column("emergency_contact_relation", sa.String(length=64), nullable=True)
        )
        batch_op.add_column(
            sa.Column("blood_group", sa.String(length=12), nullable=True)
        )
        batch_op.add_column(
            sa.Column(
                "allergies",
                sa.JSON(),
                server_default=sa.text("'[]'"),
                nullable=False,
            )
        )
        batch_op.add_column(
            sa.Column(
                "existing_conditions",
                sa.JSON(),
                server_default=sa.text("'[]'"),
                nullable=False,
            )
        )
        batch_op.add_column(
            sa.Column(
                "current_medications",
                sa.JSON(),
                server_default=sa.text("'[]'"),
                nullable=False,
            )
        )
        batch_op.create_index(
            "ix_patients_clinic_full_name",
            ["clinic_id", "full_name"],
            unique=False,
        )


def downgrade() -> None:
    with op.batch_alter_table("patients") as batch_op:
        batch_op.drop_index("ix_patients_clinic_full_name")
        batch_op.drop_column("current_medications")
        batch_op.drop_column("existing_conditions")
        batch_op.drop_column("allergies")
        batch_op.drop_column("blood_group")
        batch_op.drop_column("emergency_contact_relation")
        batch_op.drop_column("emergency_contact_phone")
        batch_op.drop_column("emergency_contact_name")
        batch_op.drop_column("address")
