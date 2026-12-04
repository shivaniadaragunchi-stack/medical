"""Add clinical rule governance workflow, assessment review, and triage_decisions

Revision ID: 0006_cds_governance
Revises: 0005_vitals_and_vault_security
Create Date: 2026-12-04 05:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0006_cds_governance"
down_revision: Union[str, None] = "0005_vitals_and_vault_security"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("triage_rules") as batch_op:
        batch_op.drop_constraint("uq_triage_rules_clinic_code", type_="unique")
        batch_op.add_column(
            sa.Column("version", sa.Integer(), server_default="1", nullable=False)
        )
        batch_op.add_column(sa.Column("parent_rule_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("description", sa.Text(), nullable=True))
        batch_op.add_column(
            sa.Column(
                "clinical_source",
                sa.String(length=200),
                server_default="Clinic Clinical Governance Committee",
                nullable=False,
            )
        )
        batch_op.add_column(
            sa.Column(
                "is_unvalidated",
                sa.Boolean(),
                server_default=sa.text("false"),
                nullable=False,
            )
        )
        batch_op.add_column(
            sa.Column(
                "status",
                sa.String(length=32),
                server_default="draft",
                nullable=False,
            )
        )
        batch_op.add_column(sa.Column("created_by_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("reviewed_by_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("approved_by_id", sa.Integer(), nullable=True))
        batch_op.add_column(
            sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.add_column(
            sa.Column("activated_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.add_column(
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.add_column(
            sa.Column("retired_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.add_column(sa.Column("rollback_reason", sa.Text(), nullable=True))
        batch_op.create_foreign_key(
            op.f("fk_triage_rules_parent_rule_id_triage_rules"),
            "triage_rules",
            ["parent_rule_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_foreign_key(
            op.f("fk_triage_rules_created_by_id_users"),
            "triage_rules",
            ["created_by_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_foreign_key(
            op.f("fk_triage_rules_reviewed_by_id_users"),
            "triage_rules",
            ["reviewed_by_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_foreign_key(
            op.f("fk_triage_rules_approved_by_id_users"),
            "triage_rules",
            ["approved_by_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_unique_constraint(
            "uq_triage_rules_clinic_code_ver",
            ["clinic_id", "code", "version"],
        )
        batch_op.create_index(
            "ix_triage_rules_clinic_status", ["clinic_id", "status"], unique=False
        )
        batch_op.create_index(
            op.f("ix_triage_rules_status"), ["status"], unique=False
        )

    with op.batch_alter_table("triage_assessments") as batch_op:
        batch_op.add_column(
            sa.Column(
                "triggered_rules_detail",
                sa.JSON(),
                server_default=sa.text("'[]'"),
                nullable=False,
            )
        )
        batch_op.add_column(
            sa.Column(
                "suggested_priority",
                sa.String(length=24),
                server_default="MEDIUM",
                nullable=False,
            )
        )
        batch_op.add_column(
            sa.Column(
                "final_priority",
                sa.String(length=24),
                server_default="MEDIUM",
                nullable=False,
            )
        )
        batch_op.add_column(
            sa.Column(
                "review_status",
                sa.String(length=32),
                server_default="pending_review",
                nullable=False,
            )
        )
        batch_op.add_column(
            sa.Column(
                "requires_manual_triage",
                sa.Boolean(),
                server_default=sa.text("false"),
                nullable=False,
            )
        )
        batch_op.add_column(
            sa.Column(
                "has_critical_alert",
                sa.Boolean(),
                server_default=sa.text("false"),
                nullable=False,
            )
        )
        batch_op.add_column(
            sa.Column(
                "missing_data_flags",
                sa.JSON(),
                server_default=sa.text("'[]'"),
                nullable=False,
            )
        )
        batch_op.add_column(
            sa.Column(
                "data_reliability_warnings",
                sa.JSON(),
                server_default=sa.text("'[]'"),
                nullable=False,
            )
        )
        batch_op.add_column(
            sa.Column("clinician_observations", sa.Text(), nullable=True)
        )
        batch_op.add_column(
            sa.Column("emergency_instructions", sa.Text(), nullable=True)
        )
        batch_op.create_index(
            op.f("ix_triage_assessments_suggested_priority"),
            ["suggested_priority"],
            unique=False,
        )
        batch_op.create_index(
            op.f("ix_triage_assessments_final_priority"),
            ["final_priority"],
            unique=False,
        )
        batch_op.create_index(
            op.f("ix_triage_assessments_review_status"),
            ["review_status"],
            unique=False,
        )

    op.create_table(
        "triage_decisions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("clinic_id", sa.Integer(), nullable=False),
        sa.Column("assessment_id", sa.Integer(), nullable=False),
        sa.Column("reviewer_id", sa.Integer(), nullable=False),
        sa.Column("reviewer_role", sa.String(length=32), nullable=False),
        sa.Column("action", sa.String(length=24), nullable=False),
        sa.Column("previous_priority", sa.String(length=24), nullable=False),
        sa.Column("new_priority", sa.String(length=24), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column(
            "acknowledged_critical_alert",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["assessment_id"],
            ["triage_assessments.id"],
            name=op.f("fk_triage_decisions_assessment_id_triage_assessments"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_triage_decisions_clinic_id_clinics"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["reviewer_id"],
            ["users.id"],
            name=op.f("fk_triage_decisions_reviewer_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_triage_decisions")),
    )
    op.create_index(
        "ix_triage_decisions_clinic_assess",
        "triage_decisions",
        ["clinic_id", "assessment_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_table("triage_decisions")

    with op.batch_alter_table("triage_assessments") as batch_op:
        batch_op.drop_index(op.f("ix_triage_assessments_review_status"))
        batch_op.drop_index(op.f("ix_triage_assessments_final_priority"))
        batch_op.drop_index(op.f("ix_triage_assessments_suggested_priority"))
        batch_op.drop_column("emergency_instructions")
        batch_op.drop_column("clinician_observations")
        batch_op.drop_column("data_reliability_warnings")
        batch_op.drop_column("missing_data_flags")
        batch_op.drop_column("has_critical_alert")
        batch_op.drop_column("requires_manual_triage")
        batch_op.drop_column("review_status")
        batch_op.drop_column("final_priority")
        batch_op.drop_column("suggested_priority")
        batch_op.drop_column("triggered_rules_detail")

    with op.batch_alter_table("triage_rules") as batch_op:
        batch_op.drop_index(op.f("ix_triage_rules_status"))
        batch_op.drop_index("ix_triage_rules_clinic_status")
        batch_op.drop_constraint("uq_triage_rules_clinic_code_ver", type_="unique")
        batch_op.drop_constraint(
            op.f("fk_triage_rules_approved_by_id_users"), type_="foreignkey"
        )
        batch_op.drop_constraint(
            op.f("fk_triage_rules_reviewed_by_id_users"), type_="foreignkey"
        )
        batch_op.drop_constraint(
            op.f("fk_triage_rules_created_by_id_users"), type_="foreignkey"
        )
        batch_op.drop_constraint(
            op.f("fk_triage_rules_parent_rule_id_triage_rules"), type_="foreignkey"
        )
        batch_op.drop_column("rollback_reason")
        batch_op.drop_column("retired_at")
        batch_op.drop_column("expires_at")
        batch_op.drop_column("activated_at")
        batch_op.drop_column("approved_at")
        batch_op.drop_column("approved_by_id")
        batch_op.drop_column("reviewed_by_id")
        batch_op.drop_column("created_by_id")
        batch_op.drop_column("status")
        batch_op.drop_column("is_unvalidated")
        batch_op.drop_column("clinical_source")
        batch_op.drop_column("description")
        batch_op.drop_column("parent_rule_id")
        batch_op.drop_column("version")
        batch_op.create_unique_constraint(
            "uq_triage_rules_clinic_code", ["clinic_id", "code"]
        )
