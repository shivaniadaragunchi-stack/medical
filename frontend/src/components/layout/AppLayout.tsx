import { useState } from "react";
import { Link, Outlet, useLocation } from "react-router-dom";
import {
  Activity,
  Building2,
  FileText,
  GitBranch,
  HeartPulse,
  KeyRound,
  LogOut,
  Menu,
  MessageSquare,
  ShieldCheck,
  Stethoscope,
  Users,
  X,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/context/AuthContext";
import { cn } from "@/lib/utils";

export function AppLayout() {
  const location = useLocation();
  const { session, logout, isLoggingOut, hasPermission, hasRole } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);

  const navItems = [
    { to: "/", label: "Overview", icon: Activity, show: true },
    {
      to: "/platform-admin",
      label: "Platform Tenants",
      icon: Building2,
      show: hasRole("super_admin"),
    },
    {
      to: "/triage",
      label: "Triage & Routing",
      icon: Stethoscope,
      show: hasPermission("triage:read"),
    },
    {
      to: "/specialists",
      label: "Specialists & Cases",
      icon: GitBranch,
      show: hasRole("clinic_admin", "doctor", "specialist", "triage_nurse"),
    },
    {
      to: "/vitals",
      label: "Vital Signs",
      icon: HeartPulse,
      show: hasPermission("triage:read"),
    },
    {
      to: "/patients",
      label: hasRole("patient") ? "My Record" : "Patients",
      icon: Users,
      show: hasPermission("patients:read"),
    },
    {
      to: "/documents",
      label: "Diagnostic Vault",
      icon: FileText,
      show: hasPermission("documents:read"),
    },
    {
      to: "/consultations",
      label: "Consultations",
      icon: MessageSquare,
      show: hasPermission("consultations:read"),
    },
    {
      to: "/clinic-admin",
      label: "Clinic & RBAC",
      icon: ShieldCheck,
      show: hasRole("clinic_admin"),
    },
    {
      to: "/security",
      label: "Account Security",
      icon: KeyRound,
      show: true,
    },
  ].filter((item) => item.show);

  return (
    <div className="min-h-screen bg-background">
      <header className="sticky top-0 z-30 border-b bg-card/95 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              className="rounded-md p-1.5 text-muted-foreground hover:bg-accent md:hidden"
              onClick={() => setMobileOpen((prev) => !prev)}
              aria-label="Toggle navigation"
            >
              {mobileOpen ? (
                <X className="h-5 w-5" />
              ) : (
                <Menu className="h-5 w-5" />
              )}
            </button>
            <Link to="/" className="flex items-center gap-2 font-semibold">
              <Stethoscope className="h-5 w-5 text-primary" />
              <span className="hidden sm:inline">TeleMed Triage Platform</span>
              <span className="sm:hidden">TeleMed</span>
            </Link>
            {session ? (
              <Badge
                variant="outline"
                className="hidden items-center gap-1 lg:inline-flex"
              >
                <Building2 className="h-3 w-3" />
                {session.clinic.name}
              </Badge>
            ) : null}
          </div>

          <div className="flex items-center gap-3">
            {session ? (
              <div className="hidden text-right sm:block">
                <p className="text-sm font-medium leading-none">
                  {session.user.full_name}
                </p>
                <p className="mt-0.5 text-xs uppercase text-muted-foreground">
                  {session.user.role}
                  {session.user.specialty ? ` · ${session.user.specialty}` : ""}
                </p>
              </div>
            ) : null}
            <Button
              variant="outline"
              size="sm"
              disabled={isLoggingOut}
              onClick={() => void logout(false)}
            >
              <LogOut className="h-4 w-4" />
              <span className="hidden sm:inline">
                {isLoggingOut ? "Signing out..." : "Sign Out"}
              </span>
            </Button>
          </div>
        </div>
      </header>

      <div className="mx-auto flex max-w-7xl flex-col gap-6 px-4 py-6 sm:px-6 md:flex-row">
        <aside
          className={cn(
            "w-full shrink-0 md:block md:w-56",
            mobileOpen ? "block" : "hidden"
          )}
        >
          <nav className="space-y-1 rounded-lg border bg-card p-2 shadow-sm">
            {navItems.map((item) => {
              const Icon = item.icon;
              const active = location.pathname === item.to;
              return (
                <Link
                  key={item.to}
                  to={item.to}
                  onClick={() => setMobileOpen(false)}
                  className={cn(
                    "flex items-center gap-2.5 rounded-md px-3 py-2 text-sm font-medium transition-colors",
                    active
                      ? "bg-primary text-primary-foreground"
                      : "text-muted-foreground hover:bg-accent hover:text-foreground"
                  )}
                >
                  <Icon className="h-4 w-4" />
                  {item.label}
                </Link>
              );
            })}
          </nav>

          <div className="mt-4 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
            <strong>Decision-Support Only:</strong> Triage acuity & routing
            assist licensed clinicians and do not provide clinical diagnoses.
          </div>
        </aside>

        <main className="min-w-0 flex-1">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
