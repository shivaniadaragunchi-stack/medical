"""Add specialist profiles, leaves, clinic routing policies, and concurrency-safe case assignments

Revision ID: 0007_specialist_routing
Revises: 0006_cds_governance
Create Date: 2026-12-04 06:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0007_specialist_routing"
down_revision: Union[str, None] = "0006_cds_governance"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("specialists") as batch_op:
        batch_op.add_column(
            sa.Column("qualifications", sa.String(length=240), nullable=True)
        )
        batch_op.add_column(
            sa.Column(
                "years_experience",
                sa.Integer(),
                server_default="0",
                nullable=False,
            )
        )
        batch_op.add_column(
            sa.Column(
                "affiliations",
                sa.JSON(),
                server_default=sa.text("'[]'"),
                nullable=False,
            )
        )
        batch_op.add_column(
            sa.Column(
                "service_capabilities",
                sa.JSON(),
                server_default=sa.text("'[]'"),
                nullable=False,
            )
        )
        batch_op.add_column(
            sa.Column(
                "working_hours_summary", sa.String(length=160), nullable=True
            )
        )
        batch_op.add_column(
            sa.Column(
                "max_active_cases",
                sa.Integer(),
                server_default="10",
                nullable=False,
            )
        )
        batch_op.add_column(
            sa.Column(
                "is_active",
                sa.Boolean(),
                server_default=sa.text("true"),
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

    with op.batch_alter_table("specialist_availability") as batch_op:
        batch_op.add_column(
            sa.Column(
                "slot_type",
                sa.String(length=32),
                server_default="regular",
                nullable=False,
            )
        )

    op.create_table(
        "specialist_leaves",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("clinic_id", sa.Integer(), nullable=False),
        sa.Column("specialist_id", sa.Integer(), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("reason", sa.String(length=240), nullable=False),
        sa.Column(
            "status",
            sa.String(length=24),
            server_default="scheduled",
            nullable=False,
        ),
        sa.Column("created_by_id", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "end_date >= start_date", name="ck_specialist_leaves_dates"
        ),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_specialist_leaves_clinic_id_clinics"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_id"],
            ["users.id"],
            name=op.f("fk_specialist_leaves_created_by_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["specialist_id"],
            ["specialists.id"],
            name=op.f("fk_specialist_leaves_specialist_id_specialists"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_specialist_leaves")),
    )
    op.create_index(
        "ix_specialist_leaves_clinic_spec_dates",
        "specialist_leaves",
        ["clinic_id", "specialist_id", "start_date", "end_date"],
        unique=False,
    )

    op.create_table(
        "clinic_routing_policies",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("clinic_id", sa.Integer(), nullable=False),
        sa.Column(
            "auto_assign_enabled",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "allow_cross_clinic_routing",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "default_max_active_cases",
            sa.Integer(),
            server_default="10",
            nullable=False,
        ),
        sa.Column("updated_by_id", sa.Integer(), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_clinic_routing_policies_clinic_id_clinics"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by_id"],
            ["users.id"],
            name=op.f("fk_clinic_routing_policies_updated_by_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_clinic_routing_policies")),
        sa.UniqueConstraint("clinic_id", name=op.f("uq_clinic_routing_policies_clinic_id")),
    )

    with op.batch_alter_table("case_assignments") as batch_op:
        batch_op.add_column(sa.Column("assessment_id", sa.Integer(), nullable=True))
        batch_op.add_column(
            sa.Column(
                "assignment_mode",
                sa.String(length=32),
                server_default="manual",
                nullable=False,
            )
        )
        batch_op.add_column(
            sa.Column(
                "case_priority",
                sa.String(length=24),
                server_default="MEDIUM",
                nullable=False,
            )
        )
        batch_op.add_column(
            sa.Column(
                "is_active",
                sa.Boolean(),
                server_default=sa.text("true"),
                nullable=False,
            )
        )
        batch_op.add_column(
            sa.Column("routing_explanation", sa.Text(), nullable=True)
        )
        batch_op.add_column(
            sa.Column("rejection_reason", sa.Text(), nullable=True)
        )
        batch_op.add_column(
            sa.Column("unassigned_reason", sa.Text(), nullable=True)
        )
        batch_op.add_column(
            sa.Column("escalated_reason", sa.Text(), nullable=True)
        )
        batch_op.add_column(
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("CURRENT_TIMESTAMP"),
                nullable=False,
            )
        )
        batch_op.create_foreign_key(
            op.f("fk_case_assignments_assessment_id_triage_assessments"),
            "triage_assessments",
            ["assessment_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_index(
            op.f("ix_case_assignments_is_active"), ["is_active"], unique=False
        )

    op.create_index(
        "uq_case_assignments_one_active_per_case",
        "case_assignments",
        ["clinic_id", "patient_case_id"],
        unique=True,
        sqlite_where=sa.text("is_active = 1"),
        postgresql_where=sa.text("is_active = true"),
    )


def downgrade() -> None:
    op.drop_index(
        "uq_case_assignments_one_active_per_case", table_name="case_assignments"
    )
    with op.batch_alter_table("case_assignments") as batch_op:
        batch_op.drop_index(op.f("ix_case_assignments_is_active"))
        batch_op.drop_constraint(
            op.f("fk_case_assignments_assessment_id_triage_assessments"),
            type_="foreignkey",
        )
        batch_op.drop_column("updated_at")
        batch_op.drop_column("escalated_reason")
        batch_op.drop_column("unassigned_reason")
        batch_op.drop_column("rejection_reason")
        batch_op.drop_column("routing_explanation")
        batch_op.drop_column("is_active")
        batch_op.drop_column("case_priority")
        batch_op.drop_column("assignment_mode")
        batch_op.drop_column("assessment_id")

    op.drop_table("clinic_routing_policies")
    op.drop_table("specialist_leaves")

    with op.batch_alter_table("specialist_availability") as batch_op:
        batch_op.drop_column("slot_type")

    with op.batch_alter_table("specialists") as batch_op:
        batch_op.drop_column("updated_at")
        batch_op.drop_column("is_active")
        batch_op.drop_column("max_active_cases")
        batch_op.drop_column("working_hours_summary")
        batch_op.drop_column("service_capabilities")
        batch_op.drop_column("affiliations")
        batch_op.drop_column("years_experience")
        batch_op.drop_column("qualifications")
