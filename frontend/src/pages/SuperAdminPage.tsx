import { FormEvent, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Building2, ShieldCheck, UserPlus } from "lucide-react";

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
import { api, type UserRole } from "@/lib/api";

export function SuperAdminPage() {
  const { session } = useAuth();
  const queryClient = useQueryClient();

  const [selectedClinicId, setSelectedClinicId] = useState<string>("");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<UserRole>("clinic_admin");
  const [specialty, setSpecialty] = useState("");

  const clinicsQuery = useQuery({
    queryKey: ["platform-clinics"],
    queryFn: api.listPlatformClinics,
  });

  const clinics = clinicsQuery.data ?? [];
  const activeClinicId =
    selectedClinicId || (clinics.length > 0 ? String(clinics[0].id) : "");

  const clinicUsersQuery = useQuery({
    queryKey: ["platform-clinic-users", activeClinicId],
    queryFn: () => api.listPlatformClinicUsers(Number(activeClinicId)),
    enabled: Boolean(activeClinicId),
  });

  const toggleClinicStatus = useMutation({
    mutationFn: ({ id, is_active }: { id: number; is_active: boolean }) =>
      api.updatePlatformClinicStatus(id, is_active),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["platform-clinics"] });
    },
  });

  const createUserMutation = useMutation({
    mutationFn: ({
      clinicId,
      payload,
    }: {
      clinicId: number;
      payload: {
        email: string;
        full_name: string;
        password: string;
        role: UserRole;
        specialty?: string;
      };
    }) => api.createPlatformClinicUser(clinicId, payload),
    onSuccess: () => {
      setFullName("");
      setEmail("");
      setPassword("");
      setSpecialty("");
      queryClient.invalidateQueries({
        queryKey: ["platform-clinic-users", activeClinicId],
      });
    },
  });

  const toggleUserStatus = useMutation({
    mutationFn: ({
      clinicId,
      userId,
      is_active,
    }: {
      clinicId: number;
      userId: number;
      is_active: boolean;
    }) => api.updatePlatformUserStatus(clinicId, userId, is_active),
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: ["platform-clinic-users", activeClinicId],
      });
    },
  });

  const handleProvision = (e: FormEvent) => {
    e.preventDefault();
    if (!activeClinicId) return;
    createUserMutation.mutate({
      clinicId: Number(activeClinicId),
      payload: {
        full_name: fullName.trim(),
        email: email.trim(),
        password,
        role,
        specialty: specialty.trim() || undefined,
      },
    });
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">
          SUPER_ADMIN Platform Governance
        </h1>
        <p className="text-sm text-muted-foreground">
          Manage clinic tenant lifecycles and admin/staff accounts without accessing patient clinical PHI.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <Building2 className="h-4 w-4 text-primary" />
            Clinic Tenants
          </CardTitle>
          <CardDescription>
            Suspend or activate clinic workspaces across the platform.
          </CardDescription>
        </CardHeader>
        <CardContent className="divide-y">
          {clinics.map((c) => {
            const isHomeClinic = c.id === session?.clinic.id;
            return (
              <div
                key={c.id}
                className="flex flex-wrap items-center justify-between gap-3 py-3 first:pt-0 last:pb-0"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-medium">{c.name}</span>
                    <Badge variant="outline">{c.slug}</Badge>
                    <Badge variant={c.is_active ? "success" : "destructive"}>
                      {c.is_active ? "Active" : "Suspended"}
                    </Badge>
                  </div>
                  <div className="text-xs text-muted-foreground">
                    {c.contact_email}
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => setSelectedClinicId(String(c.id))}
                  >
                    Inspect Users
                  </Button>
                  <Button
                    variant={c.is_active ? "destructive" : "default"}
                    size="sm"
                    disabled={isHomeClinic && c.is_active}
                    onClick={() =>
                      toggleClinicStatus.mutate({
                        id: c.id,
                        is_active: !c.is_active,
                      })
                    }
                  >
                    {c.is_active ? "Suspend Clinic" : "Activate Clinic"}
                  </Button>
                </div>
              </div>
            );
          })}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <ShieldCheck className="h-4 w-4 text-primary" />
            Tenant User Provisioning & Account Status
          </CardTitle>
          <CardDescription>
            Select a clinic to provision CLINIC_ADMIN/staff or activate/suspend accounts.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <Select
            value={activeClinicId}
            onChange={(e) => setSelectedClinicId(e.target.value)}
          >
            {clinics.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name} ({c.slug})
              </option>
            ))}
          </Select>

          {createUserMutation.error ? (
            <div className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">
              {(createUserMutation.error as Error).message}
            </div>
          ) : null}

          <form
            onSubmit={handleProvision}
            className="grid gap-3 rounded-md border bg-muted/20 p-3 sm:grid-cols-2"
          >
            <Input
              placeholder="Full Name"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              required
            />
            <Input
              type="email"
              placeholder="Email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
            <Input
              type="password"
              placeholder="Password (min 8 chars)"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              minLength={8}
              required
            />
            <Select
              value={role}
              onChange={(e) => setRole(e.target.value as UserRole)}
            >
              <option value="clinic_admin">CLINIC_ADMIN</option>
              <option value="doctor">DOCTOR</option>
              <option value="specialist">SPECIALIST</option>
              <option value="patient">PATIENT</option>
              <option value="super_admin">SUPER_ADMIN</option>
            </Select>
            <Input
              placeholder="Specialty (optional)"
              value={specialty}
              onChange={(e) => setSpecialty(e.target.value)}
            />
            <Button type="submit" disabled={createUserMutation.isPending}>
              <UserPlus className="h-4 w-4" />
              {createUserMutation.isPending
                ? "Provisioning..."
                : "Provision Account"}
            </Button>
          </form>

          <div className="divide-y">
            {(clinicUsersQuery.data ?? []).map((u) => (
              <div
                key={u.id}
                className="flex flex-wrap items-center justify-between gap-2 py-2.5"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-medium">{u.full_name}</span>
                    <Badge variant="secondary">
                      {u.role.toUpperCase()}
                    </Badge>
                    <Badge variant={u.is_active ? "success" : "destructive"}>
                      {u.is_active ? "Active" : "Suspended"}
                    </Badge>
                  </div>
                  <div className="text-xs text-muted-foreground">{u.email}</div>
                </div>
                <Button
                  size="sm"
                  variant={u.is_active ? "outline" : "default"}
                  disabled={u.id === session?.user.id}
                  onClick={() =>
                    toggleUserStatus.mutate({
                      clinicId: Number(activeClinicId),
                      userId: u.id,
                      is_active: !u.is_active,
                    })
                  }
                >
                  {u.is_active ? "Suspend" : "Activate"}
                </Button>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
