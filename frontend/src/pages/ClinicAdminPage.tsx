import { FormEvent, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { UserPlus } from "lucide-react";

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

export function ClinicAdminPage() {
  const { session } = useAuth();
  const queryClient = useQueryClient();

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<UserRole>("doctor");
  const [specialty, setSpecialty] = useState("General Practice");

  const usersQuery = useQuery({
    queryKey: ["clinic-users"],
    queryFn: () => api.listClinicUsers(),
  });

  const createUserMutation = useMutation({
    mutationFn: api.createClinicUser,
    onSuccess: () => {
      setFullName("");
      setEmail("");
      setPassword("");
      queryClient.invalidateQueries({ queryKey: ["clinic-users"] });
    },
  });

  const statusMutation = useMutation({
    mutationFn: ({ userId, is_active }: { userId: number; is_active: boolean }) =>
      api.updateClinicUserStatus(userId, is_active),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["clinic-users"] });
    },
  });

  const roleMutation = useMutation({
    mutationFn: ({
      userId,
      role,
    }: {
      userId: number;
      role: UserRole;
    }) => api.assignClinicUserRole(userId, { role }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["clinic-users"] });
    },
  });

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    createUserMutation.mutate({
      full_name: fullName.trim(),
      email: email.trim(),
      password,
      role,
      specialty:
        role === "specialist" || role === "doctor"
          ? specialty.trim() || undefined
          : undefined,
    });
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">
          Clinic Tenant & RBAC Administration
        </h1>
        <p className="text-sm text-muted-foreground">
          Provision clinic staff, assign RBAC roles, and activate/suspend accounts for{" "}
          {session?.clinic.name}.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Provision Clinic User</CardTitle>
          <CardDescription>
            Users are strictly bound to tenant #{session?.clinic.id} (
            {session?.clinic.slug}).
          </CardDescription>
        </CardHeader>
        <CardContent>
          {createUserMutation.error ? (
            <div className="mb-3 rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">
              {(createUserMutation.error as Error).message}
            </div>
          ) : null}
          <form onSubmit={handleSubmit} className="grid gap-3 sm:grid-cols-2">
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
              <option value="doctor">DOCTOR</option>
              <option value="specialist">SPECIALIST</option>
              <option value="clinic_admin">CLINIC_ADMIN</option>
              <option value="patient">PATIENT</option>
            </Select>
            {role === "specialist" || role === "doctor" ? (
              <Input
                placeholder="Specialty (e.g. Cardiology, General Practice)"
                value={specialty}
                onChange={(e) => setSpecialty(e.target.value)}
              />
            ) : null}
            <div className="sm:col-span-2">
              <Button type="submit" disabled={createUserMutation.isPending}>
                <UserPlus className="h-4 w-4" />
                {createUserMutation.isPending ? "Adding..." : "Add Clinic User"}
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Clinic Users & Role Assignment</CardTitle>
        </CardHeader>
        <CardContent className="divide-y">
          {(usersQuery.data ?? []).map((u) => {
            const isSelf = u.id === session?.user.id;
            const isSuper = u.role === "super_admin";
            return (
              <div
                key={u.id}
                className="flex flex-col justify-between gap-3 py-3 first:pt-0 last:pb-0 sm:flex-row sm:items-center"
              >
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-medium">{u.full_name}</span>
                    {u.specialty ? (
                      <Badge variant="outline">{u.specialty}</Badge>
                    ) : null}
                    <Badge variant={u.is_active ? "success" : "destructive"}>
                      {u.is_active ? "Active" : "Suspended"}
                    </Badge>
                  </div>
                  <div className="text-xs text-muted-foreground">{u.email}</div>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <Select
                    className="h-8 w-40 text-xs"
                    value={u.role}
                    disabled={isSelf || isSuper || roleMutation.isPending}
                    onChange={(e) =>
                      roleMutation.mutate({
                        userId: u.id,
                        role: e.target.value as UserRole,
                      })
                    }
                  >
                    <option value="clinic_admin">CLINIC_ADMIN</option>
                    <option value="doctor">DOCTOR</option>
                    <option value="specialist">SPECIALIST</option>
                    <option value="patient">PATIENT</option>
                    {isSuper ? (
                      <option value="super_admin">SUPER_ADMIN</option>
                    ) : null}
                  </Select>
                  <Button
                    size="sm"
                    variant={u.is_active ? "outline" : "default"}
                    disabled={isSelf || isSuper || statusMutation.isPending}
                    onClick={() =>
                      statusMutation.mutate({
                        userId: u.id,
                        is_active: !u.is_active,
                      })
                    }
                  >
                    {u.is_active ? "Suspend" : "Activate"}
                  </Button>
                </div>
              </div>
            );
          })}
        </CardContent>
      </Card>
    </div>
  );
}
