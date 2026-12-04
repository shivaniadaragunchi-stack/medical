from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models.case import TriageAssessment, TriageDecision, TriageRule


class CdsRepository:
    """Tenant-isolated data access for clinical rules, assessments, and decisions."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def list_rules(
        self, clinic_id: int, *, status: str | None = None
    ) -> list[TriageRule]:
        stmt = select(TriageRule).where(TriageRule.clinic_id == clinic_id)
        if status is not None:
            stmt = stmt.where(TriageRule.status == status)
        stmt = stmt.order_by(TriageRule.code.asc(), TriageRule.version.desc())
        return list(self._db.scalars(stmt).all())

    def get_rule_by_id(self, clinic_id: int, rule_id: int) -> TriageRule | None:
        stmt = select(TriageRule).where(
            TriageRule.clinic_id == clinic_id, TriageRule.id == rule_id
        )
        return self._db.scalar(stmt)

    def get_latest_rule_version(
        self, clinic_id: int, code: str
    ) -> TriageRule | None:
        stmt = (
            select(TriageRule)
            .where(TriageRule.clinic_id == clinic_id, TriageRule.code == code)
            .order_by(TriageRule.version.desc())
            .limit(1)
        )
        return self._db.scalar(stmt)

    def get_next_version_number(self, clinic_id: int, code: str) -> int:
        max_ver = self._db.scalar(
            select(func.max(TriageRule.version)).where(
                TriageRule.clinic_id == clinic_id, TriageRule.code == code
            )
        )
        return int(max_ver or 0) + 1

    def get_active_rules(
        self, clinic_id: int, *, allow_unvalidated: bool
    ) -> list[TriageRule]:
        now = datetime.now(timezone.utc)
        stmt = select(TriageRule).where(
            TriageRule.clinic_id == clinic_id,
            TriageRule.status == "active",
            TriageRule.is_active.is_(True),
        )
        if not allow_unvalidated:
            stmt = stmt.where(TriageRule.is_unvalidated.is_(False))
        rules = list(self._db.scalars(stmt).all())
        valid: list[TriageRule] = []
        for rule in rules:
            if rule.expires_at is not None:
                exp = rule.expires_at
                if exp.tzinfo is None:
                    exp = exp.replace(tzinfo=timezone.utc)
                if exp <= now:
                    continue
            valid.append(rule)
        return valid

    def create_rule(self, **kwargs: object) -> TriageRule:
        rule = TriageRule(**kwargs)
        self._db.add(rule)
        self._db.commit()
        self._db.refresh(rule)
        return rule

    def update_rule(
        self, rule: TriageRule, updates: dict[str, object]
    ) -> TriageRule:
        for k, v in updates.items():
            setattr(rule, k, v)
        self._db.commit()
        self._db.refresh(rule)
        return rule

    def retire_active_versions(
        self, clinic_id: int, code: str, *, exclude_id: int | None = None
    ) -> None:
        now = datetime.now(timezone.utc)
        stmt = select(TriageRule).where(
            TriageRule.clinic_id == clinic_id,
            TriageRule.code == code,
            TriageRule.status == "active",
        )
        for existing in self._db.scalars(stmt).all():
            if exclude_id is not None and existing.id == exclude_id:
                continue
            existing.status = "retired"
            existing.is_active = False
            existing.retired_at = now
        self._db.flush()

    def create_assessment(self, **kwargs: object) -> TriageAssessment:
        assessment = TriageAssessment(**kwargs)
        self._db.add(assessment)
        self._db.commit()
        return self.get_assessment_by_id(
            int(assessment.clinic_id), int(assessment.id)
        )  # type: ignore[return-value]

    def get_assessment_by_id(
        self, clinic_id: int, assessment_id: int
    ) -> TriageAssessment | None:
        stmt = (
            select(TriageAssessment)
            .options(selectinload(TriageAssessment.decisions))
            .where(
                TriageAssessment.clinic_id == clinic_id,
                TriageAssessment.id == assessment_id,
            )
        )
        return self._db.scalar(stmt)

    def list_assessments(
        self,
        clinic_id: int,
        *,
        priority: str | None = None,
        review_status: str | None = None,
        patient_id: int | None = None,
        patient_ids: list[int] | None = None,
    ) -> list[TriageAssessment]:
        stmt = (
            select(TriageAssessment)
            .options(selectinload(TriageAssessment.decisions))
            .where(TriageAssessment.clinic_id == clinic_id)
        )
        if priority is not None:
            stmt = stmt.where(TriageAssessment.final_priority == priority)
        if review_status is not None:
            stmt = stmt.where(TriageAssessment.review_status == review_status)
        if patient_id is not None:
            stmt = stmt.where(TriageAssessment.patient_id == patient_id)
        if patient_ids is not None:
            if not patient_ids:
                return []
            stmt = stmt.where(TriageAssessment.patient_id.in_(patient_ids))
        stmt = stmt.order_by(
            TriageAssessment.priority_score.desc(),
            TriageAssessment.created_at.desc(),
        )
        return list(self._db.scalars(stmt).all())

    def add_decision(
        self,
        *,
        assessment: TriageAssessment,
        clinic_id: int,
        reviewer_id: int,
        reviewer_role: str,
        action: str,
        previous_priority: str,
        new_priority: str,
        reason: str,
        acknowledged_critical_alert: bool,
        new_review_status: str,
    ) -> TriageAssessment:
        decision = TriageDecision(
            clinic_id=clinic_id,
            assessment_id=assessment.id,
            reviewer_id=reviewer_id,
            reviewer_role=reviewer_role,
            action=action,
            previous_priority=previous_priority,
            new_priority=new_priority,
            reason=reason,
            acknowledged_critical_alert=acknowledged_critical_alert,
        )
        self._db.add(decision)
        assessment.final_priority = new_priority
        assessment.review_status = new_review_status
        self._db.commit()
        return self.get_assessment_by_id(clinic_id, assessment.id)  # type: ignore[return-value]
