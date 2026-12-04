import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AuthProvider } from "@/context/AuthContext";
import { api, SESSION_STORAGE_KEY } from "@/lib/api";
import { SpecialistsPage } from "@/pages/SpecialistsPage";

function seedLocalSession(role: "doctor" | "clinic_admin" | "specialist") {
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
        specialty: role === "specialist" ? "Cardiology" : null,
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
        role === "specialist"
          ? ["patients:read", "triage:read"]
          : [
              "patients:read",
              "triage:read",
              "triage:write",
              "triage:assign",
              "users:read",
              "users:manage",
            ],
    })
  );
}

function renderSpecialistsPage() {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={qc}>
      <AuthProvider>
        <MemoryRouter>
          <SpecialistsPage />
        </MemoryRouter>
      </AuthProvider>
    </QueryClientProvider>
  );
}

describe("SpecialistsPage Routing & Governance", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it("renders explainable routing candidates, exclusions, and CRITICAL monitoring warnings", async () => {
    seedLocalSession("doctor");
    vi.spyOn(api, "getMe").mockResolvedValue({
      user: JSON.parse(localStorage.getItem(SESSION_STORAGE_KEY)!).user,
      clinic: JSON.parse(localStorage.getItem(SESSION_STORAGE_KEY)!).clinic,
      permissions: JSON.parse(localStorage.getItem(SESSION_STORAGE_KEY)!)
        .permissions,
    });
    vi.spyOn(api, "listSpecialists").mockResolvedValue([]);
    vi.spyOn(api, "getMySpecialistProfile").mockRejectedValue(
      new Error("Not found")
    );
    vi.spyOn(api, "listAssignments").mockResolvedValue([]);
    vi.spyOn(api, "listRoutingCases").mockResolvedValue([
      {
        id: 101,
        clinic_id: 1,
        patient_id: 1,
        case_number: "CASE-101",
        chief_complaint: "Acute chest pain",
        status: "triaged",
        created_at: new Date().toISOString(),
      },
    ]);
    vi.spyOn(api, "getRoutingPolicy").mockResolvedValue({
      clinic_id: 1,
      auto_assign_enabled: false,
      allow_cross_clinic_routing: false,
      default_max_active_cases: 10,
      updated_at: new Date().toISOString(),
    });
    vi.spyOn(api, "getRoutingRecommendations").mockResolvedValue({
      patient_case_id: 101,
      case_number: "CASE-101",
      case_priority: "CRITICAL",
      recommended_specialty: "Cardiology",
      auto_assign_enabled: false,
      requires_human_confirmation: true,
      emergency_instructions:
        "Emergency warning: Advise immediate emergency services evaluation.",
      monitoring_warning:
        "Assignment to a specialist queue does NOT constitute real-time emergency monitoring.",
      eligible_candidates: [
        {
          specialist_id: 1,
          user_id: 21,
          clinic_id: 1,
          full_name: "Dr. Elena Brooks",
          specialty_name: "Cardiology",
          qualifications: "MD, FACC",
          years_experience: 12,
          active_workload: 1,
          max_active_cases: 5,
          score: 92.5,
          explanation: "Exact specialty match (Cardiology); Capacity 1/5 active cases",
          is_cross_clinic: false,
        },
      ],
      excluded_candidates: [
        {
          specialist_id: 2,
          full_name: "Dr. Marcus Bell",
          specialty_name: "Cardiology",
          reasons: ["Specialist is on an active leave period"],
        },
      ],
    });

    renderSpecialistsPage();

    fireEvent.click(
      await screen.findByRole("button", { name: /Case Routing Engine/i })
    );

    await waitFor(() => {
      expect(screen.getByText("Dr. Elena Brooks")).toBeInTheDocument();
      expect(
        screen.getByText(/Exact specialty match \(Cardiology\)/i)
      ).toBeInTheDocument();
      expect(
        screen.getByText(/Specialist is on an active leave period/i)
      ).toBeInTheDocument();
      expect(
        screen.getByText(/does NOT constitute real-time emergency monitoring/i)
      ).toBeInTheDocument();
    });
  });

  it("shows routing policy governance to clinic_admin and hides it from specialist", async () => {
    seedLocalSession("clinic_admin");
    vi.spyOn(api, "getMe").mockResolvedValue({
      user: JSON.parse(localStorage.getItem(SESSION_STORAGE_KEY)!).user,
      clinic: JSON.parse(localStorage.getItem(SESSION_STORAGE_KEY)!).clinic,
      permissions: JSON.parse(localStorage.getItem(SESSION_STORAGE_KEY)!)
        .permissions,
    });
    vi.spyOn(api, "listSpecialists").mockResolvedValue([]);
    vi.spyOn(api, "listAssignments").mockResolvedValue([]);
    vi.spyOn(api, "listRoutingCases").mockResolvedValue([]);
    vi.spyOn(api, "listClinicUsers").mockResolvedValue([]);
    vi.spyOn(api, "getRoutingPolicy").mockResolvedValue({
      clinic_id: 1,
      auto_assign_enabled: false,
      allow_cross_clinic_routing: false,
      default_max_active_cases: 10,
      updated_at: new Date().toISOString(),
    });

    const { unmount } = renderSpecialistsPage();

    fireEvent.click(
      await screen.findByRole("button", { name: /Specialists & Policy/i })
    );

    expect(
      await screen.findByText(/Clinic Routing Governance Policy/i)
    ).toBeInTheDocument();

    unmount();

    // Specialist should see My Specialist Queue and NOT Clinic Routing Governance Policy
    localStorage.clear();
    seedLocalSession("specialist");
    vi.spyOn(api, "getMe").mockResolvedValue({
      user: JSON.parse(localStorage.getItem(SESSION_STORAGE_KEY)!).user,
      clinic: JSON.parse(localStorage.getItem(SESSION_STORAGE_KEY)!).clinic,
      permissions: JSON.parse(localStorage.getItem(SESSION_STORAGE_KEY)!)
        .permissions,
    });
    vi.spyOn(api, "getMySpecialistProfile").mockResolvedValue({
      id: 1,
      clinic_id: 1,
      user_id: 10,
      user_full_name: "specialist Test",
      user_email: "specialist@clinic.org",
      specialty_id: 1,
      specialty_name: "Cardiology",
      specialty_code: "cardiology",
      qualifications: "MD, FACC",
      years_experience: 10,
      affiliations: [],
      service_capabilities: ["ECG Review"],
      max_daily_cases: 15,
      max_active_cases: 5,
      active_workload: 1,
      is_accepting_cases: true,
      is_active: true,
      on_leave_today: false,
      availabilities: [],
      leaves: [],
    });
    vi.spyOn(api, "listAssignments").mockResolvedValue([
      {
        id: 55,
        clinic_id: 1,
        patient_case_id: 101,
        case_number: "CASE-101",
        chief_complaint: "Severe palpitations",
        specialist_id: 1,
        specialist_name: "specialist Test",
        specialty_name: "Cardiology",
        assignment_mode: "manual",
        case_priority: "CRITICAL",
        status: "assigned",
        is_active: true,
        monitoring_warning:
          "Assignment to a specialist queue does NOT constitute real-time emergency monitoring.",
        emergency_instructions: "Seek emergency services immediately.",
        assigned_at: new Date().toISOString(),
        updated_at: new Date().toISOString(),
      },
    ]);

    renderSpecialistsPage();

    expect(
      await screen.findByText(/Assigned Case Priority Queue/i)
    ).toBeInTheDocument();
    expect(screen.getByText(/Accept Case/i)).toBeInTheDocument();
    expect(
      screen.queryByText(/Clinic Routing Governance Policy/i)
    ).not.toBeInTheDocument();
  });
});
