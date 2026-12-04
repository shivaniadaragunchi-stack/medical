import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AuthProvider } from "@/context/AuthContext";
import { api, SESSION_STORAGE_KEY } from "@/lib/api";
import { TriagePage } from "@/pages/TriagePage";

function seedLocalSession(role: "doctor" | "clinic_admin" | "patient") {
  localStorage.setItem(
    SESSION_STORAGE_KEY,
    JSON.stringify({
      access_token: "test-token",
      refresh_token: "test-refresh",
      token_type: "bearer",
      expires_in: 900,
      expires_at: new Date(Date.now() + 900_000).toISOString(),
      user: {
        id: 10,
        clinic_id: 1,
        email: `${role}@clinic.org`,
        full_name: `${role} Test`,
        role,
        specialty: role === "doctor" ? "General Practice" : null,
        is_active: true,
        created_at: new Date().toISOString(),
      },
      clinic: {
        id: 1,
        name: "Northside Care Clinic",
        slug: "northside-clinic",
        contact_email: "admin@northside.org",
        is_active: true,
        created_at: new Date().toISOString(),
      },
      permissions:
        role === "patient"
          ? ["patients:read", "triage:read", "triage:write"]
          : [
              "patients:read",
              "triage:read",
              "triage:write",
              "triage:assign",
            ],
    })
  );
}

function renderTriagePage() {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={qc}>
      <AuthProvider>
        <MemoryRouter>
          <TriagePage />
        </MemoryRouter>
      </AuthProvider>
    </QueryClientProvider>
  );
}

