import { FormEvent, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertOctagon,
  AlertTriangle,
  CheckCircle2,
  ClipboardCheck,
  History,
  Plus,
  RotateCcw,
  Send,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { useAuth } from "@/context/AuthContext";
import {
  api,
  type PriorityLevel,
  type TriageAssessment,
} from "@/lib/api";

function priorityBadgeVariant(priority: string) {
  if (priority === "CRITICAL") return "destructive";
  if (priority === "HIGH") return "warning";
  if (priority === "MEDIUM") return "default";
  return "secondary";
}

function ruleStatusVariant(status: string) {
  if (status === "active") return "success";
  if (status === "approved") return "default";
  if (status === "medical_review") return "warning";
  if (status === "rolled_back" || status === "retired") return "destructive";
  return "secondary";
}

export function TriagePage() {
  const { hasRole, hasPermission } = useAuth();
  const queryClient = useQueryClient();

  const canReview = hasPermission("triage:assign");
  const isMedicalApprover = hasRole("doctor", "specialist");
  const canAuthorRules = hasRole("doctor", "specialist", "clinic_admin");

  const [activeTab, setActiveTab] = useState<"queue" | "rules">("queue");
  const [priorityFilter, setPriorityFilter] = useState<string>("");
  const [reviewFilter, setReviewFilter] = useState<string>("");

  // Evaluation form state
  const [patientId, setPatientId] = useState("");
  const [chiefComplaint, setChiefComplaint] = useState("");
  const [symptomsText, setSymptomsText] = useState("");
  const [observations, setObservations] = useState("");
  const [useInlineVitals, setUseInlineVitals] = useState(true);
  const [heartRate, setHeartRate] = useState("");
  const [bpSystolic, setBpSystolic] = useState("");
  const [bpDiastolic, setBpDiastolic] = useState("");
  const [temperatureC, setTemperatureC] = useState("");
  const [spo2, setSpo2] = useState("");
  const [respRate, setRespRate] = useState("");
  const [painScore, setPainScore] = useState("2");
  const [durationHours, setDurationHours] = useState("4");

  // Clinician review state per assessment
  const [reviewActionById, setReviewActionById] = useState<
    Record<number, "confirm" | "override" | "escalate">
  >({});
  const [overridePrioById, setOverridePrioById] = useState<
    Record<number, PriorityLevel>
  >({});
  const [reasonById, setReasonById] = useState<Record<number, string>>({});
  const [ackCriticalById, setAckCriticalById] = useState<
    Record<number, boolean>
  >({});
  const [reviewError, setReviewError] = useState<string | null>(null);

  // Rule creation state
  const [ruleCode, setRuleCode] = useState("");
  const [ruleName, setRuleName] = useState("");
  const [ruleSource, setRuleSource] = useState(
    "Clinic Clinical Governance Committee"
  );
  const [ruleTargetPrio, setRuleTargetPrio] = useState<PriorityLevel>("HIGH");
  const [ruleSpecialty, setRuleSpecialty] = useState("Cardiology");
  const [ruleDelta, setRuleDelta] = useState("30");
  const [ruleSpo2Lt, setRuleSpo2Lt] = useState("");
  const [ruleHrGte, setRuleHrGte] = useState("");
  const [ruleKeywords, setRuleKeywords] = useState("");
  const [ruleExpiresAt, setRuleExpiresAt] = useState("");
  const [ruleUnvalidated, setRuleUnvalidated] = useState(false);
  const [rollbackReasonById, setRollbackReasonById] = useState<
    Record<number, string>
  >({});
  const [ruleActionError, setRuleActionError] = useState<string | null>(null);

  const patientsQuery = useQuery({
    queryKey: ["patients"],
    queryFn: api.listPatients,
  });

  const assessmentsQuery = useQuery({
    queryKey: ["cds-assessments", priorityFilter, reviewFilter],
    queryFn: () =>
      api.listCdsAssessments({
        priority: priorityFilter || undefined,
        review_status: reviewFilter || undefined,
      }),
  });

  const rulesQuery = useQuery({
    queryKey: ["cds-rules"],
    queryFn: () => api.listCdsRules(),
  });

  const evaluateMutation = useMutation({
    mutationFn: api.evaluateCdsTriage,
    onSuccess: () => {
      setChiefComplaint("");
      setSymptomsText("");
      setObservations("");
      setHeartRate("");
      setBpSystolic("");
      setBpDiastolic("");
      setTemperatureC("");
      setSpo2("");
      setRespRate("");
      queryClient.invalidateQueries({ queryKey: ["cds-assessments"] });
      queryClient.invalidateQueries({ queryKey: ["vital-trends"] });
    },
  });

  const reviewMutation = useMutation({
    mutationFn: ({
      assessmentId,
      payload,
    }: {
      assessmentId: number;
      payload: Parameters<typeof api.reviewCdsAssessment>[1];
    }) => api.reviewCdsAssessment(assessmentId, payload),
    onSuccess: (_, vars) => {
      setReviewError(null);
      setReasonById((prev) => ({ ...prev, [vars.assessmentId]: "" }));
      setAckCriticalById((prev) => ({ ...prev, [vars.assessmentId]: false }));
      queryClient.invalidateQueries({ queryKey: ["cds-assessments"] });
    },
    onError: (err) => setReviewError((err as Error).message),
  });

  const createRuleMutation = useMutation({
    mutationFn: api.createCdsRuleDraft,
    onSuccess: () => {
      setRuleActionError(null);
      setRuleCode("");
      setRuleName("");
      setRuleSpo2Lt("");
      setRuleHrGte("");
      setRuleKeywords("");
      setRuleExpiresAt("");
      queryClient.invalidateQueries({ queryKey: ["cds-rules"] });
    },
    onError: (err) => setRuleActionError((err as Error).message),
  });

  const ruleLifecycleMutation = useMutation({
    mutationFn: async (params: {
      type: "submit" | "approve" | "activate" | "retire" | "rollback";
      ruleId: number;
      reason?: string;
    }) => {
      if (params.type === "submit")
        return api.submitCdsRuleReview(params.ruleId);
      if (params.type === "approve") return api.approveCdsRule(params.ruleId);
      if (params.type === "activate") return api.activateCdsRule(params.ruleId);
      if (params.type === "retire") return api.retireCdsRule(params.ruleId);
      return api.rollbackCdsRule(
        params.ruleId,
        params.reason || "Rolled back by qualified medical reviewer"
      );
    },
    onSuccess: () => {
      setRuleActionError(null);
      queryClient.invalidateQueries({ queryKey: ["cds-rules"] });
    },
    onError: (err) => setRuleActionError((err as Error).message),
  });

  const patients = patientsQuery.data ?? [];
  const effectivePatientId =
    patientId || (patients.length > 0 ? String(patients[0].id) : "");
  const patientMap = new Map(patients.map((p) => [p.id, p]));

  const handleEvaluate = (e: FormEvent) => {
    e.preventDefault();
    if (!effectivePatientId) return;
    const symptoms = symptomsText
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);

    evaluateMutation.mutate({
      patient_id: Number(effectivePatientId),
      chief_complaint: chiefComplaint.trim(),
      symptoms,
      clinician_observations: observations.trim() || undefined,
      vitals: useInlineVitals
        ? {
            heart_rate: heartRate ? Number(heartRate) : null,
            bp_systolic: bpSystolic ? Number(bpSystolic) : null,
            bp_diastolic: bpDiastolic ? Number(bpDiastolic) : null,
            temperature_c: temperatureC ? Number(temperatureC) : null,
            spo2: spo2 ? Number(spo2) : null,
          }
        : undefined,
      respiratory_rate:
        useInlineVitals && respRate ? Number(respRate) : undefined,
      pain_score: Number(painScore || 0),
      duration_hours: Number(durationHours || 1),
    });
  };

  const handleCreateRule = (e: FormEvent) => {
    e.preventDefault();
    setRuleActionError(null);
    const cond: Record<string, unknown> = { match_mode: "all" };
    if (ruleSpo2Lt) cond.spo2_lt = Number(ruleSpo2Lt);
    if (ruleHrGte) cond.heart_rate_gte = Number(ruleHrGte);
    const kws = ruleKeywords
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    if (kws.length > 0) cond.any_symptom_keywords = kws;

    createRuleMutation.mutate({
      code: ruleCode.trim().toUpperCase(),
      name: ruleName.trim(),
      clinical_source: ruleSource.trim(),
      is_unvalidated: ruleUnvalidated,
      condition_json: cond,
      priority_delta: Number(ruleDelta || 20),
      target_acuity: ruleTargetPrio,
      recommended_specialty: ruleSpecialty.trim(),
      expires_at: ruleExpiresAt
        ? new Date(ruleExpiresAt).toISOString()
        : undefined,
    });
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">
            Clinically Governed CDS & Intelligent Triage
          </h1>
          <p className="text-sm text-muted-foreground">
            Rules-based priority suggestion, missing-data checks, clinician overrides, and governed rule versioning.
          </p>
        </div>

        <div className="flex rounded-md border bg-card p-1 text-xs">
          <button
            type="button"
            onClick={() => setActiveTab("queue")}
            className={`rounded px-3 py-1.5 font-medium ${
              activeTab === "queue"
                ? "bg-primary text-primary-foreground"
                : "text-muted-foreground hover:text-foreground"
            }`}
          >
            Triage Queue & Evaluation
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("rules")}
            className={`rounded px-3 py-1.5 font-medium ${
              activeTab === "rules"
                ? "bg-primary text-primary-foreground"
                : "text-muted-foreground hover:text-foreground"
            }`}
          >
            Clinical Rule Governance ({(rulesQuery.data ?? []).length})
          </button>
        </div>
      </div>

      <Card className="border-amber-200 bg-amber-50/70">
        <CardContent className="flex items-start gap-3 py-3 text-xs text-amber-950">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
          <span>
            <strong>Clinical Safety Boundary:</strong> This CDS engine suggests
            review priorities (CRITICAL / HIGH / MEDIUM / LOW) and specialist
            routing only. It never diagnoses diseases, never prescribes
            treatment, and never provides real-time emergency monitoring.
          </span>
        </CardContent>
      </Card>

      {activeTab === "queue" ? (
        <>
          <Card>
            <CardHeader>
              <CardTitle>Run Governed CDS Triage Evaluation</CardTitle>
              <CardDescription>
                Evaluates symptoms, submitted or latest vital signs, patient medical history, and clinician observations against active clinic rules.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {evaluateMutation.error ? (
                <div className="mb-3 rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">
                  {(evaluateMutation.error as Error).message}
                </div>
              ) : null}

              <form onSubmit={handleEvaluate} className="space-y-4">
                <div className="grid gap-3 sm:grid-cols-2">
                  <Select
                    value={effectivePatientId}
                    onChange={(e) => setPatientId(e.target.value)}
                    required
                  >
                    {patients.length === 0 ? (
                      <option value="">No patients available</option>
                    ) : (
                      patients.map((p) => (
                        <option key={p.id} value={p.id}>
                          {p.full_name} ({p.mrn})
                        </option>
                      ))
                    )}
                  </Select>
                  <Input
                    placeholder="Chief Complaint *"
                    value={chiefComplaint}
                    onChange={(e) => setChiefComplaint(e.target.value)}
                    required
                  />
                </div>

                <div className="grid gap-3 sm:grid-cols-2">
                  <Input
                    placeholder="Symptoms (comma-separated, e.g. chest pain, dyspnea)"
                    value={symptomsText}
                    onChange={(e) => setSymptomsText(e.target.value)}
                  />
                  <Input
                    placeholder="Clinician Observations (optional)"
                    value={observations}
                    onChange={(e) => setObservations(e.target.value)}
                  />
                </div>

                <div className="space-y-2 rounded-md border bg-muted/20 p-3">
                  <label className="flex items-center gap-2 text-xs font-medium">
                    <input
                      type="checkbox"
                      checked={useInlineVitals}
                      onChange={(e) => setUseInlineVitals(e.target.checked)}
                    />
                    Submit vital signs with this evaluation (uncheck to use latest historical vital signs or flag missing data)
                  </label>

                  {useInlineVitals ? (
                    <div className="grid grid-cols-2 gap-2 sm:grid-cols-6">
                      <label className="space-y-1 text-[11px] font-medium text-muted-foreground">
                        <span>HR (bpm)</span>
                        <Input
                          type="number"
                          placeholder="HR (bpm)"
                          value={heartRate}
                          onChange={(e) => setHeartRate(e.target.value)}
                        />
                      </label>
                      <label className="space-y-1 text-[11px] font-medium text-muted-foreground">
                        <span>BP Sys (mmHg)</span>
                        <Input
                          type="number"
                          placeholder="BP Sys"
                          value={bpSystolic}
                          onChange={(e) => setBpSystolic(e.target.value)}
                        />
                      </label>
                      <label className="space-y-1 text-[11px] font-medium text-muted-foreground">
                        <span>BP Dia (mmHg)</span>
                        <Input
                          type="number"
                          placeholder="BP Dia"
                          value={bpDiastolic}
                          onChange={(e) => setBpDiastolic(e.target.value)}
                        />
                      </label>
                      <label className="space-y-1 text-[11px] font-medium text-muted-foreground">
                        <span>Temp (°C)</span>
                        <Input
                          type="number"
                          step="0.1"
                          placeholder="Temp (°C)"
                          value={temperatureC}
                          onChange={(e) => setTemperatureC(e.target.value)}
                        />
                      </label>
                      <label className="space-y-1 text-[11px] font-medium text-muted-foreground">
                        <span>SpO2 (%)</span>
                        <Input
                          type="number"
                          placeholder="SpO2 (%)"
                          value={spo2}
                          onChange={(e) => setSpo2(e.target.value)}
                        />
                      </label>
                      <label className="space-y-1 text-[11px] font-medium text-muted-foreground">
                        <span>Resp (/min)</span>
                        <Input
                          type="number"
                          placeholder="Resp (/min)"
                          value={respRate}
                          onChange={(e) => setRespRate(e.target.value)}
                        />
                      </label>
                    </div>
                  ) : null}
                </div>

                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="flex items-center gap-3 text-xs text-muted-foreground">
                    <label className="flex items-center gap-1.5">
                      Pain (0-10):
                      <Input
                        type="number"
                        min={0}
                        max={10}
                        className="w-16"
                        value={painScore}
                        onChange={(e) => setPainScore(e.target.value)}
                      />
                    </label>
                    <label className="flex items-center gap-1.5">
                      Duration (h):
                      <Input
                        type="number"
                        min={0}
                        className="w-20"
                        value={durationHours}
                        onChange={(e) => setDurationHours(e.target.value)}
                      />
                    </label>
                  </div>
                  <Button
                    type="submit"
                    disabled={
                      evaluateMutation.isPending || !effectivePatientId
                    }
                  >
                    <Send className="h-4 w-4" />
                    {evaluateMutation.isPending
                      ? "Evaluating Rules..."
                      : "Evaluate Triage Priority"}
                  </Button>
                </div>
              </form>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <CardTitle>Triage Assessments & Review Queue</CardTitle>
                  <CardDescription>
                    Filter by priority or review status. Every assessment and clinician decision is preserved immutably.
                  </CardDescription>
                </div>
                <div className="flex flex-wrap gap-2">
                  <Select
                    className="h-8 w-36 text-xs"
                    value={priorityFilter}
                    onChange={(e) => setPriorityFilter(e.target.value)}
                  >
                    <option value="">All Priorities</option>
                    <option value="CRITICAL">CRITICAL</option>
                    <option value="HIGH">HIGH</option>
                    <option value="MEDIUM">MEDIUM</option>
                    <option value="LOW">LOW</option>
                  </Select>
                  <Select
                    className="h-8 w-40 text-xs"
                    value={reviewFilter}
                    onChange={(e) => setReviewFilter(e.target.value)}
                  >
                    <option value="">All Review States</option>
                    <option value="pending_review">pending_review</option>
                    <option value="confirmed">confirmed</option>
                    <option value="overridden">overridden</option>
                    <option value="escalated">escalated</option>
                  </Select>
                </div>
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              {reviewError ? (
                <div className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">
                  {reviewError}
                </div>
              ) : null}

              {assessmentsQuery.isLoading ? (
                <p className="text-sm text-muted-foreground">
                  Loading CDS assessments...
                </p>
              ) : (assessmentsQuery.data ?? []).length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  No triage assessments match the current filter.
                </p>
              ) : (
                (assessmentsQuery.data ?? []).map((a: TriageAssessment) => {
                  const patient = patientMap.get(a.patient_id);
                  const action = reviewActionById[a.id] ?? "confirm";
                  const overridePrio =
                    overridePrioById[a.id] ??
                    (a.final_priority as PriorityLevel);
                  const reason = reasonById[a.id] ?? "";
                  const ackCrit = ackCriticalById[a.id] ?? false;

                  return (
                    <div
                      key={a.id}
                      className="space-y-3 rounded-lg border bg-card p-4"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-2">
                          <Badge
                            variant={priorityBadgeVariant(a.final_priority)}
                          >
                            {a.final_priority} · {a.priority_score}/100
                          </Badge>
                          {a.suggested_priority !== a.final_priority ? (
                            <Badge variant="outline">
                              Suggested: {a.suggested_priority}
                            </Badge>
                          ) : null}
                          <span className="font-semibold">
                            {patient?.full_name ?? `Patient #${a.patient_id}`}
                          </span>
                          <Badge variant="outline">
                            Route: {a.recommended_specialty}
                          </Badge>
                          <Badge variant="secondary">{a.review_status}</Badge>
                          {a.requires_manual_triage ? (
                            <Badge variant="warning">
                              MANUAL TRIAGE REQUIRED
                            </Badge>
                          ) : null}
                        </div>
                        <span className="text-xs text-muted-foreground">
                          {new Date(a.created_at).toLocaleString()}
                        </span>
                      </div>

                      {a.emergency_instructions ? (
                        <div className="flex items-start gap-2 rounded-md border border-red-300 bg-red-50 p-2.5 text-xs text-red-900">
                          <AlertOctagon className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />
                          <span>{a.emergency_instructions}</span>
                        </div>
                      ) : null}

                      <p className="text-xs text-muted-foreground">
                        {a.routing_rationale}
                      </p>

                      {a.triggered_rules_detail.length > 0 ? (
                        <div className="space-y-1.5 rounded-md border bg-muted/20 p-2.5">
                          <div className="text-xs font-semibold">
                            Triggered Clinical Rules & Sources
                          </div>
                          {a.triggered_rules_detail.map((tr, idx) => (
                            <div
                              key={idx}
                              className="flex flex-wrap items-center justify-between gap-2 text-xs"
                            >
                              <div>
                                <span className="font-medium">
                                  {tr.rule_name}
                                </span>{" "}
                                (<code>{tr.rule_code}</code> v{tr.version}) —{" "}
                                <span className="text-muted-foreground">
                                  {tr.matched_criteria.join("; ")}
                                </span>
                              </div>
                              <div className="flex items-center gap-1.5">
                                <Badge variant="outline">
                                  {tr.clinical_source}
                                </Badge>
                                {tr.is_unvalidated ? (
                                  <Badge variant="destructive">
                                    UNVALIDATED
                                  </Badge>
                                ) : null}
                              </div>
                            </div>
                          ))}
                        </div>
                      ) : null}

                      {a.missing_data_flags.length > 0 ||
                      a.data_reliability_warnings.length > 0 ? (
                        <div className="flex flex-wrap gap-1.5">
                          {[
                            ...a.missing_data_flags,
                            ...a.data_reliability_warnings,
                          ].map((msg, idx) => (
                            <span
                              key={idx}
                              className="inline-flex items-center gap-1 rounded bg-amber-50 px-2 py-0.5 text-xs text-amber-900"
                            >
                              <AlertTriangle className="h-3 w-3" />
                              {msg}
                            </span>
                          ))}
                        </div>
                      ) : null}

                      {a.decisions.length > 0 ? (
                        <div className="space-y-1 rounded-md border bg-muted/10 p-2.5">
                          <div className="flex items-center gap-1.5 text-xs font-semibold">
                            <History className="h-3.5 w-3.5" />
                            Decision Audit History
                          </div>
                          {a.decisions.map((d) => (
                            <div
                              key={d.id}
                              className="text-xs text-muted-foreground"
                            >
                              <strong>{d.action.toUpperCase()}</strong> (
                              {d.previous_priority} → {d.new_priority}) by{" "}
                              {d.reviewer_role} · "{d.reason}" ·{" "}
                              {new Date(d.created_at).toLocaleString()}
                            </div>
                          ))}
                        </div>
                      ) : null}

                      {canReview ? (
                        <form
                          onSubmit={(e) => {
                            e.preventDefault();
                            reviewMutation.mutate({
                              assessmentId: a.id,
                              payload: {
                                action,
                                new_priority:
                                  action === "confirm"
                                    ? undefined
                                    : overridePrio,
                                reason,
                                acknowledge_critical_alert: ackCrit,
                              },
                            });
                          }}
                          className="space-y-2 border-t pt-3"
                        >
                          <div className="grid gap-2 sm:grid-cols-4">
                            <Select
                              className="h-8 text-xs"
                              value={action}
                              onChange={(e) =>
                                setReviewActionById((prev) => ({
                                  ...prev,
                                  [a.id]: e.target.value as
                                    | "confirm"
                                    | "override"
                                    | "escalate",
                                }))
                              }
                            >
                              <option value="confirm">Confirm Priority</option>
                              <option value="escalate">Escalate Priority</option>
                              <option value="override">Override Priority</option>
                            </Select>

                            {action !== "confirm" ? (
                              <Select
                                className="h-8 text-xs"
                                value={overridePrio}
                                onChange={(e) =>
                                  setOverridePrioById((prev) => ({
                                    ...prev,
                                    [a.id]: e.target.value as PriorityLevel,
                                  }))
                                }
                              >
                                <option value="CRITICAL">CRITICAL</option>
                                <option value="HIGH">HIGH</option>
                                <option value="MEDIUM">MEDIUM</option>
                                <option value="LOW">LOW</option>
                              </Select>
                            ) : null}

                            <Input
                              className="h-8 text-xs sm:col-span-2"
                              placeholder="Mandatory clinician review reason..."
                              value={reason}
                              onChange={(e) =>
                                setReasonById((prev) => ({
                                  ...prev,
                                  [a.id]: e.target.value,
                                }))
                              }
                              minLength={5}
                              required
                            />
                          </div>

                          <div className="flex flex-wrap items-center justify-between gap-2">
                            {a.has_critical_alert &&
                            action === "override" &&
                            overridePrio !== "CRITICAL" ? (
                              <label className="flex items-center gap-2 text-xs text-red-800">
                                <input
                                  type="checkbox"
                                  checked={ackCrit}
                                  onChange={(e) =>
                                    setAckCriticalById((prev) => ({
                                      ...prev,
                                      [a.id]: e.target.checked,
                                    }))
                                  }
                                />
                                Acknowledge downgrading CRITICAL alert (DOCTOR /
                                SPECIALIST only)
                              </label>
                            ) : (
                              <span />
                            )}
                            <Button
                              type="submit"
                              size="sm"
                              variant="outline"
                              disabled={reviewMutation.isPending}
                            >
                              <ClipboardCheck className="h-3.5 w-3.5" />
                              Record Decision
                            </Button>
                          </div>
                        </form>
                      ) : null}
                    </div>
                  );
                })
              )}
            </CardContent>
          </Card>
        </>
      ) : (
        <div className="space-y-6">
          {canAuthorRules ? (
            <Card>
              <CardHeader>
                <CardTitle>Author Versioned Clinical Rule Draft</CardTitle>
                <CardDescription>
                  Rules follow draft → medical_review → approved → active governance. Only DOCTOR or SPECIALIST roles can approve, activate, or roll back rules.
                </CardDescription>
              </CardHeader>
              <CardContent>
                {ruleActionError ? (
                  <div className="mb-3 rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">
                    {ruleActionError}
                  </div>
                ) : null}
                <form
                  onSubmit={handleCreateRule}
                  className="grid gap-3 sm:grid-cols-3"
                >
                  <Input
                    placeholder="Rule Code (e.g. SEPSIS_FEVER_HR)"
                    value={ruleCode}
                    onChange={(e) => setRuleCode(e.target.value)}
                    required
                  />
                  <Input
                    placeholder="Rule Name"
                    value={ruleName}
                    onChange={(e) => setRuleName(e.target.value)}
                    required
                  />
                  <Input
                    placeholder="Clinical Source Citation"
                    value={ruleSource}
                    onChange={(e) => setRuleSource(e.target.value)}
                    required
                  />
                  <Select
                    value={ruleTargetPrio}
                    onChange={(e) =>
                      setRuleTargetPrio(e.target.value as PriorityLevel)
                    }
                  >
                    <option value="CRITICAL">CRITICAL</option>
                    <option value="HIGH">HIGH</option>
                    <option value="MEDIUM">MEDIUM</option>
                    <option value="LOW">LOW</option>
                  </Select>
                  <Input
                    placeholder="Recommended Specialty"
                    value={ruleSpecialty}
                    onChange={(e) => setRuleSpecialty(e.target.value)}
                    required
                  />
                  <Input
                    type="number"
                    placeholder="Priority Score Delta"
                    value={ruleDelta}
                    onChange={(e) => setRuleDelta(e.target.value)}
                  />
                  <Input
                    type="number"
                    placeholder="Condition: SpO2 < (%)"
                    value={ruleSpo2Lt}
                    onChange={(e) => setRuleSpo2Lt(e.target.value)}
                  />
                  <Input
                    type="number"
                    placeholder="Condition: HR >= (bpm)"
                    value={ruleHrGte}
                    onChange={(e) => setRuleHrGte(e.target.value)}
                  />
                  <Input
                    placeholder="Symptom keywords (comma-separated)"
                    value={ruleKeywords}
                    onChange={(e) => setRuleKeywords(e.target.value)}
                  />
                  <div className="flex items-center gap-2 sm:col-span-2">
                    <span className="text-xs text-muted-foreground">
                      Optional Expiry:
                    </span>
                    <Input
                      type="datetime-local"
                      className="w-56"
                      value={ruleExpiresAt}
                      onChange={(e) => setRuleExpiresAt(e.target.value)}
                    />
                    <label className="flex items-center gap-1.5 text-xs">
                      <input
                        type="checkbox"
                        checked={ruleUnvalidated}
                        onChange={(e) => setRuleUnvalidated(e.target.checked)}
                      />
                      Label as UNVALIDATED Demo
                    </label>
                  </div>
                  <Button
                    type="submit"
                    disabled={createRuleMutation.isPending}
                  >
                    <Plus className="h-4 w-4" />
                    Create Draft Rule
                  </Button>
                </form>
              </CardContent>
            </Card>
          ) : null}

          <Card>
            <CardHeader>
              <CardTitle>Clinic Clinical Rules & Versions</CardTitle>
              <CardDescription>
                Demonstration rules are clearly marked UNVALIDATED and blocked in production mode.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              {(rulesQuery.data ?? []).length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  No rules configured for this clinic. Evaluations will require mandatory manual clinician triage.
                </p>
              ) : (
                (rulesQuery.data ?? []).map((rule) => (
                  <div
                    key={rule.id}
                    className="space-y-2 rounded-lg border p-3"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-semibold">{rule.name}</span>
                        <Badge variant="outline">
                          {rule.code} v{rule.version}
                        </Badge>
                        <Badge variant={ruleStatusVariant(rule.status)}>
                          {rule.status}
                        </Badge>
                        <Badge
                          variant={priorityBadgeVariant(rule.target_acuity)}
                        >
                          {rule.target_acuity}
                        </Badge>
                        {rule.is_unvalidated ? (
                          <Badge variant="destructive">UNVALIDATED</Badge>
                        ) : null}
                      </div>
                      <span className="text-xs text-muted-foreground">
                        Source: {rule.clinical_source}
                      </span>
                    </div>

                    <div className="text-xs text-muted-foreground">
                      Criteria: <code>{JSON.stringify(rule.condition_json)}</code>{" "}
                      · Route: {rule.recommended_specialty}
                      {rule.expires_at
                        ? ` · Expires: ${new Date(
                            rule.expires_at
                          ).toLocaleDateString()}`
                        : ""}
                    </div>

                    {canAuthorRules ? (
                      <div className="flex flex-wrap items-center gap-2 pt-1">
                        {rule.status === "draft" ? (
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() =>
                              ruleLifecycleMutation.mutate({
                                type: "submit",
                                ruleId: rule.id,
                              })
                            }
                          >
                            Submit Medical Review
                          </Button>
                        ) : null}
                        {(rule.status === "draft" ||
                          rule.status === "medical_review") &&
                        isMedicalApprover ? (
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() =>
                              ruleLifecycleMutation.mutate({
                                type: "approve",
                                ruleId: rule.id,
                              })
                            }
                          >
                            <CheckCircle2 className="h-3.5 w-3.5" />
                            Approve
                          </Button>
                        ) : null}
                        {(rule.status === "approved" ||
                          rule.status === "retired") &&
                        isMedicalApprover ? (
                          <Button
                            size="sm"
                            onClick={() =>
                              ruleLifecycleMutation.mutate({
                                type: "activate",
                                ruleId: rule.id,
                              })
                            }
                          >
                            <ShieldCheck className="h-3.5 w-3.5" />
                            Activate
                          </Button>
                        ) : null}
                        {rule.status === "active" ? (
                          <>
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() =>
                                ruleLifecycleMutation.mutate({
                                  type: "retire",
                                  ruleId: rule.id,
                                })
                              }
                            >
                              Retire
                            </Button>
                            {isMedicalApprover ? (
                              <div className="flex items-center gap-1.5">
                                <Input
                                  className="h-8 w-44 text-xs"
                                  placeholder="Rollback reason..."
                                  value={rollbackReasonById[rule.id] ?? ""}
                                  onChange={(e) =>
                                    setRollbackReasonById((prev) => ({
                                      ...prev,
                                      [rule.id]: e.target.value,
                                    }))
                                  }
                                />
                                <Button
                                  size="sm"
                                  variant="destructive"
                                  onClick={() =>
                                    ruleLifecycleMutation.mutate({
                                      type: "rollback",
                                      ruleId: rule.id,
                                      reason:
                                        rollbackReasonById[rule.id] ??
                                        "Clinical safety rollback",
                                    })
                                  }
                                >
                                  <RotateCcw className="h-3.5 w-3.5" />
                                  Rollback
                                </Button>
                              </div>
                            ) : null}
                          </>
                        ) : null}
                      </div>
                    ) : null}
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
