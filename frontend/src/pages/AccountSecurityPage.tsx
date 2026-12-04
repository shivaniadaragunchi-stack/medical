import { FormEvent, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { KeyRound, LogOut, RefreshCw, ShieldCheck } from "lucide-react";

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
import { useAuth } from "@/context/AuthContext";
import { api } from "@/lib/api";

export function AccountSecurityPage() {
  const { session, setSession, logout, refreshNow, isLoggingOut } = useAuth();
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [validationError, setValidationError] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const changePasswordMutation = useMutation({
    mutationFn: api.changePassword,
    onSuccess: (nextSession) => {
      setSession(nextSession);
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      setStatusMessage(
        "Password updated and all prior sessions rotated securely."
      );
    },
  });

  const handleChangePassword = (e: FormEvent) => {
    e.preventDefault();
    setValidationError(null);
    setStatusMessage(null);
    if (newPassword.length < 8) {
      setValidationError("New password must be at least 8 characters.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setValidationError("New passwords do not match.");
      return;
    }
    changePasswordMutation.mutate({
      current_password: currentPassword,
      new_password: newPassword,
    });
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">
          Account & Session Security
        </h1>
        <p className="text-sm text-muted-foreground">
          Manage your password, inspect active RBAC permissions, and rotate or revoke sessions.
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <KeyRound className="h-4 w-4 text-primary" />
              Change Password
            </CardTitle>
            <CardDescription>
              Changing your password increments token version and revokes all other active sessions.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {validationError || changePasswordMutation.error ? (
              <div className="mb-3 rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">
                {validationError ??
                  (changePasswordMutation.error as Error).message}
              </div>
            ) : null}
            {statusMessage ? (
              <div className="mb-3 rounded-md border border-emerald-300 bg-emerald-50 px-3 py-2 text-sm text-emerald-900">
                {statusMessage}
              </div>
            ) : null}
            <form onSubmit={handleChangePassword} className="space-y-3">
              <Input
                type="password"
                placeholder="Current Password"
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
                required
              />
              <Input
                type="password"
                placeholder="New Password (min 8 chars)"
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                minLength={8}
                required
              />
              <Input
                type="password"
                placeholder="Confirm New Password"
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                minLength={8}
                required
              />
              <Button
                type="submit"
                disabled={changePasswordMutation.isPending}
              >
                {changePasswordMutation.isPending
                  ? "Updating..."
                  : "Update Password"}
              </Button>
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <ShieldCheck className="h-4 w-4 text-primary" />
              Active Session & RBAC Claims
            </CardTitle>
            <CardDescription>
              Access token expires at{" "}
              {session?.expires_at
                ? new Date(session.expires_at).toLocaleTimeString()
                : "—"}
              .
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-1 text-sm">
              <div>
                <span className="text-muted-foreground">Tenant:</span>{" "}
                <strong>{session?.clinic.name}</strong> (
                <code>{session?.clinic.slug}</code>)
              </div>
              <div>
                <span className="text-muted-foreground">Role:</span>{" "}
                <Badge variant="secondary">
                  {session?.user.role.toUpperCase()}
                </Badge>
              </div>
            </div>

            <div>
              <p className="mb-1.5 text-xs font-medium text-muted-foreground">
                Granted RBAC Permissions
              </p>
              <div className="flex flex-wrap gap-1.5">
                {(session?.permissions ?? []).map((perm) => (
                  <Badge key={perm} variant="outline" className="text-[11px]">
                    {perm}
                  </Badge>
                ))}
              </div>
            </div>

            <div className="flex flex-wrap gap-2 pt-2">
              <Button
                variant="outline"
                size="sm"
                onClick={async () => {
                  const refreshed = await refreshNow();
                  if (refreshed) {
                    setStatusMessage("Access & refresh tokens rotated.");
                  }
                }}
              >
                <RefreshCw className="h-4 w-4" />
                Rotate Access Token
              </Button>
              <Button
                variant="destructive"
                size="sm"
                disabled={isLoggingOut}
                onClick={() => void logout(true)}
              >
                <LogOut className="h-4 w-4" />
                {isLoggingOut ? "Revoking..." : "Sign Out All Sessions"}
              </Button>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
