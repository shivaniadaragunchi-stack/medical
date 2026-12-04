import { FormEvent, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertOctagon,
  AlertTriangle,
  CalendarClock,
  CheckCircle2,
  ClipboardList,
  GitBranch,
  Plus,
  RefreshCw,
  Search,
  Settings,
  ShieldAlert,
  UserCheck,
  UserMinus,
  Users,
  XCircle,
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
  type CaseAssignmentRecord,
  type SpecialistProfile,
} from "@/lib/api";

const DAY_NAMES = [
  "Monday",
  "Tuesday",
  "Wednesday",
  "Thursday",
  "Friday",
  "Saturday",
  "Sunday",
];

function priorityBadgeVariant(priority: string) {
  if (priority === "CRITICAL") return "destructive";
  if (priority === "HIGH") return "warning";
  if (priority === "MEDIUM") return "default";
  return "secondary";
}

function assignmentStatusVariant(status: string) {
  if (status === "accepted" || status === "completed") return "success";
  if (status === "escalated" || status === "rejected") return "destructive";
  if (status === "reassigned" || status === "unassigned") return "secondary";
  return "warning";
}

export function SpecialistsPage() {
  const { hasRole, hasPermission } = useAuth();
  const queryClient = useQueryClient();

  const isClinicAdmin = hasRole("clinic_admin");
  const isSpecialistOrDoc = hasRole("specialist", "doctor");
  const canRoute = hasPermission("triage:assign");

  const [activeTab, setActiveTab] = useState<
    "workbench" | "routing" | "directory"
  >(isSpecialistOrDoc && !isClinicAdmin ? "workbench" : "routing");

  // Shared error / status banner
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionSuccess, setActionSuccess] = useState<string | null>(null);

  // Workbench filters & forms
  const [myActiveOnly, setMyActiveOnly] = useState<boolean>(true);
  const [rejectReasons, setRejectReasons] = useState<Record<number, string>>({});
  const [slotDay, setSlotDay] = useState<number>(0);
  const [slotStart, setSlotStart] = useState("09:00");
  const [slotEnd, setSlotEnd] = useState("17:00");
  const [slotType, setSlotType] = useState<"regular" | "on_call">("regular");
  const [leaveStart, setLeaveStart] = useState("");
  const [leaveEnd, setLeaveEnd] = useState("");
  const [leaveReason, setLeaveReason] = useState("");

  // Routing workbench state
  const [selectedCaseId, setSelectedCaseId] = useState<string>("");
  const [manualNotes, setManualNotes] = useState("");
  const [showAllAssignments, setShowAllAssignments] = useState(false);
  const [reassignTargets, setReassignTargets] = useState<Record<number, string>>({});
  const [reassignReasons, setReassignReasons] = useState<Record<number, string>>({});
  const [unassignReasons, setUnassignReasons] = useState<Record<number, string>>({});

  // Directory & Admin policy state
  const [searchTerm, setSearchTerm] = useState("");
  const [availableOnly, setAvailableOnly] = useState(false);
  const [newSpecUserId, setNewSpecUserId] = useState("");
  const [newSpecialtyName, setNewSpecialtyName] = useState("Cardiology");
  const [newQualifications, setNewQualifications] = useState("");
  const [newExperience, setNewExperience] = useState("5");
  const [newCapabilities, setNewCapabilities] = useState("");
  const [newMaxActive, setNewMaxActive] = useState("10");

  // Queries
  const specialistsQuery = useQuery({
    queryKey: ["specialists", searchTerm, availableOnly],
    queryFn: () =>
      api.listSpecialists({
        q: searchTerm.trim() || undefined,
        available_only: availableOnly,
      }),
  });

  const mySpecialistQuery = useQuery({
    queryKey: ["specialist-me"],
    queryFn: () => api.getMySpecialistProfile(),
    enabled: isSpecialistOrDoc,
    retry: false,
  });

  const myAssignmentsQuery = useQuery({
    queryKey: ["assignments-my", myActiveOnly],
    queryFn: () =>
      api.listAssignments({ my_cases: true, active_only: myActiveOnly }),
    enabled: isSpecialistOrDoc,
  });

  const clinicAssignmentsQuery = useQuery({
    queryKey: ["assignments-clinic", showAllAssignments],
    queryFn: () =>
      api.listAssignments({ active_only: !showAllAssignments }),
    enabled: canRoute,
  });

  const routingCasesQuery = useQuery({
    queryKey: ["routing-cases"],
    queryFn: () => api.listRoutingCases(),
    enabled: canRoute,
  });

  const resolvedCaseId = useMemo(() => {
    if (selectedCaseId) return Number(selectedCaseId);
    if (routingCasesQuery.data && routingCasesQuery.data.length > 0) {
      return routingCasesQuery.data[0].id;
    }
    return null;
  }, [selectedCaseId, routingCasesQuery.data]);

  const recommendationsQuery = useQuery({
    queryKey: ["routing-recommendations", resolvedCaseId],
    queryFn: () => api.getRoutingRecommendations(resolvedCaseId as number),
    enabled: canRoute && resolvedCaseId !== null,
  });

  const routingPolicyQuery = useQuery({
    queryKey: ["routing-policy"],
    queryFn: () => api.getRoutingPolicy(),
  });

  const clinicUsersQuery = useQuery({
    queryKey: ["clinic-users-for-specialists"],
    queryFn: () => api.listClinicUsers(),
    enabled: isClinicAdmin,
  });

  const invalidateAll = () => {
    void queryClient.invalidateQueries({ queryKey: ["specialists"] });
    void queryClient.invalidateQueries({ queryKey: ["specialist-me"] });
    void queryClient.invalidateQueries({ queryKey: ["assignments-my"] });
    void queryClient.invalidateQueries({ queryKey: ["assignments-clinic"] });
    void queryClient.invalidateQueries({ queryKey: ["routing-cases"] });
    void queryClient.invalidateQueries({ queryKey: ["routing-recommendations"] });
    void queryClient.invalidateQueries({ queryKey: ["routing-policy"] });
  };

  const runAction = async (fn: () => Promise<unknown>, successMsg: string) => {
    setActionError(null);
    setActionSuccess(null);
    try {
      await fn();
      setActionSuccess(successMsg);
      invalidateAll();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Operation failed");
    }
  };

  // Mutations
  const routePolicyMutation = useMutation({
    mutationFn: (caseId: number) => api.routePatientCase(caseId),
    onSuccess: (res) => {
      setActionError(null);
      if (res.assignment_created) {
        setActionSuccess(
          `Case auto-assigned to ${res.assignment?.specialist_name ?? "specialist"} per clinic policy.`
        );
      } else {
        setActionSuccess(
          "Clinic policy requires human confirmation: select an eligible specialist below to confirm assignment."
        );
      }
      invalidateAll();
    },
    onError: (err) => {
      setActionError(err instanceof Error ? err.message : "Routing failed");
    },
  });

  const manualAssignMutation = useMutation({
    mutationFn: ({
      caseId,
      specialistId,
      notes,
    }: {
      caseId: number;
      specialistId: number;
      notes?: string;
    }) => api.manualAssignCase(caseId, { specialist_id: specialistId, notes }),
    onSuccess: (assignment) => {
      setActionError(null);
      setManualNotes("");
      setActionSuccess(
        `Assigned ${assignment.case_number ?? "case"} to ${assignment.specialist_name ?? "specialist"}.`
      );
      invalidateAll();
    },
    onError: (err) => {
      setActionError(err instanceof Error ? err.message : "Assignment failed");
    },
  });

  const policyMutation = useMutation({
    mutationFn: (payload: {
      auto_assign_enabled: boolean;
      allow_cross_clinic_routing: boolean;
      default_max_active_cases: number;
    }) => api.updateRoutingPolicy(payload),
    onSuccess: () => {
      setActionError(null);
      setActionSuccess("Clinic routing policy updated.");
      invalidateAll();
    },
    onError: (err) => {
      setActionError(
        err instanceof Error ? err.message : "Policy update failed"
      );
    },
  });

  const createSpecialistMutation = useMutation({
    mutationFn: (e: FormEvent) => {
      e.preventDefault();
      if (!newSpecUserId) {
        throw new Error("Select a clinic clinician user first.");
      }
      return api.createSpecialist({
        user_id: Number(newSpecUserId),
        specialty_name: newSpecialtyName.trim(),
        qualifications: newQualifications.trim() || undefined,
        years_experience: Number(newExperience) || 0,
        service_capabilities: newCapabilities
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        max_active_cases: Number(newMaxActive) || 10,
      });
    },
    onSuccess: () => {
      setActionError(null);
      setActionSuccess("Specialist profile created.");
      setNewQualifications("");
      setNewCapabilities("");
      invalidateAll();
    },
    onError: (err) => {
      setActionError(
        err instanceof Error ? err.message : "Could not create specialist"
      );
    },
  });

  const myProfile = mySpecialistQuery.data;
  const clinicSpecialists = specialistsQuery.data ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Specialists &amp; Intelligent Case Routing
          </h1>
          <p className="text-sm text-slate-600">
            Tenant-isolated specialist profiles, capacity-safe routing
            recommendations, policy controls, and priority assignment queues.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          {isSpecialistOrDoc && (
            <Button
              variant={activeTab === "workbench" ? "default" : "outline"}
              size="sm"
              onClick={() => setActiveTab("workbench")}
            >
              <ClipboardList className="mr-1.5 h-4 w-4" />
              My Specialist Queue
            </Button>
          )}
          {canRoute && (
            <Button
              variant={activeTab === "routing" ? "default" : "outline"}
              size="sm"
              onClick={() => setActiveTab("routing")}
            >
              <GitBranch className="mr-1.5 h-4 w-4" />
              Case Routing Engine
            </Button>
          )}
          <Button
            variant={activeTab === "directory" ? "default" : "outline"}
            size="sm"
            onClick={() => setActiveTab("directory")}
          >
            <Users className="mr-1.5 h-4 w-4" />
            Specialists &amp; Policy
          </Button>
        </div>
      </div>

      {actionError && (
        <div
          role="alert"
          className="flex items-center gap-2 rounded-md border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800"
        >
          <AlertTriangle className="h-4 w-4 shrink-0" />
          <span>{actionError}</span>
        </div>
      )}

      {actionSuccess && (
        <div className="flex items-center gap-2 rounded-md border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{actionSuccess}</span>
        </div>
      )}

      {/* TAB 1: SPECIALIST WORKBENCH */}
      {activeTab === "workbench" && isSpecialistOrDoc && (
        <div className="grid gap-6 lg:grid-cols-3">
          <div className="space-y-4 lg:col-span-2">
            <Card>
              <CardHeader className="flex flex-row items-center justify-between space-y-0">
                <div>
                  <CardTitle className="text-base">
                    Assigned Case Priority Queue
                  </CardTitle>
                  <CardDescription>
                    Sorted CRITICAL → LOW. Accepting, rejecting, escalating, or
                    completing updates active workload atomically.
                  </CardDescription>
                </div>
                <label className="flex items-center gap-2 text-xs text-slate-600">
                  <input
                    type="checkbox"
                    checked={myActiveOnly}
                    onChange={(e) => setMyActiveOnly(e.target.checked)}
                  />
                  Active only
                </label>
              </CardHeader>
              <CardContent className="space-y-3">
                {myAssignmentsQuery.isLoading && (
                  <p className="text-sm text-slate-500">
                    Loading assigned cases...
                  </p>
                )}
                {!myAssignmentsQuery.isLoading &&
                  (myAssignmentsQuery.data ?? []).length === 0 && (
                    <p className="rounded-md border border-dashed p-6 text-center text-sm text-slate-500">
                      No cases in your current filter.
                    </p>
                  )}

                {(myAssignmentsQuery.data ?? []).map(
                  (item: CaseAssignmentRecord) => (
                    <div
                      key={item.id}
                      className="space-y-3 rounded-lg border border-slate-200 bg-white p-4 shadow-sm"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-semibold text-slate-900">
                            {item.case_number ?? `Case #${item.patient_case_id}`}
                          </span>
                          <Badge
                            variant={priorityBadgeVariant(item.case_priority)}
                          >
                            {item.case_priority}
                          </Badge>
                          <Badge
                            variant={assignmentStatusVariant(item.status)}
                          >
                            {item.status}
                          </Badge>
                        </div>
                        <span className="text-xs text-slate-500">
                          Mode: {item.assignment_mode}
                        </span>
                      </div>

                      <p className="text-sm text-slate-700">
                        {item.chief_complaint ?? "Clinical case summary"}
                      </p>

                      {item.routing_explanation && (
                        <p className="rounded bg-slate-50 px-3 py-1.5 text-xs text-slate-600">
                          Routing rationale: {item.routing_explanation}
                        </p>
                      )}

                      {item.case_priority === "CRITICAL" && (
                        <div className="space-y-1 rounded-md border border-rose-300 bg-rose-50 p-3 text-xs text-rose-900">
                          <div className="flex items-center gap-1.5 font-semibold">
                            <AlertOctagon className="h-4 w-4" />
                            <span>CRITICAL PRIORITY SAFETY NOTICE</span>
                          </div>
                          {item.monitoring_warning && (
                            <p>{item.monitoring_warning}</p>
                          )}
                          {item.emergency_instructions && (
                            <p className="font-medium">
                              {item.emergency_instructions}
                            </p>
                          )}
                        </div>
                      )}

                      {item.is_active && (
                        <div className="space-y-2 border-t pt-3">
                          <div className="flex flex-wrap gap-2">
                            {item.status === "assigned" && (
                              <Button
                                size="sm"
                                onClick={() =>
                                  void runAction(
                                    () => api.acceptAssignment(item.id),
                                    "Assignment accepted."
                                  )
                                }
                              >
                                <CheckCircle2 className="mr-1 h-3.5 w-3.5" />
                                Accept Case
                              </Button>
                            )}
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() =>
                                void runAction(
                                  () => api.completeAssignment(item.id),
                                  "Case marked completed."
                                )
                              }
                            >
                              Complete Review
                            </Button>
                            <Button
                              size="sm"
                              variant="destructive"
                              onClick={() =>
                                void runAction(
                                  () =>
                                    api.escalateAssignment(item.id, {
                                      new_priority: "CRITICAL",
                                      reason:
                                        "Urgent clinician escalation for immediate safety evaluation",
                                    }),
                                  "Case escalated to CRITICAL."
                                )
                              }
                            >
                              <ShieldAlert className="mr-1 h-3.5 w-3.5" />
                              Escalate CRITICAL
                            </Button>
                          </div>

                          <div className="flex flex-col gap-2 sm:flex-row">
                            <Input
                              placeholder="Reason to reject (min 5 chars)..."
                              value={rejectReasons[item.id] ?? ""}
                              onChange={(e) =>
                                setRejectReasons((prev) => ({
                                  ...prev,
                                  [item.id]: e.target.value,
                                }))
                              }
                            />
                            <Button
                              size="sm"
                              variant="outline"
                              disabled={
                                (rejectReasons[item.id] ?? "").trim().length < 5
                              }
                              onClick={() =>
                                void runAction(
                                  () =>
                                    api.rejectAssignment(
                                      item.id,
                                      rejectReasons[item.id].trim()
                                    ),
                                  "Assignment rejected with reason and reopened."
                                )
                              }
                            >
                              <XCircle className="mr-1 h-3.5 w-3.5" />
                              Reject
                            </Button>
                          </div>
                        </div>
                      )}
                    </div>
                  )
                )}
              </CardContent>
            </Card>
          </div>

          <div className="space-y-4">
            <Card>
              <CardHeader>
                <CardTitle className="text-base">
                  My Workload &amp; Availability
                </CardTitle>
                <CardDescription>
                  Manage accepting status, schedule windows, and leave periods.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4 text-sm">
                {mySpecialistQuery.isLoading && (
                  <p className="text-slate-500">Loading specialist profile...</p>
                )}
                {myProfile && (
                  <>
                    <div className="space-y-1 rounded-md bg-slate-50 p-3">
                      <div className="flex items-center justify-between">
                        <span className="font-semibold">
                          {myProfile.specialty_name}
                        </span>
                        <Badge
                          variant={
                            myProfile.is_accepting_cases && !myProfile.on_leave_today
                              ? "success"
                              : "warning"
                          }
                        >
                          {myProfile.on_leave_today
                            ? "On Leave"
                            : myProfile.is_accepting_cases
                              ? "Accepting Cases"
                              : "Paused"}
                        </Badge>
                      </div>
                      <p className="text-xs text-slate-600">
                        Active workload: {myProfile.active_workload} /{" "}
                        {myProfile.max_active_cases}
                      </p>
                      <Button
                        size="sm"
                        variant="outline"
                        className="mt-2 w-full"
                        onClick={() =>
                          void runAction(
                            () =>
                              api.updateSpecialist(myProfile.id, {
                                is_accepting_cases: !myProfile.is_accepting_cases,
                              }),
                            "Acceptance status updated."
                          )
                        }
                      >
                        {myProfile.is_accepting_cases
                          ? "Pause New Assignments"
                          : "Resume Accepting Cases"}
                      </Button>
                    </div>

                    <div className="space-y-2 border-t pt-3">
                      <div className="flex items-center gap-1.5 font-medium">
                        <CalendarClock className="h-4 w-4 text-slate-600" />
                        <span>Availability Windows</span>
                      </div>
                      <ul className="space-y-1 text-xs text-slate-600">
                        {myProfile.availabilities.map((slot) => (
                          <li
                            key={slot.id}
                            className="flex items-center justify-between rounded border px-2 py-1"
                          >
                            <span>
                              {DAY_NAMES[slot.day_of_week]} {slot.start_time.slice(0, 5)}-
                              {slot.end_time.slice(0, 5)} ({slot.slot_type})
                            </span>
                            <button
                              type="button"
                              className="text-rose-600 hover:underline"
                              onClick={() =>
                                void runAction(
                                  () =>
                                    api.deleteSpecialistAvailability(
                                      myProfile.id,
                                      slot.id
                                    ),
                                  "Availability slot removed."
                                )
                              }
                            >
                              Remove
                            </button>
                          </li>
                        ))}
                      </ul>
                      <div className="grid grid-cols-2 gap-2">
                        <Select
                          value={String(slotDay)}
                          onChange={(e) => setSlotDay(Number(e.target.value))}
                        >
                          {DAY_NAMES.map((d, idx) => (
                            <option key={d} value={idx}>
                              {d}
                            </option>
                          ))}
                        </Select>
                        <Select
                          value={slotType}
                          onChange={(e) =>
                            setSlotType(e.target.value as "regular" | "on_call")
                          }
                        >
                          <option value="regular">Regular</option>
                          <option value="on_call">On Call</option>
                        </Select>
                        <Input
                          type="time"
                          value={slotStart}
                          onChange={(e) => setSlotStart(e.target.value)}
                        />
                        <Input
                          type="time"
                          value={slotEnd}
                          onChange={(e) => setSlotEnd(e.target.value)}
                        />
                      </div>
                      <Button
                        size="sm"
                        variant="outline"
                        className="w-full"
                        onClick={() =>
                          void runAction(
                            () =>
                              api.addSpecialistAvailability(myProfile.id, {
                                day_of_week: slotDay,
                                start_time: `${slotStart}:00`,
                                end_time: `${slotEnd}:00`,
                                slot_type: slotType,
                              }),
                            "Availability slot added."
                          )
                        }
                      >
                        <Plus className="mr-1 h-3.5 w-3.5" />
                        Add Window
                      </Button>
                    </div>

                    <div className="space-y-2 border-t pt-3">
                      <p className="font-medium">Leave Periods</p>
                      <ul className="space-y-1 text-xs text-slate-600">
                        {myProfile.leaves.map((lv) => (
                          <li
                            key={lv.id}
                            className="flex items-center justify-between rounded border px-2 py-1"
                          >
                            <span>
                              {lv.start_date} → {lv.end_date} ({lv.status})
                            </span>
                            {lv.status === "scheduled" && (
                              <button
                                type="button"
                                className="text-rose-600 hover:underline"
                                onClick={() =>
                                  void runAction(
                                    () =>
                                      api.cancelSpecialistLeave(
                                        myProfile.id,
                                        lv.id
                                      ),
                                    "Leave cancelled."
                                  )
                                }
                              >
                                Cancel
                              </button>
                            )}
                          </li>
                        ))}
                      </ul>
                      <div className="grid grid-cols-2 gap-2">
                        <Input
                          type="date"
                          value={leaveStart}
                          onChange={(e) => setLeaveStart(e.target.value)}
                        />
                        <Input
                          type="date"
                          value={leaveEnd}
                          onChange={(e) => setLeaveEnd(e.target.value)}
                        />
                      </div>
                      <Input
                        placeholder="Leave reason"
                        value={leaveReason}
                        onChange={(e) => setLeaveReason(e.target.value)}
                      />
                      <Button
                        size="sm"
                        variant="outline"
                        className="w-full"
                        disabled={!leaveStart || !leaveEnd || leaveReason.trim().length < 3}
                        onClick={() =>
                          void runAction(
                            () =>
                              api.addSpecialistLeave(myProfile.id, {
                                start_date: leaveStart,
                                end_date: leaveEnd,
                                reason: leaveReason.trim(),
                              }),
                            "Leave scheduled."
                          )
                        }
                      >
                        Schedule Leave
                      </Button>
                    </div>
                  </>
                )}
              </CardContent>
            </Card>
          </div>
        </div>
      )}

      {/* TAB 2: INTELLIGENT CASE ROUTING */}
      {activeTab === "routing" && canRoute && (
        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">
                Explainable Specialist Routing Workbench
              </CardTitle>
              <CardDescription>
                Evaluates specialty requirements, capabilities, schedule &amp;
                leave eligibility, active workload caps, and clinic policy.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
                <div className="flex-1 space-y-1">
                  <label
                    htmlFor="routing-case-select"
                    className="text-xs font-medium text-slate-700"
                  >
                    Select Patient Case
                  </label>
                  <Select
                    id="routing-case-select"
                    value={resolvedCaseId ? String(resolvedCaseId) : ""}
                    onChange={(e) => setSelectedCaseId(e.target.value)}
                  >
                    {(routingCasesQuery.data ?? []).map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.case_number} — {c.chief_complaint} ({c.status})
                      </option>
                    ))}
                  </Select>
                </div>
                {resolvedCaseId && (
                  <Button
                    disabled={routePolicyMutation.isPending}
                    onClick={() => routePolicyMutation.mutate(resolvedCaseId)}
                  >
                    <RefreshCw className="mr-1.5 h-4 w-4" />
                    {routingPolicyQuery.data?.auto_assign_enabled
                      ? "Auto-Route Per Policy"
                      : "Evaluate & Confirm Policy"}
                  </Button>
                )}
              </div>

              {recommendationsQuery.data && (
                <div className="space-y-4 border-t pt-4">
                  <div className="flex flex-wrap items-center gap-2 text-sm">
                    <span className="font-semibold">
                      {recommendationsQuery.data.case_number}
                    </span>
                    <Badge
                      variant={priorityBadgeVariant(
                        recommendationsQuery.data.case_priority
                      )}
                    >
                      {recommendationsQuery.data.case_priority}
                    </Badge>
                    <Badge variant="outline">
                      Recommended: {recommendationsQuery.data.recommended_specialty}
                    </Badge>
                    <Badge variant="secondary">
                      {recommendationsQuery.data.requires_human_confirmation
                        ? "Human confirmation required"
                        : "Auto-assign policy active"}
                    </Badge>
                  </div>

                  {recommendationsQuery.data.case_priority === "CRITICAL" && (
                    <div className="space-y-1 rounded-md border border-rose-300 bg-rose-50 p-3 text-xs text-rose-900">
                      <div className="flex items-center gap-1.5 font-semibold">
                        <AlertOctagon className="h-4 w-4" />
                        <span>CRITICAL TRIAGE ESCALATION NOTICE</span>
                      </div>
                      {recommendationsQuery.data.monitoring_warning && (
                        <p>{recommendationsQuery.data.monitoring_warning}</p>
                      )}
                      {recommendationsQuery.data.emergency_instructions && (
                        <p className="font-medium">
                          {recommendationsQuery.data.emergency_instructions}
                        </p>
                      )}
                    </div>
                  )}

                  <div className="grid gap-4 lg:grid-cols-2">
                    <div className="space-y-2">
                      <h3 className="text-sm font-semibold text-slate-900">
                        Eligible Specialists (
                        {recommendationsQuery.data.eligible_candidates.length})
                      </h3>
                      <Input
                        placeholder="Optional assignment confirmation notes..."
                        value={manualNotes}
                        onChange={(e) => setManualNotes(e.target.value)}
                      />
                      {recommendationsQuery.data.eligible_candidates.length ===
                        0 && (
                        <p className="rounded border border-dashed p-4 text-xs text-slate-500">
                          No eligible clinic specialists available right now.
                        </p>
                      )}
                      {recommendationsQuery.data.eligible_candidates.map(
                        (cand) => (
                          <div
                            key={cand.specialist_id}
                            className="space-y-2 rounded-md border border-emerald-200 bg-emerald-50/40 p-3"
                          >
                            <div className="flex items-center justify-between gap-2">
                              <div>
                                <p className="font-medium text-slate-900">
                                  {cand.full_name}
                                </p>
                                <p className="text-xs text-slate-600">
                                  {cand.specialty_name}{" "}
                                  {cand.qualifications
                                    ? `• ${cand.qualifications}`
                                    : ""}
                                </p>
                              </div>
                              <div className="text-right text-xs">
                                <Badge variant="success">
                                  Score {cand.score}
                                </Badge>
                                <p className="mt-1 text-slate-600">
                                  Workload: {cand.active_workload}/
                                  {cand.max_active_cases}
                                </p>
                              </div>
                            </div>
                            <p className="text-xs text-slate-700">
                              {cand.explanation}
                            </p>
                            {resolvedCaseId && (
                              <Button
                                size="sm"
                                disabled={manualAssignMutation.isPending}
                                onClick={() =>
                                  manualAssignMutation.mutate({
                                    caseId: resolvedCaseId,
                                    specialistId: cand.specialist_id,
                                    notes: manualNotes.trim() || undefined,
                                  })
                                }
                              >
                                <UserCheck className="mr-1 h-3.5 w-3.5" />
                                Confirm &amp; Assign
                              </Button>
                            )}
                          </div>
                        )
                      )}
                    </div>

                    <div className="space-y-2">
                      <h3 className="text-sm font-semibold text-slate-900">
                        Excluded Candidates (
                        {recommendationsQuery.data.excluded_candidates.length})
                      </h3>
                      {recommendationsQuery.data.excluded_candidates.length ===
                        0 && (
                        <p className="rounded border border-dashed p-4 text-xs text-slate-500">
                          No clinic specialists excluded.
                        </p>
                      )}
                      {recommendationsQuery.data.excluded_candidates.map(
                        (ex) => (
                          <div
                            key={ex.specialist_id}
                            className="rounded-md border border-slate-200 bg-slate-50 p-3 text-xs"
                          >
                            <p className="font-medium text-slate-900">
                              {ex.full_name} ({ex.specialty_name})
                            </p>
                            <ul className="mt-1 list-disc pl-4 text-rose-700">
                              {ex.reasons.map((r) => (
                                <li key={r}>{r}</li>
                              ))}
                            </ul>
                          </div>
                        )
                      )}
                    </div>
                  </div>
                </div>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0">
              <div>
                <CardTitle className="text-base">
                  Clinic Case Assignments &amp; History
                </CardTitle>
                <CardDescription>
                  Prevent duplicate active assignments; reassign, escalate, or
                  unassign with audit reasons.
                </CardDescription>
              </div>
              <label className="flex items-center gap-2 text-xs text-slate-600">
                <input
                  type="checkbox"
                  checked={showAllAssignments}
                  onChange={(e) => setShowAllAssignments(e.target.checked)}
                />
                Include historical records
              </label>
            </CardHeader>
            <CardContent className="space-y-3">
              {(clinicAssignmentsQuery.data ?? []).map((a) => (
                <div
                  key={a.id}
                  className="space-y-2 rounded-lg border border-slate-200 p-4"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-semibold">
                        {a.case_number ?? `Case #${a.patient_case_id}`}
                      </span>
                      <Badge variant={priorityBadgeVariant(a.case_priority)}>
                        {a.case_priority}
                      </Badge>
                      <Badge variant={assignmentStatusVariant(a.status)}>
                        {a.status}
                      </Badge>
                      <span className="text-xs text-slate-600">
                        Assigned to: {a.specialist_name} ({a.specialty_name})
                      </span>
                    </div>
                    <span className="text-xs text-slate-500">
                      {a.is_active ? "Active" : "Historical"}
                    </span>
                  </div>

                  {a.case_priority === "CRITICAL" && a.monitoring_warning && (
                    <p className="rounded border border-rose-200 bg-rose-50 px-3 py-1.5 text-xs text-rose-900">
                      {a.monitoring_warning}
                    </p>
                  )}

                  {a.rejection_reason && (
                    <p className="text-xs text-rose-700">
                      Rejection reason: {a.rejection_reason}
                    </p>
                  )}
                  {a.unassigned_reason && (
                    <p className="text-xs text-slate-600">
                      Unassigned reason: {a.unassigned_reason}
                    </p>
                  )}
                  {a.escalated_reason && (
                    <p className="text-xs text-amber-800">
                      Escalation reason: {a.escalated_reason}
                    </p>
                  )}

                  {a.is_active && (
                    <div className="grid gap-2 border-t pt-3 md:grid-cols-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <Select
                          value={reassignTargets[a.id] ?? ""}
                          onChange={(e) =>
                            setReassignTargets((p) => ({
                              ...p,
                              [a.id]: e.target.value,
                            }))
                          }
                        >
                          <option value="">Reassign to specialist...</option>
                          {clinicSpecialists
                            .filter((s) => s.id !== a.specialist_id)
                            .map((s) => (
                              <option key={s.id} value={s.id}>
                                {s.user_full_name} ({s.specialty_name}{" "}
                                {s.active_workload}/{s.max_active_cases})
                              </option>
                            ))}
                        </Select>
                        <Input
                          placeholder="Reassignment reason (min 5 chars)"
                          value={reassignReasons[a.id] ?? ""}
                          onChange={(e) =>
                            setReassignReasons((p) => ({
                              ...p,
                              [a.id]: e.target.value,
                            }))
                          }
                        />
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={
                            !reassignTargets[a.id] ||
                            (reassignReasons[a.id] ?? "").trim().length < 5
                          }
                          onClick={() =>
                            void runAction(
                              () =>
                                api.reassignAssignment(a.id, {
                                  new_specialist_id: Number(
                                    reassignTargets[a.id]
                                  ),
                                  reason: reassignReasons[a.id].trim(),
                                }),
                              "Case reassigned cleanly."
                            )
                          }
                        >
                          Reassign
                        </Button>
                      </div>

                      <div className="flex flex-wrap items-center gap-2">
                        <Input
                          placeholder="Unassign or escalate reason (min 5 chars)"
                          value={unassignReasons[a.id] ?? ""}
                          onChange={(e) =>
                            setUnassignReasons((p) => ({
                              ...p,
                              [a.id]: e.target.value,
                            }))
                          }
                        />
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={
                            (unassignReasons[a.id] ?? "").trim().length < 5
                          }
                          onClick={() =>
                            void runAction(
                              () =>
                                api.unassignAssignment(
                                  a.id,
                                  unassignReasons[a.id].trim()
                                ),
                              "Case unassigned."
                            )
                          }
                        >
                          <UserMinus className="mr-1 h-3.5 w-3.5" />
                          Unassign
                        </Button>
                        <Button
                          size="sm"
                          variant="destructive"
                          disabled={
                            (unassignReasons[a.id] ?? "").trim().length < 5
                          }
                          onClick={() =>
                            void runAction(
                              () =>
                                api.escalateAssignment(a.id, {
                                  new_priority: "CRITICAL",
                                  reason: unassignReasons[a.id].trim(),
                                }),
                              "Assignment escalated to CRITICAL."
                            )
                          }
                        >
                          Escalate
                        </Button>
                      </div>
                    </div>
                  )}
                </div>
              ))}
            </CardContent>
          </Card>
        </div>
      )}

      {/* TAB 3: SPECIALIST DIRECTORY & CLINIC POLICY */}
      {activeTab === "directory" && (
        <div className="space-y-6">
          {isClinicAdmin && routingPolicyQuery.data && (
            <div className="grid gap-6 lg:grid-cols-2">
              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2 text-base">
                    <Settings className="h-4 w-4" />
                    Clinic Routing Governance Policy
                  </CardTitle>
                  <CardDescription>
                    Auto-assignment only runs when explicitly enabled by a
                    Clinic Admin; otherwise human confirmation is required.
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-3 text-sm">
                  <label className="flex items-center justify-between rounded border p-3">
                    <span>Enable Automatic Top-Candidate Assignment</span>
                    <input
                      type="checkbox"
                      checked={routingPolicyQuery.data.auto_assign_enabled}
                      onChange={(e) =>
                        policyMutation.mutate({
                          auto_assign_enabled: e.target.checked,
                          allow_cross_clinic_routing:
                            routingPolicyQuery.data.allow_cross_clinic_routing,
                          default_max_active_cases:
                            routingPolicyQuery.data.default_max_active_cases,
                        })
                      }
                    />
                  </label>
                  <label className="flex items-center justify-between rounded border p-3">
                    <span>
                      Allow Cross-Clinic Routing (requires approved patient share)
                    </span>
                    <input
                      type="checkbox"
                      checked={routingPolicyQuery.data.allow_cross_clinic_routing}
                      onChange={(e) =>
                        policyMutation.mutate({
                          auto_assign_enabled:
                            routingPolicyQuery.data.auto_assign_enabled,
                          allow_cross_clinic_routing: e.target.checked,
                          default_max_active_cases:
                            routingPolicyQuery.data.default_max_active_cases,
                        })
                      }
                    />
                  </label>
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle className="text-base">
                    Create Specialist Profile
                  </CardTitle>
                  <CardDescription>
                    Attach specialty credentials, capabilities, and workload limits
                    to a clinic clinician.
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <form
                    className="grid gap-2 sm:grid-cols-2"
                    onSubmit={(e) => createSpecialistMutation.mutate(e)}
                  >
                    <Select
                      value={newSpecUserId}
                      onChange={(e) => setNewSpecUserId(e.target.value)}
                    >
                      <option value="">Select clinician user...</option>
                      {(clinicUsersQuery.data ?? [])
                        .filter(
                          (u) => u.role === "specialist" || u.role === "doctor"
                        )
                        .map((u) => (
                          <option key={u.id} value={u.id}>
                            {u.full_name} ({u.role})
                          </option>
                        ))}
                    </Select>
                    <Input
                      placeholder="Specialty (e.g. Cardiology)"
                      value={newSpecialtyName}
                      onChange={(e) => setNewSpecialtyName(e.target.value)}
                      required
                    />
                    <Input
                      placeholder="Qualifications (e.g. MD, FACC)"
                      value={newQualifications}
                      onChange={(e) => setNewQualifications(e.target.value)}
                    />
                    <Input
                      type="number"
                      min={0}
                      max={80}
                      placeholder="Years experience"
                      value={newExperience}
                      onChange={(e) => setNewExperience(e.target.value)}
                    />
                    <Input
                      placeholder="Capabilities (comma-separated)"
                      value={newCapabilities}
                      onChange={(e) => setNewCapabilities(e.target.value)}
                    />
                    <Input
                      type="number"
                      min={1}
                      max={100}
                      placeholder="Max active cases"
                      value={newMaxActive}
                      onChange={(e) => setNewMaxActive(e.target.value)}
                    />
                    <Button
                      type="submit"
                      className="sm:col-span-2"
                      disabled={createSpecialistMutation.isPending}
                    >
                      <Plus className="mr-1.5 h-4 w-4" />
                      Create Specialist Profile
                    </Button>
                  </form>
                </CardContent>
              </Card>
            </div>
          )}

          <Card>
            <CardHeader>
              <CardTitle className="text-base">
                Clinic Specialist Roster
              </CardTitle>
              <CardDescription>
                Search by name, specialty, qualifications, capabilities, or filter
                by real-time availability.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
                <div className="relative flex-1">
                  <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                  <Input
                    className="pl-9"
                    placeholder="Search specialty, clinician name, or capability..."
                    value={searchTerm}
                    onChange={(e) => setSearchTerm(e.target.value)}
                  />
                </div>
                <label className="flex items-center gap-2 text-sm text-slate-700">
                  <input
                    type="checkbox"
                    checked={availableOnly}
                    onChange={(e) => setAvailableOnly(e.target.checked)}
                  />
                  Available &amp; under capacity only
                </label>
              </div>

              <div className="grid gap-4 md:grid-cols-2">
                {clinicSpecialists.map((spec: SpecialistProfile) => (
                  <div
                    key={spec.id}
                    className="space-y-2 rounded-lg border border-slate-200 p-4"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <h4 className="font-semibold text-slate-900">
                          {spec.user_full_name}
                        </h4>
                        <p className="text-xs text-slate-600">
                          {spec.specialty_name} • {spec.years_experience} yrs exp
                          {spec.qualifications ? ` • ${spec.qualifications}` : ""}
                        </p>
                      </div>
                      <div className="flex gap-1">
                        <Badge
                          variant={spec.is_active ? "success" : "destructive"}
                        >
                          {spec.is_active ? "Active" : "Inactive"}
                        </Badge>
                        {spec.on_leave_today && (
                          <Badge variant="warning">On Leave</Badge>
                        )}
                      </div>
                    </div>

                    <div className="text-xs text-slate-600">
                      <p>
                        Workload: {spec.active_workload} /{" "}
                        {spec.max_active_cases} active cases
                      </p>
                      {spec.working_hours_summary && (
                        <p>Hours: {spec.working_hours_summary}</p>
                      )}
                      {spec.service_capabilities.length > 0 && (
                        <p>
                          Capabilities: {spec.service_capabilities.join(", ")}
                        </p>
                      )}
                      {spec.affiliations.length > 0 && (
                        <p>Affiliations: {spec.affiliations.join(", ")}</p>
                      )}
                    </div>

                    {isClinicAdmin && (
                      <div className="flex gap-2 border-t pt-2">
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() =>
                            void runAction(
                              () =>
                                api.updateSpecialist(spec.id, {
                                  is_active: !spec.is_active,
                                }),
                              `Specialist ${spec.is_active ? "deactivated" : "activated"}.`
                            )
                          }
                        >
                          {spec.is_active ? "Deactivate" : "Activate"}
                        </Button>
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() =>
                            void runAction(
                              () =>
                                api.updateSpecialist(spec.id, {
                                  is_accepting_cases: !spec.is_accepting_cases,
                                }),
                              `Case acceptance ${spec.is_accepting_cases ? "paused" : "resumed"}.`
                            )
                          }
                        >
                          {spec.is_accepting_cases
                            ? "Pause Cases"
                            : "Accept Cases"}
                        </Button>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
