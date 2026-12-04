import { FormEvent, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { Building2, KeyRound, ShieldAlert, Stethoscope } from "lucide-react";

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
import { api } from "@/lib/api";

const IS_DEV = import.meta.env.DEV;

const DEV_DEMO_ACCOUNTS = [
  {
    label: "Northside · SUPER_ADMIN",
    clinic_slug: "northside-clinic",
    email: "superadmin@northside.example.org",
    role: "SUPER_ADMIN",
  },
  {
    label: "Northside · CLINIC_ADMIN",
    clinic_slug: "northside-clinic",
    email: "admin@northside.example.org",
    role: "CLINIC_ADMIN",
  },
  {
    label: "Northside · DOCTOR",
    clinic_slug: "northside-clinic",
    email: "doctor@northside.example.org",
    role: "DOCTOR",
  },
  {
    label: "Northside · SPECIALIST (Cardiology)",
    clinic_slug: "northside-clinic",
    email: "cardio@northside.example.org",
    role: "SPECIALIST",
  },
  {
    label: "Northside · PATIENT",
    clinic_slug: "northside-clinic",
    email: "patient@northside.example.org",
    role: "PATIENT",
  },
  {
    label: "Metro Heart · CLINIC_ADMIN",
    clinic_slug: "metro-heart",
    email: "admin@metroheart.example.org",
    role: "CLINIC_ADMIN",
  },
  {
    label: "Metro Heart · DOCTOR",
    clinic_slug: "metro-heart",
    email: "doctor@metroheart.example.org",
    role: "DOCTOR",
  },
  {
    label: "Metro Heart · SPECIALIST (Neurology)",
    clinic_slug: "metro-heart",
    email: "neuro@metroheart.example.org",
    role: "SPECIALIST",
  },
  {
    label: "Metro Heart · PATIENT",
    clinic_slug: "metro-heart",
    email: "patient@metroheart.example.org",
    role: "PATIENT",
  },
];

type AuthTab = "login" | "register_clinic" | "register_patient" | "forgot";

export function LoginPage() {
  const { setSession } = useAuth();
  const [tab, setTab] = useState<AuthTab>("login");
  const [demoClinicFilter, setDemoClinicFilter] = useState<
    "northside-clinic" | "metro-heart" | "all"
  >("northside-clinic");
  const [validationError, setValidationError] = useState<string | null>(null);
  const [infoBanner, setInfoBanner] = useState<string | null>(null);

  // Login state
  const [clinicSlug, setClinicSlug] = useState(
    IS_DEV ? "northside-clinic" : ""
  );
  const [email, setEmail] = useState(
    IS_DEV ? "doctor@northside.example.org" : ""
  );
  const [password, setPassword] = useState(IS_DEV ? "DemoPass123!" : "");

  // Register Clinic state
  const [regClinicName, setRegClinicName] = useState("");
  const [regSlug, setRegSlug] = useState("");
  const [regContactEmail, setRegContactEmail] = useState("");
  const [regAdminName, setRegAdminName] = useState("");
  const [regAdminEmail, setRegAdminEmail] = useState("");
  const [regAdminPassword, setRegAdminPassword] = useState("");

  // Register Patient in Clinic state
  const [patClinicSlug, setPatClinicSlug] = useState(
    IS_DEV ? "northside-clinic" : ""
  );
  const [patName, setPatName] = useState("");
  const [patEmail, setPatEmail] = useState("");
  const [patPassword, setPatPassword] = useState("");
  const [patDob, setPatDob] = useState("");
  const [patSex, setPatSex] = useState("unspecified");

  // Forgot & Reset Password state
  const [forgotSlug, setForgotSlug] = useState(
    IS_DEV ? "northside-clinic" : ""
  );
  const [forgotEmail, setForgotEmail] = useState("");
  const [resetToken, setResetToken] = useState("");
  const [resetNewPassword, setResetNewPassword] = useState("");

  const loginMutation = useMutation({
    mutationFn: api.login,
    onSuccess: (data) => setSession(data),
  });

  const registerClinicMutation = useMutation({
    mutationFn: api.registerClinic,
    onSuccess: (data) => setSession(data),
  });

  const registerPatientMutation = useMutation({
    mutationFn: api.registerPatientUser,
    onSuccess: (data) => setSession(data),
  });

  const forgotMutation = useMutation({
    mutationFn: api.forgotPassword,
    onSuccess: (res) => {
      setInfoBanner(res.message);
      if (res.dev_reset_token) {
        setResetToken(res.dev_reset_token);
      }
    },
  });

  const resetMutation = useMutation({
    mutationFn: api.resetPassword,
    onSuccess: () => {
      setInfoBanner("Password reset successful. Sign in with your new password.");
      setResetToken("");
      setResetNewPassword("");
      setTab("login");
    },
  });

  const switchTab = (next: AuthTab) => {
    setValidationError(null);
    setInfoBanner(null);
    setTab(next);
  };

  const handleLogin = (e: FormEvent) => {
    e.preventDefault();
    setValidationError(null);
    if (!clinicSlug.trim() || !email.trim() || !password) {
      setValidationError("Clinic slug, email, and password are required.");
      return;
    }
    loginMutation.mutate({
      clinic_slug: clinicSlug.trim().toLowerCase(),
      email: email.trim(),
      password,
    });
  };

  const handleRegisterClinic = (e: FormEvent) => {
    e.preventDefault();
    setValidationError(null);
    if (!/^[a-z0-9-]+$/.test(regSlug.trim())) {
      setValidationError(
        "Clinic slug must contain only lowercase letters, numbers, and hyphens."
      );
      return;
    }
    if (regAdminPassword.length < 8) {
      setValidationError("Admin password must be at least 8 characters.");
      return;
    }
    registerClinicMutation.mutate({
      clinic_name: regClinicName.trim(),
      clinic_slug: regSlug.trim().toLowerCase(),
      contact_email: regContactEmail.trim(),
      admin_full_name: regAdminName.trim(),
      admin_email: regAdminEmail.trim(),
      admin_password: regAdminPassword,
    });
  };

  const handleRegisterPatient = (e: FormEvent) => {
    e.preventDefault();
    setValidationError(null);
    if (patPassword.length < 8) {
      setValidationError("Password must be at least 8 characters.");
      return;
    }
    registerPatientMutation.mutate({
      clinic_slug: patClinicSlug.trim().toLowerCase(),
      full_name: patName.trim(),
      email: patEmail.trim(),
      password: patPassword,
      date_of_birth: patDob,
      sex: patSex,
    });
  };

  const handleForgot = (e: FormEvent) => {
    e.preventDefault();
    setValidationError(null);
    setInfoBanner(null);
    forgotMutation.mutate({
      clinic_slug: forgotSlug.trim().toLowerCase(),
      email: forgotEmail.trim(),
    });
  };

  const handleReset = (e: FormEvent) => {
    e.preventDefault();
    setValidationError(null);
    if (resetNewPassword.length < 8) {
      setValidationError("New password must be at least 8 characters.");
      return;
    }
    resetMutation.mutate({
      token: resetToken.trim(),
      new_password: resetNewPassword,
    });
  };

  const serverError =
    (tab === "login" && loginMutation.error) ||
    (tab === "register_clinic" && registerClinicMutation.error) ||
    (tab === "register_patient" && registerPatientMutation.error) ||
    (tab === "forgot" && (forgotMutation.error || resetMutation.error));

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-background px-4 py-10">
      <div className="mb-6 max-w-2xl text-center">
        <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-xl bg-primary/10 text-primary">
          <Stethoscope className="h-6 w-6" />
        </div>
        <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">
          Multi-Tenant Intelligent Telemedicine Triage & Secure Diagnostic Management Platform
        </h1>
        <p className="mt-2 text-sm text-muted-foreground">
          Role-based access control, strict clinic tenant isolation, rotating JWT sessions, and decision-support triage.
        </p>
      </div>

      <div className="grid w-full max-w-5xl gap-6 lg:grid-cols-5">
        <Card className="lg:col-span-3">
          <CardHeader className="space-y-3">
            <div className="flex flex-wrap gap-1.5 rounded-md border bg-muted/40 p-1 text-xs">
              {(
                [
                  ["login", "Sign In"],
                  ["register_patient", "Patient Signup"],
                  ["register_clinic", "New Clinic"],
                  ["forgot", "Forgot Password"],
                ] as const
              ).map(([id, label]) => (
                <button
                  key={id}
                  type="button"
                  onClick={() => switchTab(id)}
                  className={`flex-1 rounded px-2.5 py-1.5 font-medium transition-colors ${
                    tab === id
                      ? "bg-primary text-primary-foreground"
                      : "text-muted-foreground hover:text-foreground"
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>
            <div>
              <CardTitle>
                {tab === "login" && "Clinic Tenant Sign In"}
                {tab === "register_patient" && "Clinic Patient Registration"}
                {tab === "register_clinic" && "Register New Clinic Tenant"}
                {tab === "forgot" && "Password Recovery Workflow"}
              </CardTitle>
              <CardDescription>
                {tab === "login" &&
                  "Authenticate with your clinic slug and role-scoped credentials."}
                {tab === "register_patient" &&
                  "Register a patient portal account bound to a specific clinic tenant."}
                {tab === "register_clinic" &&
                  "Provision an isolated clinic workspace with an initial CLINIC_ADMIN."}
                {tab === "forgot" &&
                  "Request a time-limited reset token and set a new password."}
              </CardDescription>
            </div>
          </CardHeader>
          <CardContent>
            {validationError || serverError ? (
              <div className="mb-4 rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">
                {validationError ?? (serverError as Error).message}
              </div>
            ) : null}

            {infoBanner ? (
              <div className="mb-4 rounded-md border border-emerald-300 bg-emerald-50 px-3 py-2 text-sm text-emerald-900">
                {infoBanner}
              </div>
            ) : null}

            {tab === "login" ? (
              <form onSubmit={handleLogin} className="space-y-4">
                <div>
                  <label className="mb-1 block text-xs font-medium text-muted-foreground">
                    Clinic Slug (Tenant ID)
                  </label>
                  <Input
                    value={clinicSlug}
                    onChange={(e) => setClinicSlug(e.target.value)}
                    placeholder="northside-clinic"
                    required
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-muted-foreground">
                    Email
                  </label>
                  <Input
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    required
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-muted-foreground">
                    Password
                  </label>
                  <Input
                    type="password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    required
                  />
                </div>
                <Button
                  type="submit"
                  className="w-full"
                  disabled={loginMutation.isPending}
                >
                  {loginMutation.isPending
                    ? "Signing in..."
                    : "Sign In to Clinic"}
                </Button>
              </form>
            ) : null}

            {tab === "register_patient" ? (
              <form onSubmit={handleRegisterPatient} className="space-y-3">
                <Input
                  placeholder="Clinic Slug (e.g. northside-clinic)"
                  value={patClinicSlug}
                  onChange={(e) => setPatClinicSlug(e.target.value)}
                  required
                />
                <div className="grid gap-3 sm:grid-cols-2">
                  <Input
                    placeholder="Full Name"
                    value={patName}
                    onChange={(e) => setPatName(e.target.value)}
                    required
                  />
                  <Input
                    type="email"
                    placeholder="Email"
                    value={patEmail}
                    onChange={(e) => setPatEmail(e.target.value)}
                    required
                  />
                </div>
                <div className="grid gap-3 sm:grid-cols-2">
                  <Input
                    type="date"
                    value={patDob}
                    onChange={(e) => setPatDob(e.target.value)}
                    required
                  />
                  <Select
                    value={patSex}
                    onChange={(e) => setPatSex(e.target.value)}
                  >
                    <option value="unspecified">Sex: Unspecified</option>
                    <option value="female">Female</option>
                    <option value="male">Male</option>
                    <option value="other">Other</option>
                  </Select>
                </div>
                <Input
                  type="password"
                  placeholder="Password (min 8 chars)"
                  value={patPassword}
                  onChange={(e) => setPatPassword(e.target.value)}
                  minLength={8}
                  required
                />
                <Button
                  type="submit"
                  className="w-full"
                  disabled={registerPatientMutation.isPending}
                >
                  {registerPatientMutation.isPending
                    ? "Registering..."
                    : "Register Patient Account"}
                </Button>
              </form>
            ) : null}

            {tab === "register_clinic" ? (
              <form onSubmit={handleRegisterClinic} className="space-y-3">
                <div className="grid gap-3 sm:grid-cols-2">
                  <Input
                    placeholder="Clinic Name"
                    value={regClinicName}
                    onChange={(e) => setRegClinicName(e.target.value)}
                    required
                  />
                  <Input
                    placeholder="clinic-slug (lowercase)"
                    value={regSlug}
                    onChange={(e) => setRegSlug(e.target.value)}
                    required
                  />
                </div>
                <Input
                  type="email"
                  placeholder="Clinic Contact Email"
                  value={regContactEmail}
                  onChange={(e) => setRegContactEmail(e.target.value)}
                  required
                />
                <div className="grid gap-3 sm:grid-cols-2">
                  <Input
                    placeholder="Admin Full Name"
                    value={regAdminName}
                    onChange={(e) => setRegAdminName(e.target.value)}
                    required
                  />
                  <Input
                    type="email"
                    placeholder="Admin Email"
                    value={regAdminEmail}
                    onChange={(e) => setRegAdminEmail(e.target.value)}
                    required
                  />
                </div>
                <Input
                  type="password"
                  placeholder="Admin Password (min 8 chars)"
                  value={regAdminPassword}
                  onChange={(e) => setRegAdminPassword(e.target.value)}
                  minLength={8}
                  required
                />
                <Button
                  type="submit"
                  className="w-full"
                  disabled={registerClinicMutation.isPending}
                >
                  {registerClinicMutation.isPending
                    ? "Provisioning Clinic..."
                    : "Create Clinic Workspace"}
                </Button>
              </form>
            ) : null}

            {tab === "forgot" ? (
              <div className="space-y-6">
                <form onSubmit={handleForgot} className="space-y-3">
                  <Input
                    placeholder="Clinic Slug"
                    value={forgotSlug}
                    onChange={(e) => setForgotSlug(e.target.value)}
                    required
                  />
                  <Input
                    type="email"
                    placeholder="Account Email"
                    value={forgotEmail}
                    onChange={(e) => setForgotEmail(e.target.value)}
                    required
                  />
                  <Button
                    type="submit"
                    variant="outline"
                    className="w-full"
                    disabled={forgotMutation.isPending}
                  >
                    <KeyRound className="h-4 w-4" />
                    {forgotMutation.isPending
                      ? "Issuing Token..."
                      : "Request Password Reset Token"}
                  </Button>
                </form>

                <form
                  onSubmit={handleReset}
                  className="space-y-3 border-t pt-4"
                >
                  <p className="text-xs font-medium text-muted-foreground">
                    Step 2: Apply Reset Token
                  </p>
                  <Input
                    placeholder="Reset Token"
                    value={resetToken}
                    onChange={(e) => setResetToken(e.target.value)}
                    required
                  />
                  <Input
                    type="password"
                    placeholder="New Password (min 8 chars)"
                    value={resetNewPassword}
                    onChange={(e) => setResetNewPassword(e.target.value)}
                    minLength={8}
                    required
                  />
                  <Button
                    type="submit"
                    className="w-full"
                    disabled={resetMutation.isPending}
                  >
                    {resetMutation.isPending
                      ? "Resetting Password..."
                      : "Confirm Password Reset"}
                  </Button>
                </form>
              </div>
            ) : null}
          </CardContent>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Building2 className="h-4 w-4 text-primary" />
              {IS_DEV ? "Dev-Only Demo Accounts" : "Multi-Tenant Security"}
            </CardTitle>
            <CardDescription>
              {IS_DEV
                ? "Seeded in development mode only across two clinics and all 5 roles (password: DemoPass123!)."
                : "Sign in with your clinic administrator-issued credentials."}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {IS_DEV ? (
              <div className="space-y-2.5">
                <div className="flex gap-1 rounded-md border bg-muted/40 p-1 text-xs">
                  {(
                    [
                      ["northside-clinic", "Northside (5)"],
                      ["metro-heart", "Metro Heart (4)"],
                      ["all", "All (9)"],
                    ] as const
                  ).map(([filterId, filterLabel]) => (
                    <button
                      key={filterId}
                      type="button"
                      onClick={() => setDemoClinicFilter(filterId)}
                      className={`flex-1 rounded px-2 py-1 font-medium transition-colors ${
                        demoClinicFilter === filterId
                          ? "bg-background text-foreground shadow-sm"
                          : "text-muted-foreground hover:text-foreground"
                      }`}
                    >
                      {filterLabel}
                    </button>
                  ))}
                </div>
                <div className="space-y-1.5">
                  {DEV_DEMO_ACCOUNTS.filter(
                    (acct) =>
                      demoClinicFilter === "all" ||
                      acct.clinic_slug === demoClinicFilter
                  ).map((acct) => {
                    const isSelected =
                      clinicSlug === acct.clinic_slug && email === acct.email;
                    return (
                      <button
                        key={`${acct.clinic_slug}-${acct.email}`}
                        type="button"
                        onClick={() => {
                          switchTab("login");
                          setClinicSlug(acct.clinic_slug);
                          setEmail(acct.email);
                          setPassword("DemoPass123!");
                        }}
                        className={`flex w-full items-center justify-between rounded-md border px-2.5 py-2 text-left text-xs transition-colors hover:bg-accent ${
                          isSelected
                            ? "border-primary bg-primary/5 ring-1 ring-primary/20"
                            : ""
                        }`}
                      >
                        <div className="min-w-0 pr-2">
                          <div className="truncate font-medium">
                            {acct.label}
                          </div>
                          <div className="truncate text-muted-foreground">
                            {acct.email}
                          </div>
                        </div>
                        <Badge variant="secondary" className="shrink-0">
                          {acct.role}
                        </Badge>
                      </button>
                    );
                  })}
                </div>
              </div>
            ) : null}

            <div className="flex items-start gap-2 rounded-md border border-amber-200 bg-amber-50 p-2.5 text-xs text-amber-900">
              <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
              <span>
                Decision-support triage & routing only. This platform never performs clinical diagnosis.
              </span>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
