const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api/v1";

export type UserRole =
  | "super_admin"
  | "clinic_admin"
  | "doctor"
  | "specialist"
  | "patient"
  | "triage_nurse";

export interface Clinic {
  id: number;
  name: string;
  slug: string;
  contact_email: string;
  is_active: boolean;
  created_at: string;
}

export interface User {
  id: number;
  clinic_id: number;
  email: string;
  full_name: string;
  role: UserRole;
  specialty: string | null;
  is_active: boolean;
  created_at: string;
}

export interface AuthSession {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  expires_at: string;
  user: User;
  clinic: Clinic;
  permissions: string[];
}

export interface ServiceHealth {
  status: string;
  detail?: string | null;
}

export interface HealthResponse {
  status: string;
  app: string;
  environment: string;
  services: Record<string, ServiceHealth>;
}

export interface Patient {
  id: number;
  clinic_id: number;
  mrn: string;
  full_name: string;
  date_of_birth: string;
  sex: string;
  phone: string | null;
  email: string | null;
  address: string | null;
  emergency_contact_name: string | null;
  emergency_contact_phone: string | null;
  emergency_contact_relation: string | null;
  blood_group: string | null;
  allergies: string[];
  existing_conditions: string[];
  current_medications: string[];
  consent_given: boolean;
  portal_user_id: number | null;
  created_at: string;
  updated_at: string;
}

