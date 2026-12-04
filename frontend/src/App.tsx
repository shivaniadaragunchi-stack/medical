import { type ReactNode } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import { AppLayout } from "@/components/layout/AppLayout";
import { AuthProvider, useAuth } from "@/context/AuthContext";
import { type UserRole } from "@/lib/api";
import { AccountSecurityPage } from "@/pages/AccountSecurityPage";
import { ClinicAdminPage } from "@/pages/ClinicAdminPage";
import { ConsultationsPage } from "@/pages/ConsultationsPage";
import { DashboardPage } from "@/pages/DashboardPage";
import { DocumentsPage } from "@/pages/DocumentsPage";
import { LoginPage } from "@/pages/LoginPage";
import { PatientDetailPage } from "@/pages/PatientDetailPage";
import { PatientsPage } from "@/pages/PatientsPage";
import { SpecialistsPage } from "@/pages/SpecialistsPage";
import { SuperAdminPage } from "@/pages/SuperAdminPage";
import { TriagePage } from "@/pages/TriagePage";
import { VitalsPage } from "@/pages/VitalsPage";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      staleTime: 5000,
    },
  },
});

function ProtectedRoute({
  children,
  allowedRoles,
  requiredPermission,
}: {
  children: ReactNode;
  allowedRoles?: UserRole[];
  requiredPermission?: string;
}) {
  const { session, hasRole, hasPermission } = useAuth();
  if (!session) {
    return <Navigate to="/" replace />;
  }
  if (allowedRoles && !hasRole(...allowedRoles)) {
    return <Navigate to="/" replace />;
  }
  if (requiredPermission && !hasPermission(requiredPermission)) {
    return <Navigate to="/" replace />;
  }
  return <>{children}</>;
}

function AuthenticatedRoutes() {
  const { session, isInitializing } = useAuth();

  if (isInitializing) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background text-sm text-muted-foreground">
        Verifying clinic session...
      </div>
    );
  }

  if (!session) {
    return <LoginPage />;
  }

  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route path="/" element={<DashboardPage />} />
        <Route
          path="/triage"
          element={
            <ProtectedRoute requiredPermission="triage:read">
              <TriagePage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/specialists"
          element={
            <ProtectedRoute
              allowedRoles={["clinic_admin", "doctor", "specialist", "triage_nurse"]}
            >
              <SpecialistsPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/vitals"
          element={
            <ProtectedRoute requiredPermission="triage:read">
              <VitalsPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/patients"
          element={
            <ProtectedRoute requiredPermission="patients:read">
              <PatientsPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/patients/:patientId"
          element={
            <ProtectedRoute requiredPermission="patients:read">
              <PatientDetailPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/documents"
          element={
            <ProtectedRoute requiredPermission="documents:read">
              <DocumentsPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/consultations"
          element={
            <ProtectedRoute requiredPermission="consultations:read">
              <ConsultationsPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/clinic-admin"
          element={
            <ProtectedRoute allowedRoles={["clinic_admin"]}>
              <ClinicAdminPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/platform-admin"
          element={
            <ProtectedRoute allowedRoles={["super_admin"]}>
              <SuperAdminPage />
            </ProtectedRoute>
          }
        />
        <Route path="/security" element={<AccountSecurityPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <BrowserRouter>
          <AuthenticatedRoutes />
        </BrowserRouter>
      </AuthProvider>
    </QueryClientProvider>
  );
}

export default App;
