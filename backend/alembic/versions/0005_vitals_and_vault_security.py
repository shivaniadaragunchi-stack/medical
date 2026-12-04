"""Extend vital_signs and diagnostic_documents for standalone vitals and security metadata

Revision ID: 0005_vitals_and_vault_security
Revises: 0004_patient_profile_fields
Create Date: 2026-12-04 04:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0005_vitals_and_vault_security"
down_revision: Union[str, None] = "0004_patient_profile_fields"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("vital_signs") as batch_op:
        batch_op.alter_column(
            "patient_case_id", existing_type=sa.Integer(), nullable=True
        )
        batch_op.add_column(
            sa.Column(
                "source",
                sa.String(length=32),
                server_default="clinician_measured",
                nullable=False,
            )
        )
        batch_op.add_column(
            sa.Column("blood_glucose_mg_dl", sa.Float(), nullable=True)
        )
        batch_op.add_column(sa.Column("height_cm", sa.Float(), nullable=True))
        batch_op.add_column(sa.Column("weight_kg", sa.Float(), nullable=True))
        batch_op.add_column(sa.Column("bmi", sa.Float(), nullable=True))
        batch_op.add_column(
            sa.Column(
                "abnormal_flags",
                sa.JSON(),
                server_default=sa.text("'[]'"),
                nullable=False,
            )
        )
        batch_op.add_column(
            sa.Column("warning_disclaimer", sa.Text(), nullable=True)
        )
        batch_op.add_column(sa.Column("notes", sa.Text(), nullable=True))
        batch_op.add_column(
            sa.Column(
                "measured_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("CURRENT_TIMESTAMP"),
                nullable=False,
            )
        )
        batch_op.create_index(
            "ix_vital_signs_clinic_patient_measured",
            ["clinic_id", "patient_id", "measured_at"],
            unique=False,
        )

    with op.batch_alter_table("diagnostic_documents") as batch_op:
        batch_op.add_column(
            sa.Column(
                "scan_status",
                sa.String(length=32),
                server_default="clean",
                nullable=False,
            )
        )
        batch_op.add_column(
            sa.Column(
                "scanner_name",
                sa.String(length=64),
                server_default="local_signature_scanner",
                nullable=False,
            )
        )


def downgrade() -> None:
    with op.batch_alter_table("diagnostic_documents") as batch_op:
        batch_op.drop_column("scanner_name")
        batch_op.drop_column("scan_status")

    with op.batch_alter_table("vital_signs") as batch_op:
        batch_op.drop_index("ix_vital_signs_clinic_patient_measured")
        batch_op.drop_column("measured_at")
        batch_op.drop_column("notes")
        batch_op.drop_column("warning_disclaimer")
        batch_op.drop_column("abnormal_flags")
        batch_op.drop_column("bmi")
        batch_op.drop_column("weight_kg")
        batch_op.drop_column("height_cm")
        batch_op.drop_column("blood_glucose_mg_dl")
        batch_op.drop_column("source")
        batch_op.alter_column(
            "patient_case_id", existing_type=sa.Integer(), nullable=False
        )