export interface PaginatedPatientsResponse {
  items: Patient[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface PatientConsent {
  id: number;
  clinic_id: number;
  patient_id: number;
  consent_type: string;
  granted: boolean;
  granted_to_clinic_id: number | null;
  scope: string;
  granted_at: string;
  expires_at: string | null;
  revoked_at: string | null;
}

export interface MedicalHistoryItem {
  id: number;
  clinic_id: number;
  patient_id: number;
  category: string;
  summary: string;
  details: string | null;
  is_active: boolean;
  recorded_at: string;
}

export type PriorityLevel = "CRITICAL" | "HIGH" | "MEDIUM" | "LOW";

export interface TriageRule {
  id: number;
  clinic_id: number;
  code: string;
  version: number;
  parent_rule_id: number | null;
  name: string;
  description: string | null;
  clinical_source: string;
  is_unvalidated: boolean;
  status:
    | "draft"
    | "medical_review"
    | "approved"
    | "active"
    | "retired"
    | "rolled_back"
    | string;
  condition_json: Record<string, unknown>;
  priority_delta: number;
  target_acuity: PriorityLevel | string;
  recommended_specialty: string;
  is_active: boolean;
  approved_at: string | null;
  activated_at: string | null;
  expires_at: string | null;
  rollback_reason: string | null;
  created_at: string;
}

export interface TriggeredRuleDetail {
  rule_id?: number;
  rule_code: string;
  version: number;
  rule_name: string;
  clinical_source: string;
  is_unvalidated: boolean;
  target_priority: string;
  recommended_specialty: string;
  matched_criteria: string[];
}

export interface TriageDecision {
  id: number;
  clinic_id: number;
  assessment_id: number;
  reviewer_id: number;
  reviewer_role: string;
  action: "confirm" | "override" | "escalate" | string;
  previous_priority: string;
  new_priority: string;
  reason: string;
  acknowledged_critical_alert: boolean;
  created_at: string;
}

export interface TriageAssessment {
  id: number;
  clinic_id: number;
  patient_id: number;
  patient_case_id: number;
  assessed_by_id: number | null;
  matched_rule_ids: number[];
  triggered_rules_detail: TriggeredRuleDetail[];
  suggested_priority: PriorityLevel | string;
  final_priority: PriorityLevel | string;
  review_status: string;
  requires_manual_triage: boolean;
  has_critical_alert: boolean;
  missing_data_flags: string[];
  data_reliability_warnings: string[];
  clinician_observations: string | null;
  emergency_instructions: string | null;
  acuity_level: string;
  priority_score: number;
  recommended_specialty: string;
  red_flags: string[];
  routing_rationale: string;
  decision_support_disclaimer: string;
  created_at: string;
  decisions: TriageDecision[];
}

export interface TriageVitals {
  heart_rate?: number | null;
  bp_systolic?: number | null;
  bp_diastolic?: number | null;
  temperature_c?: number | null;
  spo2?: number | null;
}

export interface TriageCase {
  id: number;
  clinic_id: number;
  patient_id: number;
  created_by_id: number | null;
  assigned_specialist_id: number | null;
  chief_complaint: string;
  symptoms: string[];
  vitals: TriageVitals;
  pain_score: number;
  duration_hours: number;
  acuity_level: "emergency" | "urgent" | "semi_urgent" | "routine" | string;
  priority_score: number;
  recommended_specialty: string;
  red_flags: string[];
  routing_rationale: string;
  decision_support_disclaimer: string;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface DiagnosticDocument {
  id: number;
  clinic_id: number;
  patient_id: number;
  triage_case_id: number | null;
  patient_case_id: number | null;
  uploaded_by_id: number | null;
  uploaded_by_name: string | null;
  filename: string;
  content_type: string;
  size_bytes: number;
  category: string;
  sha256_checksum: string;
  scan_status: string;
  scanner_name: string;
  notes: string | null;
  created_at: string;
}

export interface VitalSign {
  id: number;
  clinic_id: number;
  patient_id: number;
  patient_case_id: number | null;
  recorded_by_id: number | null;
  source: "patient_reported" | "clinician_measured" | string;
  temperature_c: number | null;
  heart_rate: number | null;
  bp_systolic: number | null;
  bp_diastolic: number | null;
  respiratory_rate: number | null;
  spo2: number | null;
  blood_glucose_mg_dl: number | null;
  height_cm: number | null;
  weight_kg: number | null;
  bmi: number | null;
  abnormal_flags: string[];
  warning_disclaimer: string | null;
  notes: string | null;
  measured_at: string;
  recorded_at: string;
}

export interface VitalTrendsResponse {
  patient_id: number;
  total_readings: number;
  flagged_readings: number;
  latest: VitalSign | null;
  readings: VitalSign[];
}

export interface ConsultationMessage {
  id: number;
  clinic_id: number;
  consultation_id: number;
  sender_id: number | null;
  sender_role: string;
  body: string;
  is_internal_note: boolean;
  created_at: string;
}

export interface Consultation {
  id: number;
  clinic_id: number;
  patient_id: number;
  triage_case_id: number | null;
  specialist_id: number | null;
  subject: string;
  status: "pending_specialist" | "awaiting_patient" | "completed" | string;
  created_at: string;
  updated_at: string;
  messages: ConsultationMessage[];
}

export interface ForgotPasswordResponse {
  message: string;
  dev_reset_token?: string | null;
}

export const SESSION_STORAGE_KEY = "telemed_session_v1";

type SessionListener = (session: AuthSession | null) => void;
const sessionListeners = new Set<SessionListener>();
let activeRefreshPromise: Promise<AuthSession | null> | null = null;

export function subscribeSession(listener: SessionListener): () => void {
  sessionListeners.add(listener);
  return () => sessionListeners.delete(listener);
}

export function getStoredSession(): AuthSession | null {
  const raw = localStorage.getItem(SESSION_STORAGE_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as AuthSession;
  } catch {
    return null;
  }
}

export function persistSession(session: AuthSession | null): void {
  if (session) {
    localStorage.setItem(SESSION_STORAGE_KEY, JSON.stringify(session));
  } else {
    localStorage.removeItem(SESSION_STORAGE_KEY);
  }
  sessionListeners.forEach((cb) => cb(session));
}

function isTokenExpiringSoon(session: AuthSession): boolean {
  const expMs = Date.parse(session.expires_at);
  if (Number.isNaN(expMs)) return false;
  return expMs - Date.now() < 60_000;
}

export async function refreshActiveSession(): Promise<AuthSession | null> {
  if (activeRefreshPromise) return activeRefreshPromise;

  activeRefreshPromise = (async () => {
    const current = getStoredSession();
    if (!current?.refresh_token) {
      persistSession(null);
      return null;
    }
    try {
      const resp = await fetch(`${API_BASE_URL}/auth/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: current.refresh_token }),
      });
      if (!resp.ok) {
        persistSession(null);
        return null;
      }
      const next = (await resp.json()) as AuthSession;
      persistSession(next);
      return next;
    } catch {
      persistSession(null);
      return null;
    } finally {
      activeRefreshPromise = null;
    }
  })();

  return activeRefreshPromise;
}

function extractErrorMessage(parsed: unknown, fallback: string): string {
  if (!parsed || typeof parsed !== "object") return fallback;
  const detail = (parsed as { detail?: unknown }).detail;
  if (typeof detail === "string" && detail.trim()) {
    return detail;
  }
  if (Array.isArray(detail) && detail.length > 0) {
    const formatted = detail
      .map((item) => {
        if (typeof item === "string") return item;
        if (item && typeof item === "object") {
          const obj = item as { loc?: unknown[]; msg?: unknown };
          const locParts = Array.isArray(obj.loc)
            ? obj.loc.filter((p) => p !== "body").map((p) => String(p))
            : [];
          const field = locParts.length > 0 ? `${locParts.join(".")}: ` : "";
          const msg =
            typeof obj.msg === "string" ? obj.msg : JSON.stringify(item);
          return `${field}${msg}`;
        }
        return String(item);
      })
      .filter(Boolean)
      .join(" | ");
    if (formatted) return formatted;
  }
  if (detail && typeof detail === "object") {
    return JSON.stringify(detail);
  }
  return fallback;
}

async function request<T>(
  path: string,
  init?: RequestInit,
  options?: { auth?: boolean; skipRefresh?: boolean }
): Promise<T> {
  const useAuth = options?.auth !== false;
  let session = useAuth ? getStoredSession() : null;

  if (
    useAuth &&
    !options?.skipRefresh &&
    session?.refresh_token &&
    isTokenExpiringSoon(session)
  ) {
    session = await refreshActiveSession();
  }

  const buildHeaders = (activeSession: AuthSession | null): Headers => {
    const headers = new Headers(init?.headers);
    if (!(init?.body instanceof FormData) && !headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }
    if (useAuth && activeSession?.access_token) {
      headers.set("Authorization", `Bearer ${activeSession.access_token}`);
      headers.set("X-Clinic-Slug", activeSession.clinic.slug);
    }
    return headers;
  };

  let response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: buildHeaders(session),
  });

  if (
    response.status === 401 &&
    useAuth &&
    !options?.skipRefresh &&
    session?.refresh_token
  ) {
    const refreshed = await refreshActiveSession();
    if (refreshed) {
      response = await fetch(`${API_BASE_URL}${path}`, {
        ...init,
        headers: buildHeaders(refreshed),
      });
    }
  }

  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const parsed = (await response.json()) as unknown;
      message = extractErrorMessage(parsed, message);
    } catch {
      const text = await response.text();
      if (text) message = text;
    }
    if (response.status === 401 && useAuth && !options?.skipRefresh) {
      persistSession(null);
    }
    throw new Error(message);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

export interface SpecialistAvailability {
  id: number;
  clinic_id: number;
  specialist_id: number;
  day_of_week: number;
  start_time: string;
  end_time: string;
  timezone: string;
  slot_type: string;
  is_available: boolean;
}

export interface SpecialistLeave {
  id: number;
  clinic_id: number;
  specialist_id: number;
  start_date: string;
  end_date: string;
  reason: string;
  status: string;
  created_at: string;
}

export interface SpecialistProfile {
  id: number;
  clinic_id: number;
  user_id: number;
  user_full_name: string;
  user_email: string;
  specialty_id: number;
  specialty_name: string;
  specialty_code: string;
  license_number?: string | null;
  qualifications?: string | null;
  years_experience: number;
  affiliations: string[];
  service_capabilities: string[];
  working_hours_summary?: string | null;
  max_daily_cases: number;
  max_active_cases: number;
  active_workload: number;
  is_accepting_cases: boolean;
  is_active: boolean;
  on_leave_today: boolean;
  availabilities: SpecialistAvailability[];
  leaves: SpecialistLeave[];
}

export interface ClinicRoutingPolicy {
  clinic_id: number;
  auto_assign_enabled: boolean;
  allow_cross_clinic_routing: boolean;
  default_max_active_cases: number;
  updated_at: string;
}

export interface RoutingCandidate {
  specialist_id: number;
  user_id: number;
  clinic_id: number;
  full_name: string;
  specialty_name: string;
  qualifications?: string | null;
  years_experience: number;
  active_workload: number;
  max_active_cases: number;
  score: number;
  explanation: string;
  is_cross_clinic: boolean;
}

export interface ExcludedCandidate {
  specialist_id: number;
  full_name: string;
  specialty_name: string;
  reasons: string[];
}

export interface RoutingRecommendationResponse {
  patient_case_id: number;
  case_number: string;
  case_priority: string;
  recommended_specialty: string;
  auto_assign_enabled: boolean;
  requires_human_confirmation: boolean;
  emergency_instructions?: string | null;
  monitoring_warning?: string | null;
  eligible_candidates: RoutingCandidate[];
  excluded_candidates: ExcludedCandidate[];
}

export interface CaseAssignmentRecord {
  id: number;
  clinic_id: number;
  patient_case_id: number;
  case_number?: string | null;
  patient_id?: number | null;
  chief_complaint?: string | null;
  assessment_id?: number | null;
  specialist_id: number;
  specialist_name?: string | null;
  specialty_name?: string | null;
  assigned_by_id?: number | null;
  assignment_mode: string;
  case_priority: string;
  status: string;
  is_active: boolean;
  routing_explanation?: string | null;
  notes?: string | null;
  rejection_reason?: string | null;
  unassigned_reason?: string | null;
  escalated_reason?: string | null;
  emergency_instructions?: string | null;
  monitoring_warning?: string | null;
  assigned_at: string;
  updated_at: string;
  completed_at?: string | null;
}

export interface RouteCaseResponse {
  assignment_created: boolean;
  requires_human_confirmation: boolean;
  assignment?: CaseAssignmentRecord | null;
  recommendations: RoutingRecommendationResponse;
}

export interface PatientCaseSummary {
  id: number;
  clinic_id: number;
  patient_id: number;
  case_number: string;
  chief_complaint: string;
  status: string;
  created_at: string;
}

export const api = {
  getHealth: () => request<HealthResponse>("/health", undefined, { auth: false }),

  login: (payload: { clinic_slug: string; email: string; password: string }) =>
    request<AuthSession>(
      "/auth/login",
      { method: "POST", body: JSON.stringify(payload) },
      { auth: false }
    ),

  registerClinic: (payload: {
    clinic_name: string;
    clinic_slug: string;
    contact_email: string;
    admin_full_name: string;
    admin_email: string;
    admin_password: string;
  }) =>
    request<AuthSession>(
      "/auth/register-clinic",
      { method: "POST", body: JSON.stringify(payload) },
      { auth: false }
    ),

  registerPatientUser: (payload: {
    clinic_slug: string;
    full_name: string;
    email: string;
    password: string;
    date_of_birth: string;
    sex: string;
    phone?: string;
  }) =>
    request<AuthSession>(
      "/auth/register",
      { method: "POST", body: JSON.stringify(payload) },
      { auth: false }
    ),

  getMe: () =>
    request<{ user: User; clinic: Clinic; permissions: string[] }>("/auth/me"),

  logout: (payload?: { refresh_token?: string; all_sessions?: boolean }) =>
    request<void>(
      "/auth/logout",
      { method: "POST", body: JSON.stringify(payload ?? {}) },
      { skipRefresh: true }
    ),

  changePassword: (payload: {
    current_password: string;
    new_password: string;
  }) =>
    request<AuthSession>("/auth/change-password", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  forgotPassword: (payload: { clinic_slug: string; email: string }) =>
    request<ForgotPasswordResponse>(
      "/auth/forgot-password",
      { method: "POST", body: JSON.stringify(payload) },
      { auth: false }
    ),

  resetPassword: (payload: { token: string; new_password: string }) =>
    request<void>(
      "/auth/reset-password",
      { method: "POST", body: JSON.stringify(payload) },
      { auth: false }
    ),

  listClinicUsers: (role?: string) =>
    request<User[]>(
      role ? `/clinics/users?role=${encodeURIComponent(role)}` : "/clinics/users"
    ),

  createClinicUser: (payload: {
    email: string;
    full_name: string;
    password: string;
    role: UserRole;
    specialty?: string;
  }) =>
    request<User>("/clinics/users", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateClinicUserStatus: (userId: number, is_active: boolean) =>
    request<User>(`/clinics/users/${userId}/status`, {
      method: "PATCH",
      body: JSON.stringify({ is_active }),
    }),

  assignClinicUserRole: (
    userId: number,
    payload: { role: UserRole; specialty?: string }
  ) =>
    request<User>(`/clinics/users/${userId}/role`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  listPlatformClinics: () => request<Clinic[]>("/admin/clinics"),

  updatePlatformClinicStatus: (clinicId: number, is_active: boolean) =>
    request<Clinic>(`/admin/clinics/${clinicId}/status`, {
      method: "PATCH",
      body: JSON.stringify({ is_active }),
    }),

  listPlatformClinicUsers: (clinicId: number) =>
    request<User[]>(`/admin/clinics/${clinicId}/users`),

  createPlatformClinicUser: (
    clinicId: number,
    payload: {
      email: string;
      full_name: string;
      password: string;
      role: UserRole;
      specialty?: string;
    }
  ) =>
    request<User>(`/admin/clinics/${clinicId}/users`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updatePlatformUserStatus: (
    clinicId: number,
    userId: number,
    is_active: boolean
  ) =>
    request<User>(`/admin/clinics/${clinicId}/users/${userId}/status`, {
      method: "PATCH",
      body: JSON.stringify({ is_active }),
    }),

  assignPlatformUserRole: (
    clinicId: number,
    userId: number,
    payload: { role: UserRole; specialty?: string }
  ) =>
    request<User>(`/admin/clinics/${clinicId}/users/${userId}/role`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  listPatients: () => request<Patient[]>("/patients"),
  searchPatients: (params: {
    q?: string;
    sex?: string;
    blood_group?: string;
    consent_given?: string;
    page?: number;
    page_size?: number;
  }) => {
    const query = new URLSearchParams();
    if (params.q) query.set("q", params.q);
    if (params.sex) query.set("sex", params.sex);
    if (params.blood_group) query.set("blood_group", params.blood_group);
    if (params.consent_given === "true" || params.consent_given === "false") {
      query.set("consent_given", params.consent_given);
    }
    if (params.page) query.set("page", String(params.page));
    if (params.page_size) query.set("page_size", String(params.page_size));
    return request<PaginatedPatientsResponse>(
      `/patients/search?${query.toString()}`
    );
  },
  getPatient: (patientId: number) => request<Patient>(`/patients/${patientId}`),
  createPatient: (payload: {
    mrn?: string;
    full_name: string;
    date_of_birth: string;
    sex: string;
    phone?: string;
    email?: string;
    address?: string;
    emergency_contact_name?: string;
    emergency_contact_phone?: string;
    emergency_contact_relation?: string;
    blood_group?: string;
    allergies?: string[];
    existing_conditions?: string[];
    current_medications?: string[];
    consent_given: boolean;
  }) =>
    request<Patient>("/patients", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updatePatient: (
    patientId: number,
    payload: {
      full_name?: string;
      date_of_birth?: string;
      sex?: string;
      phone?: string;
      email?: string;
      address?: string;
      emergency_contact_name?: string;
      emergency_contact_phone?: string;
      emergency_contact_relation?: string;
      blood_group?: string;
      allergies?: string[];
      existing_conditions?: string[];
      current_medications?: string[];
      consent_given?: boolean;
    }
  ) =>
    request<Patient>(`/patients/${patientId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  updateMyPatientProfile: (payload: {
    phone?: string;
    email?: string;
    address?: string;
    emergency_contact_name?: string;
    emergency_contact_phone?: string;
    emergency_contact_relation?: string;
  }) =>
    request<Patient>("/patients/me", {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deletePatient: (patientId: number) =>
    request<void>(`/patients/${patientId}`, { method: "DELETE" }),
  listPatientConsents: (patientId: number) =>
    request<PatientConsent[]>(`/patients/${patientId}/consents`),
  recordPatientConsent: (
    patientId: number,
    payload: {
      consent_type: string;
      granted: boolean;
      scope: string;
      granted_to_clinic_id?: number;
    }
  ) =>
    request<PatientConsent>(`/patients/${patientId}/consents`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  revokePatientConsent: (patientId: number, consentId: number) =>
    request<PatientConsent>(
      `/patients/${patientId}/consents/${consentId}/revoke`,
      { method: "POST" }
    ),
  listMedicalHistories: (patientId: number) =>
    request<MedicalHistoryItem[]>(`/patients/${patientId}/histories`),
  addMedicalHistory: (
    patientId: number,
    payload: { category: string; summary: string; details?: string }
  ) =>
    request<MedicalHistoryItem>(`/patients/${patientId}/histories`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateMedicalHistory: (
    patientId: number,
    historyId: number,
    payload: { summary?: string; details?: string; is_active?: boolean }
  ) =>
    request<MedicalHistoryItem>(
      `/patients/${patientId}/histories/${historyId}`,
      {
        method: "PATCH",
        body: JSON.stringify(payload),
      }
    ),
  deleteMedicalHistory: (patientId: number, historyId: number) =>
    request<void>(`/patients/${patientId}/histories/${historyId}`, {
      method: "DELETE",
    }),

  listTriageCases: () => request<TriageCase[]>("/triage"),
  createTriageCase: (payload: {
    patient_id: number;
    chief_complaint: string;
    symptoms: string[];
    vitals: TriageVitals;
    pain_score: number;
    duration_hours: number;
    assigned_specialist_id?: number;
  }) =>
    request<TriageCase>("/triage", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateTriageCase: (
    caseId: number,
    payload: { status?: string; assigned_specialist_id?: number | null }
  ) =>
    request<TriageCase>(`/triage/${caseId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  listVitals: (params?: { patient_id?: number; source?: string }) => {
    const query = new URLSearchParams();
    if (params?.patient_id) query.set("patient_id", String(params.patient_id));
    if (params?.source) query.set("source", params.source);
    const qs = query.toString();
    return request<VitalSign[]>(qs ? `/vitals?${qs}` : "/vitals");
  },

  submitVitalSign: (payload: {
    patient_id: number;
    patient_case_id?: number;
    source: "patient_reported" | "clinician_measured";
    measured_at?: string;
    temperature?: number;
    temperature_unit?: "C" | "F";
    heart_rate?: number;
    bp_systolic?: number;
    bp_diastolic?: number;
    respiratory_rate?: number;
    spo2?: number;
    blood_glucose?: number;
    glucose_unit?: "mg_dl" | "mmol_l";
    height_cm?: number;
    weight_kg?: number;
    notes?: string;
  }) =>
    request<VitalSign>("/vitals", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  getPatientVitalTrends: (patientId: number) =>
    request<VitalTrendsResponse>(`/vitals/patient/${patientId}/trends`),

  listCdsRules: (status?: string) =>
    request<TriageRule[]>(
      status ? `/cds/rules?status=${encodeURIComponent(status)}` : "/cds/rules"
    ),
  createCdsRuleDraft: (payload: {
    code: string;
    name: string;
    description?: string;
    clinical_source: string;
    is_unvalidated: boolean;
    condition_json: Record<string, unknown>;
    priority_delta: number;
    target_acuity: PriorityLevel;
    recommended_specialty: string;
    expires_at?: string;
  }) =>
    request<TriageRule>("/cds/rules", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  submitCdsRuleReview: (ruleId: number) =>
    request<TriageRule>(`/cds/rules/${ruleId}/submit-review`, {
      method: "POST",
    }),
  approveCdsRule: (ruleId: number) =>
    request<TriageRule>(`/cds/rules/${ruleId}/approve`, {
      method: "POST",
    }),
  activateCdsRule: (ruleId: number) =>
    request<TriageRule>(`/cds/rules/${ruleId}/activate`, {
      method: "POST",
    }),
  retireCdsRule: (ruleId: number) =>
    request<TriageRule>(`/cds/rules/${ruleId}/retire`, {
      method: "POST",
    }),
  rollbackCdsRule: (ruleId: number, reason: string) =>
    request<TriageRule>(`/cds/rules/${ruleId}/rollback`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    }),
  listCdsAssessments: (params?: {
    priority?: string;
    review_status?: string;
    patient_id?: number;
  }) => {
    const query = new URLSearchParams();
    if (params?.priority) query.set("priority", params.priority);
    if (params?.review_status) query.set("review_status", params.review_status);
    if (params?.patient_id) query.set("patient_id", String(params.patient_id));
    const qs = query.toString();
    return request<TriageAssessment[]>(
      qs ? `/cds/assessments?${qs}` : "/cds/assessments"
    );
  },
  evaluateCdsTriage: (payload: {
    patient_id: number;
    chief_complaint: string;
    symptoms: string[];
    vitals?: TriageVitals;
    respiratory_rate?: number;
    blood_glucose_mg_dl?: number;
    clinician_observations?: string;
    pain_score: number;
    duration_hours: number;
  }) =>
    request<TriageAssessment>("/cds/evaluate", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  reviewCdsAssessment: (
    assessmentId: number,
    payload: {
      action: "confirm" | "override" | "escalate";
      new_priority?: PriorityLevel;
      reason: string;
      acknowledge_critical_alert: boolean;
    }
  ) =>
    request<TriageAssessment>(`/cds/assessments/${assessmentId}/review`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listDocuments: (patientId?: number) =>
    request<DiagnosticDocument[]>(
      patientId ? `/documents?patient_id=${patientId}` : "/documents"
    ),

  uploadDocument: (formData: FormData) =>
    request<DiagnosticDocument>("/documents/upload", {
      method: "POST",
      body: formData,
    }),

  fetchDocumentPreviewUrl: async (docId: number) => {
    let active = getStoredSession();
    if (active?.refresh_token && isTokenExpiringSoon(active)) {
      active = await refreshActiveSession();
    }
    const headers = new Headers();
    if (active?.access_token) {
      headers.set("Authorization", `Bearer ${active.access_token}`);
      headers.set("X-Clinic-Slug", active.clinic.slug);
    }
    const resp = await fetch(`${API_BASE_URL}/documents/${docId}/preview`, {
      headers,
    });
    if (!resp.ok) {
      let msg = `Failed to preview document (${resp.status})`;
      try {
        const parsed = (await resp.json()) as unknown;
        msg = extractErrorMessage(parsed, msg);
      } catch {
        // ignore
      }
      throw new Error(msg);
    }
    const blob = await resp.blob();
    return {
      blobUrl: URL.createObjectURL(blob),
      contentType: resp.headers.get("Content-Type") ?? blob.type,
    };
  },

  downloadDocumentBlob: async (docId: number, filename: string) => {
    let active = getStoredSession();
    if (active?.refresh_token && isTokenExpiringSoon(active)) {
      active = await refreshActiveSession();
    }
    const headers = new Headers();
    if (active?.access_token) {
      headers.set("Authorization", `Bearer ${active.access_token}`);
      headers.set("X-Clinic-Slug", active.clinic.slug);
    }
    const resp = await fetch(`${API_BASE_URL}/documents/${docId}/download`, {
      headers,
    });
    if (!resp.ok) {
      throw new Error(`Failed to download document (${resp.status})`);
    }
    const blob = await resp.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  },

  listConsultations: () => request<Consultation[]>("/consultations"),
  createConsultation: (payload: {
    patient_id: number;
    triage_case_id?: number;
    specialist_id?: number;
    subject: string;
    initial_message: string;
  }) =>
    request<Consultation>("/consultations", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  addConsultationMessage: (
    consultationId: number,
    payload: { body: string; is_internal_note: boolean }
  ) =>
    request<ConsultationMessage>(
      `/consultations/${consultationId}/messages`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      }
    ),

  updateConsultationStatus: (consultationId: number, status: string) =>
    request<Consultation>(`/consultations/${consultationId}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    }),

  listSpecialists: (params?: {
    q?: string;
    specialty_code?: string;
    is_active?: boolean;
    is_accepting_cases?: boolean;
    available_only?: boolean;
  }) => {
    const query = new URLSearchParams();
    if (params?.q) query.set("q", params.q);
    if (params?.specialty_code) query.set("specialty_code", params.specialty_code);
    if (params?.is_active !== undefined) query.set("is_active", String(params.is_active));
    if (params?.is_accepting_cases !== undefined) {
      query.set("is_accepting_cases", String(params.is_accepting_cases));
    }
    if (params?.available_only !== undefined) {
      query.set("available_only", String(params.available_only));
    }
    const qs = query.toString();
    return request<SpecialistProfile[]>(`/specialists${qs ? `?${qs}` : ""}`);
  },
  getMySpecialistProfile: () => request<SpecialistProfile>("/specialists/me"),
  createSpecialist: (payload: {
    user_id: number;
    specialty_name: string;
    license_number?: string;
    qualifications?: string;
    years_experience?: number;
    affiliations?: string[];
    service_capabilities?: string[];
    working_hours_summary?: string;
    max_daily_cases?: number;
    max_active_cases?: number;
    is_accepting_cases?: boolean;
    is_active?: boolean;
  }) =>
    request<SpecialistProfile>("/specialists", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateSpecialist: (
    specialistId: number,
    payload: Partial<{
      specialty_name: string;
      license_number: string;
      qualifications: string;
      years_experience: number;
      affiliations: string[];
      service_capabilities: string[];
      working_hours_summary: string;
      max_daily_cases: number;
      max_active_cases: number;
      is_accepting_cases: boolean;
      is_active: boolean;
    }>
  ) =>
    request<SpecialistProfile>(`/specialists/${specialistId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  addSpecialistAvailability: (
    specialistId: number,
    payload: {
      day_of_week: number;
      start_time: string;
      end_time: string;
      timezone?: string;
      slot_type?: "regular" | "on_call";
      is_available?: boolean;
    }
  ) =>
    request<SpecialistAvailability>(`/specialists/${specialistId}/availability`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  deleteSpecialistAvailability: (specialistId: number, slotId: number) =>
    request<void>(`/specialists/${specialistId}/availability/${slotId}`, {
      method: "DELETE",
    }),
  addSpecialistLeave: (
    specialistId: number,
    payload: { start_date: string; end_date: string; reason: string }
  ) =>
    request<SpecialistLeave>(`/specialists/${specialistId}/leaves`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  cancelSpecialistLeave: (specialistId: number, leaveId: number) =>
    request<SpecialistLeave>(`/specialists/${specialistId}/leaves/${leaveId}/cancel`, {
      method: "POST",
    }),
  getRoutingPolicy: () => request<ClinicRoutingPolicy>("/specialists/policy/routing"),
  updateRoutingPolicy: (payload: {
    auto_assign_enabled: boolean;
    allow_cross_clinic_routing: boolean;
    default_max_active_cases: number;
  }) =>
    request<ClinicRoutingPolicy>("/specialists/policy/routing", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  listRoutingCases: () => request<PatientCaseSummary[]>("/routing/cases"),
  getRoutingRecommendations: (patientCaseId: number) =>
    request<RoutingRecommendationResponse>(
      `/routing/cases/${patientCaseId}/recommendations`
    ),
  routePatientCase: (patientCaseId: number) =>
    request<RouteCaseResponse>(`/routing/cases/${patientCaseId}/route`, {
      method: "POST",
    }),
  manualAssignCase: (
    patientCaseId: number,
    payload: { specialist_id: number; notes?: string }
  ) =>
    request<CaseAssignmentRecord>(`/routing/cases/${patientCaseId}/assign`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listAssignments: (params?: {
    specialist_id?: number;
    my_cases?: boolean;
    status?: string;
    active_only?: boolean;
  }) => {
    const query = new URLSearchParams();
    if (params?.specialist_id !== undefined) {
      query.set("specialist_id", String(params.specialist_id));
    }
    if (params?.my_cases) query.set("my_cases", "true");
    if (params?.status) query.set("status", params.status);
    if (params?.active_only) query.set("active_only", "true");
    const qs = query.toString();
    return request<CaseAssignmentRecord[]>(`/routing/assignments${qs ? `?${qs}` : ""}`);
  },
  acceptAssignment: (assignmentId: number) =>
    request<CaseAssignmentRecord>(`/routing/assignments/${assignmentId}/accept`, {
      method: "POST",
    }),
  rejectAssignment: (assignmentId: number, reason: string) =>
    request<CaseAssignmentRecord>(`/routing/assignments/${assignmentId}/reject`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    }),
  reassignAssignment: (
    assignmentId: number,
    payload: { new_specialist_id: number; reason: string }
  ) =>
    request<CaseAssignmentRecord>(`/routing/assignments/${assignmentId}/reassign`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  escalateAssignment: (
    assignmentId: number,
    payload: {
      new_priority: "CRITICAL" | "HIGH" | "MEDIUM" | "LOW";
      target_specialist_id?: number;
      reason: string;
    }
  ) =>
    request<CaseAssignmentRecord>(`/routing/assignments/${assignmentId}/escalate`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  unassignAssignment: (assignmentId: number, reason: string) =>
    request<CaseAssignmentRecord>(`/routing/assignments/${assignmentId}/unassign`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    }),
  completeAssignment: (assignmentId: number) =>
    request<CaseAssignmentRecord>(`/routing/assignments/${assignmentId}/complete`, {
      method: "POST",
    }),
};
