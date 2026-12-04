import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  Building2,
  FileText,
  MessageSquare,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Stethoscope,
  Users,
} from "lucide-react";
import { Link } from "react-router-dom";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { useAuth } from "@/context/AuthContext";
import { api } from "@/lib/api";

export function DashboardPage() {
  const { session, hasPermission } = useAuth();
  const role = session?.user.role;
  const isSuperAdmin = role === "super_admin";

  const healthQuery = useQuery({
    queryKey: ["health"],
    queryFn: api.getHealth,
    refetchInterval: 20000,
  });

  const clinicsQuery = useQuery({
    queryKey: ["platform-clinics"],
    queryFn: api.listPlatformClinics,
    enabled: isSuperAdmin,
  });

  const patientsQuery = useQuery({
    queryKey: ["patients"],
    queryFn: api.listPatients,
    enabled: hasPermission("patients:read"),
  });

  const triageQuery = useQuery({
    queryKey: ["triage"],
    queryFn: api.listTriageCases,
    enabled: hasPermission("triage:read"),
  });

  const docsQuery = useQuery({
    queryKey: ["documents"],
    queryFn: () => api.listDocuments(),
    enabled: hasPermission("documents:read"),
  });

  const consultsQuery = useQuery({
    queryKey: ["consultations"],
    queryFn: api.listConsultations,
    enabled: hasPermission("consultations:read"),
  });

  const triageCases = triageQuery.data ?? [];
  const urgentCount = triageCases.filter(
    (c) => c.acuity_level === "emergency" || c.acuity_level === "urgent"
  ).length;
  const assignedToMeCount = triageCases.filter(
    (c) => c.assigned_specialist_id === session?.user.id
  ).length;

  const roleHeadline: Record<string, string> = {
    super_admin: "Platform Governance Dashboard (SUPER_ADMIN)",
    clinic_admin: `${session?.clinic.name} · Clinic Administration`,
    doctor: `${session?.clinic.name} · Doctor Clinical Workspace`,
    specialist: `${session?.clinic.name} · Specialist Consultation Queue`,
    patient: `${session?.clinic.name} · Patient Care Portal`,
    triage_nurse: `${session?.clinic.name} · Triage Operations`,
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">
            {role ? roleHeadline[role] ?? "Clinical Workspace" : "Workspace"}
          </h1>
          <p className="text-sm text-muted-foreground">
            Tenant: <code>{session?.clinic.slug}</code> · User:{" "}
            <span className="font-medium text-foreground">
              {session?.user.full_name}
            </span>{" "}
            (<span className="uppercase">{role}</span>)
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => {
              healthQuery.refetch();
              if (isSuperAdmin) clinicsQuery.refetch();
              if (hasPermission("triage:read")) triageQuery.refetch();
              if (hasPermission("consultations:read")) consultsQuery.refetch();
            }}
          >
            <RefreshCw className="h-4 w-4" />
            Refresh
          </Button>
          {isSuperAdmin ? (
            <Button asChild size="sm">
              <Link to="/platform-admin">Manage Clinics</Link>
            </Button>
          ) : null}
          {role === "clinic_admin" ? (
            <Button asChild size="sm">
              <Link to="/clinic-admin">Manage Staff & RBAC</Link>
            </Button>
          ) : null}
          {role === "doctor" || role === "triage_nurse" ? (
            <Button asChild size="sm">
              <Link to="/triage">New Triage Intake</Link>
            </Button>
          ) : null}
          {role === "specialist" ? (
            <Button asChild size="sm">
              <Link to="/consultations">Open Consultations</Link>
            </Button>
          ) : null}
          {role === "patient" ? (
            <Button asChild size="sm">
              <Link to="/triage">Submit Symptom Intake</Link>
            </Button>
          ) : null}
        </div>
      </div>

      {isSuperAdmin ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle className="text-sm font-medium">
                Registered Clinics
              </CardTitle>
              <Building2 className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">
                {(clinicsQuery.data ?? []).length}
              </div>
              <p className="text-xs text-muted-foreground">
                Active tenants:{" "}
                {(clinicsQuery.data ?? []).filter((c) => c.is_active).length}
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle className="text-sm font-medium">
                Tenant Privacy Boundary
              </CardTitle>
              <ShieldCheck className="h-4 w-4 text-emerald-600" />
            </CardHeader>
            <CardContent>
              <div className="text-lg font-semibold">PHI Isolated</div>
              <p className="text-xs text-muted-foreground">
                SUPER_ADMIN governs tenants & admins without clinical PHI access
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle className="text-sm font-medium">
                Session Security
              </CardTitle>
              <Activity className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <Button asChild variant="outline" size="sm">
                <Link to="/security">Security & Token Controls</Link>
              </Button>
            </CardContent>
          </Card>
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle className="text-sm font-medium">
                {role === "patient" ? "My Profile" : "Clinic Patients"}
              </CardTitle>
              <Users className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">
                {patientsQuery.data?.length ?? "—"}
              </div>
              <p className="text-xs text-muted-foreground">
                {role === "patient"
                  ? "Scoped to your account"
                  : "Strictly isolated to this clinic"}
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle className="text-sm font-medium">
                {role === "specialist" ? "Routed to Me" : "Triage Queue"}
              </CardTitle>
              <Stethoscope className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">
                {role === "specialist"
                  ? assignedToMeCount
                  : triageCases.length}
              </div>
              <p className="text-xs text-muted-foreground">
                {urgentCount} urgent / emergency priority
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle className="text-sm font-medium">
                Diagnostic Vault
              </CardTitle>
              <FileText className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">
                {docsQuery.data?.length ?? "—"}
              </div>
              <p className="text-xs text-muted-foreground">
                SHA-256 verified files
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle className="text-sm font-medium">
                Async Consults
              </CardTitle>
              <MessageSquare className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">
                {consultsQuery.data?.length ?? "—"}
              </div>
              <p className="text-xs text-muted-foreground">
                Specialist-routed threads
              </p>
            </CardContent>
          </Card>
        </div>
      )}

      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <div>
            <CardTitle className="flex items-center gap-2 text-base">
              <Activity className="h-4 w-4 text-primary" />
              Platform Health Status
            </CardTitle>
            <CardDescription>
              Live status from FastAPI <code>/health</code> (PostgreSQL, storage, Redis)
            </CardDescription>
          </div>
          {healthQuery.data ? (
            <Badge
              variant={healthQuery.data.status === "ok" ? "success" : "warning"}
            >
              {healthQuery.data.status.toUpperCase()}
            </Badge>
          ) : null}
        </CardHeader>
        <CardContent>
          <div className="grid gap-3 sm:grid-cols-3">
            {Object.entries(healthQuery.data?.services ?? {}).map(
              ([name, info]) => (
                <div
                  key={name}
                  className="flex items-center justify-between rounded-md border px-3 py-2"
                >
                  <div>
                    <div className="text-xs font-semibold uppercase">{name}</div>
                    {info.detail ? (
                      <div className="text-xs text-muted-foreground">
                        {info.detail}
                      </div>
                    ) : null}
                  </div>
                  <Badge
                    variant={
                      info.status === "ok"
                        ? "success"
                        : info.status === "degraded"
                          ? "warning"
                          : "destructive"
                    }
                  >
                    {info.status}
                  </Badge>
                </div>
              )
            )}
          </div>
        </CardContent>
      </Card>

      <Card className="border-amber-200 bg-amber-50/70">
        <CardContent className="flex items-start gap-3 py-4 text-sm text-amber-950">
          <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-amber-700" />
          <div>
            <strong>Clinical Decision-Support Boundary:</strong> Triage acuity
            scores, red-flag alerts, and specialist routing recommendations are
            non-diagnostic decision-support tools intended solely to prioritize
            queues. Licensed clinician review is always required.
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