describe("TriagePage CDS Dashboard & Rule Governance", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
    vi.spyOn(api, "getMe").mockResolvedValue({
      user: JSON.parse(localStorage.getItem(SESSION_STORAGE_KEY) || "{}").user,
      clinic: JSON.parse(localStorage.getItem(SESSION_STORAGE_KEY) || "{}")
        .clinic,
      permissions: JSON.parse(
        localStorage.getItem(SESSION_STORAGE_KEY) || "{}"
      ).permissions,
    });
  });

  it("displays triggered UNVALIDATED rule details, missing data flags, and emergency instructions", async () => {
    seedLocalSession("doctor");
    vi.spyOn(api, "getMe").mockResolvedValue({
      user: JSON.parse(localStorage.getItem(SESSION_STORAGE_KEY)!).user,
      clinic: JSON.parse(localStorage.getItem(SESSION_STORAGE_KEY)!).clinic,
      permissions: JSON.parse(localStorage.getItem(SESSION_STORAGE_KEY)!)
        .permissions,
    });
    vi.spyOn(api, "listPatients").mockResolvedValue([
      {
        id: 1,
        clinic_id: 1,
        mrn: "NS-1001",
        full_name: "Jordan Taylor",
        date_of_birth: "1984-06-14",
        sex: "female",
        phone: null,
        email: null,
        address: null,
        emergency_contact_name: null,
        emergency_contact_phone: null,
        emergency_contact_relation: null,
        blood_group: "A+",
        allergies: [],
        existing_conditions: [],
        current_medications: [],
        consent_given: true,
        portal_user_id: null,
        created_at: new Date().toISOString(),
        updated_at: new Date().toISOString(),
      },
    ]);
    vi.spyOn(api, "listCdsRules").mockResolvedValue([
      {
        id: 1,
        clinic_id: 1,
        code: "DEMO_HYPOXEMIA_ALERT",
        version: 1,
        parent_rule_id: null,
        name: "Hypoxemia Threshold Alert (Demo)",
        description: null,
        clinical_source: "UNVALIDATED DEMONSTRATION RULE",
        is_unvalidated: true,
        status: "active",
        condition_json: { spo2_lt: 90 },
        priority_delta: 45,
        target_acuity: "CRITICAL",
        recommended_specialty: "Pulmonology",
        is_active: true,
        approved_at: null,
        activated_at: null,
        expires_at: null,
        rollback_reason: null,
        created_at: new Date().toISOString(),
      },
    ]);
    vi.spyOn(api, "listCdsAssessments").mockResolvedValue([
      {
        id: 9,
        clinic_id: 1,
        patient_id: 1,
        patient_case_id: 5,
        assessed_by_id: 10,
        matched_rule_ids: [1],
        triggered_rules_detail: [
          {
            rule_code: "DEMO_HYPOXEMIA_ALERT",
            version: 1,
            rule_name: "Hypoxemia Threshold Alert (Demo)",
            clinical_source: "UNVALIDATED DEMONSTRATION RULE",
            is_unvalidated: true,
            target_priority: "CRITICAL",
            recommended_specialty: "Pulmonology",
            matched_criteria: ["SpO2 (88%) < 90%"],
          },
        ],
        suggested_priority: "CRITICAL",
        final_priority: "CRITICAL",
        review_status: "pending_review",
        requires_manual_triage: true,
        has_critical_alert: true,
        missing_data_flags: ["Missing respiratory rate"],
        data_reliability_warnings: [],
        clinician_observations: null,
        emergency_instructions:
          "POTENTIALLY DANGEROUS CLINICAL INDICATORS DETECTED: Seek immediate in-person emergency medical evaluation.",
        acuity_level: "emergency",
        priority_score: 90,
        recommended_specialty: "Pulmonology",
        red_flags: [],
        routing_rationale: "Suggested CRITICAL review priority.",
        decision_support_disclaimer: "Clinical Decision Support only.",
        created_at: new Date().toISOString(),
        decisions: [],
      },
    ]);

    renderTriagePage();

    await waitFor(() => {
      expect(
        screen.getByText(/Hypoxemia Threshold Alert \(Demo\)/i)
      ).toBeInTheDocument();
    });
    expect(screen.getByText("UNVALIDATED")).toBeInTheDocument();
    expect(screen.getByText("MANUAL TRIAGE REQUIRED")).toBeInTheDocument();
    expect(screen.getByText(/Missing respiratory rate/i)).toBeInTheDocument();
    expect(
      screen.getByText(/POTENTIALLY DANGEROUS CLINICAL INDICATORS DETECTED/i)
    ).toBeInTheDocument();
  });

  it("hides Approve/Activate rule buttons from CLINIC_ADMIN and shows them to DOCTOR", async () => {
    const draftRule = {
      id: 2,
      clinic_id: 1,
      code: "FEVER_RULE",
      version: 1,
      parent_rule_id: null,
      name: "High Fever Triage Rule",
      description: null,
      clinical_source: "Clinic SOP",
      is_unvalidated: false,
      status: "medical_review",
      condition_json: { temperature_c_gte: 39.5 },
      priority_delta: 30,
      target_acuity: "HIGH",
      recommended_specialty: "General Practice",
      is_active: false,
      approved_at: null,
      activated_at: null,
      expires_at: null,
      rollback_reason: null,
      created_at: new Date().toISOString(),
    };

    seedLocalSession("clinic_admin");
    vi.spyOn(api, "getMe").mockResolvedValue({
      user: JSON.parse(localStorage.getItem(SESSION_STORAGE_KEY)!).user,
      clinic: JSON.parse(localStorage.getItem(SESSION_STORAGE_KEY)!).clinic,
      permissions: JSON.parse(localStorage.getItem(SESSION_STORAGE_KEY)!)
        .permissions,
    });
    vi.spyOn(api, "listPatients").mockResolvedValue([]);
    vi.spyOn(api, "listCdsAssessments").mockResolvedValue([]);
    vi.spyOn(api, "listCdsRules").mockResolvedValue([draftRule]);

    const { unmount } = renderTriagePage();
    fireEvent.click(
      screen.getByRole("button", { name: /Clinical Rule Governance/i })
    );
    await waitFor(() => {
      expect(screen.getByText("High Fever Triage Rule")).toBeInTheDocument();
    });
    expect(
      screen.queryByRole("button", { name: /Approve/i })
    ).not.toBeInTheDocument();
    unmount();

    // Now render as DOCTOR -> Approve button is available
    seedLocalSession("doctor");
    vi.spyOn(api, "getMe").mockResolvedValue({
      user: JSON.parse(localStorage.getItem(SESSION_STORAGE_KEY)!).user,
      clinic: JSON.parse(localStorage.getItem(SESSION_STORAGE_KEY)!).clinic,
      permissions: JSON.parse(localStorage.getItem(SESSION_STORAGE_KEY)!)
        .permissions,
    });
    renderTriagePage();
    fireEvent.click(
      screen.getByRole("button", { name: /Clinical Rule Governance/i })
    );
    await waitFor(() => {
      expect(screen.getByRole("button", { name: /Approve/i })).toBeInTheDocument();
    });
  });
});
