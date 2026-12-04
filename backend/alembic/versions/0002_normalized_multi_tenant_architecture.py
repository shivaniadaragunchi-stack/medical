"""Add normalized multi-tenant RBAC, clinical, specialist, and governance tables

Revision ID: 0002_normalized_multi_tenant
Revises: 0001_initial_telemed
Create Date: 2026-12-04 01:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_normalized_multi_tenant"
down_revision: Union[str, None] = "0001_initial_telemed"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Permissions catalog & clinic-scoped RBAC roles
    op.create_table(
        "permissions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("code", sa.String(length=80), nullable=False),
        sa.Column("resource", sa.String(length=48), nullable=False),
        sa.Column("action", sa.String(length=32), nullable=False),
        sa.Column("description", sa.String(length=240), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_permissions")),
        sa.UniqueConstraint("code", name=op.f("uq_permissions_code")),
        sa.UniqueConstraint(
            "resource", "action", name="uq_permissions_resource_action"
        ),
    )
    op.create_index(op.f("ix_permissions_code"), "permissions", ["code"], unique=True)

    op.create_table(
        "roles",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("clinic_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=48), nullable=False),
        sa.Column("description", sa.String(length=240), nullable=True),
        sa.Column(
            "is_system",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_roles_clinic_id_clinics"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_roles")),
        sa.UniqueConstraint("clinic_id", "name", name="uq_roles_clinic_name"),
    )
    op.create_index(op.f("ix_roles_clinic_id"), "roles", ["clinic_id"], unique=False)
    op.create_index("ix_roles_clinic_name", "roles", ["clinic_id", "name"], unique=False)

    op.create_table(
        "role_permissions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("clinic_id", sa.Integer(), nullable=False),
        sa.Column("role_id", sa.Integer(), nullable=False),
        sa.Column("permission_id", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_role_permissions_clinic_id_clinics"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["permission_id"],
            ["permissions.id"],
            name=op.f("fk_role_permissions_permission_id_permissions"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["role_id"],
            ["roles.id"],
            name=op.f("fk_role_permissions_role_id_roles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_role_permissions")),
        sa.UniqueConstraint(
            "role_id", "permission_id", name="uq_role_permissions_role_perm"
        ),
    )
    op.create_index(
        op.f("ix_role_permissions_clinic_id"),
        "role_permissions",
        ["clinic_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_role_permissions_permission_id"),
        "role_permissions",
        ["permission_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_role_permissions_role_id"),
        "role_permissions",
        ["role_id"],
        unique=False,
    )

    # 2. Enhance clinics, users, patients
    with op.batch_alter_table("clinics") as batch_op:
        batch_op.add_column(
            sa.Column(
                "timezone",
                sa.String(length=64),
                server_default="UTC",
                nullable=False,
            )
        )
        batch_op.add_column(
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("CURRENT_TIMESTAMP"),
                nullable=False,
            )
        )

    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(sa.Column("role_id", sa.Integer(), nullable=True))
        batch_op.add_column(
            sa.Column(
                "token_version",
                sa.Integer(),
                server_default="1",
                nullable=False,
            )
        )
        batch_op.create_foreign_key(
            op.f("fk_users_role_id_roles"),
            "roles",
            ["role_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_index(op.f("ix_users_role_id"), ["role_id"], unique=False)
        batch_op.create_index("ix_users_clinic_role", ["clinic_id", "role"], unique=False)

    with op.batch_alter_table("patients") as batch_op:
        batch_op.create_index(
            "ix_patients_clinic_portal_user",
            ["clinic_id", "portal_user_id"],
            unique=False,
        )

    # 3. Patient consents & medical histories
    op.create_table(
        "patient_consents",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("clinic_id", sa.Integer(), nullable=False),
        sa.Column("patient_id", sa.Integer(), nullable=False),
        sa.Column("consent_type", sa.String(length=48), nullable=False),
        sa.Column(
            "granted",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column("granted_to_clinic_id", sa.Integer(), nullable=True),
        sa.Column(
            "scope",
            sa.String(length=64),
            server_default="clinic_care",
            nullable=False,
        ),
        sa.Column("recorded_by_id", sa.Integer(), nullable=True),
        sa.Column(
            "granted_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_patient_consents_clinic_id_clinics"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["granted_to_clinic_id"],
            ["clinics.id"],
            name=op.f("fk_patient_consents_granted_to_clinic_id_clinics"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["patients.id"],
            name=op.f("fk_patient_consents_patient_id_patients"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["recorded_by_id"],
            ["users.id"],
            name=op.f("fk_patient_consents_recorded_by_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_patient_consents")),
    )
    op.create_index(
        op.f("ix_patient_consents_clinic_id"),
        "patient_consents",
        ["clinic_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_patient_consents_patient_id"),
        "patient_consents",
        ["patient_id"],
        unique=False,
    )
    op.create_index(
        "ix_patient_consents_clinic_patient_type",
        "patient_consents",
        ["clinic_id", "patient_id", "consent_type"],
        unique=False,
    )

    op.create_table(
        "patient_medical_histories",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("clinic_id", sa.Integer(), nullable=False),
        sa.Column("patient_id", sa.Integer(), nullable=False),
        sa.Column("recorded_by_id", sa.Integer(), nullable=True),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("summary", sa.String(length=200), nullable=False),
        sa.Column("details", sa.Text(), nullable=True),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "recorded_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_patient_medical_histories_clinic_id_clinics"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["patients.id"],
            name=op.f("fk_patient_medical_histories_patient_id_patients"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["recorded_by_id"],
            ["users.id"],
            name=op.f("fk_patient_medical_histories_recorded_by_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_patient_medical_histories")),
    )
    op.create_index(
        "ix_patient_med_histories_clinic_patient",
        "patient_medical_histories",
        ["clinic_id", "patient_id"],
        unique=False,
    )

    # 4. Medical specialties, specialists & availability
    op.create_table(
        "medical_specialties",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("clinic_id", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(length=48), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("description", sa.String(length=240), nullable=True),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_medical_specialties_clinic_id_clinics"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_medical_specialties")),
        sa.UniqueConstraint(
            "clinic_id", "code", name="uq_medical_specialties_clinic_code"
        ),
        sa.UniqueConstraint(
            "clinic_id", "name", name="uq_medical_specialties_clinic_name"
        ),
    )
    op.create_index(
        op.f("ix_medical_specialties_clinic_id"),
        "medical_specialties",
        ["clinic_id"],
        unique=False,
    )

    op.create_table(
        "specialists",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("clinic_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("specialty_id", sa.Integer(), nullable=False),
        sa.Column("license_number", sa.String(length=64), nullable=True),
        sa.Column(
            "max_daily_cases",
            sa.Integer(),
            server_default="20",
            nullable=False,
        ),
        sa.Column(
            "is_accepting_cases",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_specialists_clinic_id_clinics"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["specialty_id"],
            ["medical_specialties.id"],
            name=op.f("fk_specialists_specialty_id_medical_specialties"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_specialists_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_specialists")),
        sa.UniqueConstraint(
            "clinic_id", "user_id", name="uq_specialists_clinic_user"
        ),
    )
    op.create_index(
        "ix_specialists_clinic_specialty",
        "specialists",
        ["clinic_id", "specialty_id"],
        unique=False,
    )

    op.create_table(
        "specialist_availability",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("clinic_id", sa.Integer(), nullable=False),
        sa.Column("specialist_id", sa.Integer(), nullable=False),
        sa.Column("day_of_week", sa.Integer(), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.Column(
            "timezone",
            sa.String(length=64),
            server_default="UTC",
            nullable=False,
        ),
        sa.Column(
            "is_available",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "day_of_week >= 0 AND day_of_week <= 6",
            name="ck_specialist_availability_dow",
        ),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_specialist_availability_clinic_id_clinics"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["specialist_id"],
            ["specialists.id"],
            name=op.f("fk_specialist_availability_specialist_id_specialists"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_specialist_availability")),
    )
    op.create_index(
        "ix_specialist_availability_clinic_spec",
        "specialist_availability",
        ["clinic_id", "specialist_id"],
        unique=False,
    )

    # 5. Patient cases, vital signs, triage rules, triage assessments, assignments, clinical notes
    op.create_table(
        "patient_cases",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("clinic_id", sa.Integer(), nullable=False),
        sa.Column("patient_id", sa.Integer(), nullable=False),
        sa.Column("triage_case_id", sa.Integer(), nullable=True),
        sa.Column("created_by_id", sa.Integer(), nullable=True),
        sa.Column("case_number", sa.String(length=64), nullable=False),
        sa.Column("chief_complaint", sa.String(length=240), nullable=False),
        sa.Column("symptoms", sa.JSON(), nullable=False),
        sa.Column("pain_score", sa.Integer(), nullable=False),
        sa.Column("duration_hours", sa.Integer(), nullable=False),
        sa.Column(
            "status",
            sa.String(length=32),
            server_default="open",
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "pain_score >= 0 AND pain_score <= 10", name="ck_patient_cases_pain"
        ),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_patient_cases_clinic_id_clinics"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_id"],
            ["users.id"],
            name=op.f("fk_patient_cases_created_by_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["patients.id"],
            name=op.f("fk_patient_cases_patient_id_patients"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["triage_case_id"],
            ["triage_cases.id"],
            name=op.f("fk_patient_cases_triage_case_id_triage_cases"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_patient_cases")),
        sa.UniqueConstraint(
            "clinic_id", "case_number", name="uq_patient_cases_clinic_num"
        ),
        sa.UniqueConstraint("triage_case_id", name=op.f("uq_patient_cases_triage_case_id")),
    )
    op.create_index(
        "ix_patient_cases_clinic_status",
        "patient_cases",
        ["clinic_id", "status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_patient_cases_case_number"),
        "patient_cases",
        ["case_number"],
        unique=False,
    )

    op.create_table(
        "vital_signs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("clinic_id", sa.Integer(), nullable=False),
        sa.Column("patient_id", sa.Integer(), nullable=False),
        sa.Column("patient_case_id", sa.Integer(), nullable=False),
        sa.Column("recorded_by_id", sa.Integer(), nullable=True),
        sa.Column("heart_rate", sa.Integer(), nullable=True),
        sa.Column("bp_systolic", sa.Integer(), nullable=True),
        sa.Column("bp_diastolic", sa.Integer(), nullable=True),
        sa.Column("temperature_c", sa.Float(), nullable=True),
        sa.Column("spo2", sa.Integer(), nullable=True),
        sa.Column("respiratory_rate", sa.Integer(), nullable=True),
        sa.Column(
            "recorded_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_vital_signs_clinic_id_clinics"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["patient_case_id"],
            ["patient_cases.id"],
            name=op.f("fk_vital_signs_patient_case_id_patient_cases"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["patients.id"],
            name=op.f("fk_vital_signs_patient_id_patients"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["recorded_by_id"],
            ["users.id"],
            name=op.f("fk_vital_signs_recorded_by_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_vital_signs")),
    )
    op.create_index(
        "ix_vital_signs_clinic_case",
        "vital_signs",
        ["clinic_id", "patient_case_id"],
        unique=False,
    )

    op.create_table(
        "triage_rules",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("clinic_id", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("condition_json", sa.JSON(), nullable=False),
        sa.Column("priority_delta", sa.Integer(), nullable=False),
        sa.Column("target_acuity", sa.String(length=32), nullable=False),
        sa.Column("recommended_specialty", sa.String(length=80), nullable=False),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_triage_rules_clinic_id_clinics"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_triage_rules")),
        sa.UniqueConstraint(
            "clinic_id", "code", name="uq_triage_rules_clinic_code"
        ),
    )

    op.create_table(
        "triage_assessments",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("clinic_id", sa.Integer(), nullable=False),
        sa.Column("patient_id", sa.Integer(), nullable=False),
        sa.Column("patient_case_id", sa.Integer(), nullable=False),
        sa.Column("assessed_by_id", sa.Integer(), nullable=True),
        sa.Column("matched_rule_ids", sa.JSON(), nullable=False),
        sa.Column("acuity_level", sa.String(length=32), nullable=False),
        sa.Column("priority_score", sa.Integer(), nullable=False),
        sa.Column("recommended_specialty", sa.String(length=80), nullable=False),
        sa.Column("red_flags", sa.JSON(), nullable=False),
        sa.Column("routing_rationale", sa.Text(), nullable=False),
        sa.Column("decision_support_disclaimer", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "priority_score >= 0 AND priority_score <= 100",
            name="ck_triage_assessments_score",
        ),
        sa.ForeignKeyConstraint(
            ["assessed_by_id"],
            ["users.id"],
            name=op.f("fk_triage_assessments_assessed_by_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_triage_assessments_clinic_id_clinics"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["patient_case_id"],
            ["patient_cases.id"],
            name=op.f("fk_triage_assessments_patient_case_id_patient_cases"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["patients.id"],
            name=op.f("fk_triage_assessments_patient_id_patients"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_triage_assessments")),
    )
    op.create_index(
        "ix_triage_assessments_clinic_acuity",
        "triage_assessments",
        ["clinic_id", "acuity_level", "priority_score"],
        unique=False,
    )

    op.create_table(
        "case_assignments",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("clinic_id", sa.Integer(), nullable=False),
        sa.Column("patient_case_id", sa.Integer(), nullable=False),
        sa.Column("specialist_id", sa.Integer(), nullable=False),
        sa.Column("assigned_by_id", sa.Integer(), nullable=True),
        sa.Column(
            "status",
            sa.String(length=32),
            server_default="assigned",
            nullable=False,
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "assigned_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["assigned_by_id"],
            ["users.id"],
            name=op.f("fk_case_assignments_assigned_by_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_case_assignments_clinic_id_clinics"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["patient_case_id"],
            ["patient_cases.id"],
            name=op.f("fk_case_assignments_patient_case_id_patient_cases"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["specialist_id"],
            ["specialists.id"],
            name=op.f("fk_case_assignments_specialist_id_specialists"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_case_assignments")),
    )
    op.create_index(
        "ix_case_assignments_clinic_spec",
        "case_assignments",
        ["clinic_id", "specialist_id"],
        unique=False,
    )

    op.create_table(
        "clinical_notes",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("clinic_id", sa.Integer(), nullable=False),
        sa.Column("patient_id", sa.Integer(), nullable=False),
        sa.Column("patient_case_id", sa.Integer(), nullable=False),
        sa.Column("author_id", sa.Integer(), nullable=True),
        sa.Column(
            "note_type",
            sa.String(length=32),
            server_default="triage_intake",
            nullable=False,
        ),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column(
            "is_internal",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["author_id"],
            ["users.id"],
            name=op.f("fk_clinical_notes_author_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_clinical_notes_clinic_id_clinics"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["patient_case_id"],
            ["patient_cases.id"],
            name=op.f("fk_clinical_notes_patient_case_id_patient_cases"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["patients.id"],
            name=op.f("fk_clinical_notes_patient_id_patients"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_clinical_notes")),
    )
    op.create_index(
        "ix_clinical_notes_clinic_case",
        "clinical_notes",
        ["clinic_id", "patient_case_id"],
        unique=False,
    )

    # 6. Link diagnostic_documents and consultations to patient_cases
    with op.batch_alter_table("diagnostic_documents") as batch_op:
        batch_op.add_column(sa.Column("patient_case_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            op.f("fk_diagnostic_documents_patient_case_id_patient_cases"),
            "patient_cases",
            ["patient_case_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_index(
            op.f("ix_diagnostic_documents_patient_case_id"),
            ["patient_case_id"],
            unique=False,
        )

    with op.batch_alter_table("consultations") as batch_op:
        batch_op.add_column(sa.Column("patient_case_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            op.f("fk_consultations_patient_case_id_patient_cases"),
            "patient_cases",
            ["patient_case_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_index(
            op.f("ix_consultations_patient_case_id"),
            ["patient_case_id"],
            unique=False,
        )

    # 7. Notifications, audit_logs, and cross_clinic_shares
    op.create_table(
        "notifications",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("clinic_id", sa.Integer(), nullable=False),
        sa.Column("recipient_user_id", sa.Integer(), nullable=False),
        sa.Column(
            "channel",
            sa.String(length=32),
            server_default="in_app",
            nullable=False,
        ),
        sa.Column("notification_type", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("resource_type", sa.String(length=48), nullable=True),
        sa.Column("resource_id", sa.Integer(), nullable=True),
        sa.Column(
            "is_read",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_notifications_clinic_id_clinics"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["recipient_user_id"],
            ["users.id"],
            name=op.f("fk_notifications_recipient_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_notifications")),
    )
    op.create_index(
        "ix_notifications_clinic_user_read",
        "notifications",
        ["clinic_id", "recipient_user_id", "is_read"],
        unique=False,
    )

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("clinic_id", sa.Integer(), nullable=False),
        sa.Column("actor_user_id", sa.Integer(), nullable=True),
        sa.Column("actor_role", sa.String(length=32), nullable=False),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("resource_type", sa.String(length=48), nullable=False),
        sa.Column("resource_id", sa.Integer(), nullable=True),
        sa.Column("source_clinic_id", sa.Integer(), nullable=True),
        sa.Column("target_clinic_id", sa.Integer(), nullable=True),
        sa.Column(
            "status",
            sa.String(length=24),
            server_default="success",
            nullable=False,
        ),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            name=op.f("fk_audit_logs_actor_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_audit_logs_clinic_id_clinics"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["source_clinic_id"],
            ["clinics.id"],
            name=op.f("fk_audit_logs_source_clinic_id_clinics"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["target_clinic_id"],
            ["clinics.id"],
            name=op.f("fk_audit_logs_target_clinic_id_clinics"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_audit_logs")),
    )
    op.create_index(
        "ix_audit_logs_clinic_created",
        "audit_logs",
        ["clinic_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_audit_logs_resource",
        "audit_logs",
        ["resource_type", "resource_id"],
        unique=False,
    )

    op.create_table(
        "cross_clinic_shares",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("source_clinic_id", sa.Integer(), nullable=False),
        sa.Column("target_clinic_id", sa.Integer(), nullable=False),
        sa.Column("patient_id", sa.Integer(), nullable=False),
        sa.Column("patient_case_id", sa.Integer(), nullable=True),
        sa.Column("consent_id", sa.Integer(), nullable=True),
        sa.Column(
            "scope",
            sa.String(length=32),
            server_default="read_case",
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.String(length=24),
            server_default="pending",
            nullable=False,
        ),
        sa.Column("reason", sa.String(length=240), nullable=False),
        sa.Column("requested_by_id", sa.Integer(), nullable=True),
        sa.Column("approved_by_id", sa.Integer(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "source_clinic_id <> target_clinic_id",
            name="ck_cross_clinic_shares_distinct_clinics",
        ),
        sa.ForeignKeyConstraint(
            ["approved_by_id"],
            ["users.id"],
            name=op.f("fk_cross_clinic_shares_approved_by_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["consent_id"],
            ["patient_consents.id"],
            name=op.f("fk_cross_clinic_shares_consent_id_patient_consents"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["patient_case_id"],
            ["patient_cases.id"],
            name=op.f("fk_cross_clinic_shares_patient_case_id_patient_cases"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["patients.id"],
            name=op.f("fk_cross_clinic_shares_patient_id_patients"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["requested_by_id"],
            ["users.id"],
            name=op.f("fk_cross_clinic_shares_requested_by_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["source_clinic_id"],
            ["clinics.id"],
            name=op.f("fk_cross_clinic_shares_source_clinic_id_clinics"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["target_clinic_id"],
            ["clinics.id"],
            name=op.f("fk_cross_clinic_shares_target_clinic_id_clinics"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_cross_clinic_shares")),
    )
    op.create_index(
        "ix_cross_clinic_shares_lookup",
        "cross_clinic_shares",
        ["source_clinic_id", "target_clinic_id", "patient_id", "status"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_table("cross_clinic_shares")
    op.drop_table("audit_logs")
    op.drop_table("notifications")

    with op.batch_alter_table("consultations") as batch_op:
        batch_op.drop_index(op.f("ix_consultations_patient_case_id"))
        batch_op.drop_constraint(
            op.f("fk_consultations_patient_case_id_patient_cases"),
            type_="foreignkey",
        )
        batch_op.drop_column("patient_case_id")

    with op.batch_alter_table("diagnostic_documents") as batch_op:
        batch_op.drop_index(op.f("ix_diagnostic_documents_patient_case_id"))
        batch_op.drop_constraint(
            op.f("fk_diagnostic_documents_patient_case_id_patient_cases"),
            type_="foreignkey",
        )
        batch_op.drop_column("patient_case_id")

    op.drop_table("clinical_notes")
    op.drop_table("case_assignments")
    op.drop_table("triage_assessments")
    op.drop_table("triage_rules")
    op.drop_table("vital_signs")
    op.drop_table("patient_cases")
    op.drop_table("specialist_availability")
    op.drop_table("specialists")
    op.drop_table("medical_specialties")
    op.drop_table("patient_medical_histories")
    op.drop_table("patient_consents")

    with op.batch_alter_table("patients") as batch_op:
        batch_op.drop_index("ix_patients_clinic_portal_user")

    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_index("ix_users_clinic_role")
        batch_op.drop_index(op.f("ix_users_role_id"))
        batch_op.drop_constraint(
            op.f("fk_users_role_id_roles"), type_="foreignkey"
        )
        batch_op.drop_column("token_version")
        batch_op.drop_column("role_id")

    with op.batch_alter_table("clinics") as batch_op:
        batch_op.drop_column("updated_at")
        batch_op.drop_column("timezone")

    op.drop_table("role_permissions")
    op.drop_table("roles")
    op.drop_table("permissions")
