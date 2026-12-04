import { FormEvent, useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  CheckCircle2,
  ClipboardList,
  Plus,
  Save,
  ShieldCheck,
  Trash2,
} from "lucide-react";
import { Link, useNavigate, useParams } from "react-router-dom";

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
import { Textarea } from "@/components/ui/textarea";
import { useAuth } from "@/context/AuthContext";
import { api } from "@/lib/api";

function parseCsv(raw: string): string[] {
  return raw
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
}

export function PatientDetailPage() {
  const { patientId } = useParams();
  const id = Number(patientId);
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { session, hasPermission, hasRole } = useAuth();

  const isPatientUser = hasRole("patient");
  const canFullEdit = hasPermission("patients:write");
  const canWriteHistory = hasPermission("histories:write");
  const isClinicAdmin = hasRole("clinic_admin");

  const patientQuery = useQuery({
    queryKey: ["patient", id],
    queryFn: () => api.getPatient(id),
    enabled: Number.isFinite(id),
  });

  const historiesQuery = useQuery({
    queryKey: ["patient-histories", id],
    queryFn: () => api.listMedicalHistories(id),
    enabled: Number.isFinite(id),
  });

  const consentsQuery = useQuery({
    queryKey: ["patient-consents", id],
    queryFn: () => api.listPatientConsents(id),
    enabled: Number.isFinite(id),
  });

  // Editable profile fields
  const [fullName, setFullName] = useState("");
  const [dob, setDob] = useState("");
  const [sex, setSex] = useState("unspecified");
  const [bloodGroup, setBloodGroup] = useState("");
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState("");
  const [address, setAddress] = useState("");
  const [emergencyName, setEmergencyName] = useState("");
  const [emergencyPhone, setEmergencyPhone] = useState("");
  const [emergencyRelation, setEmergencyRelation] = useState("");
  const [allergiesText, setAllergiesText] = useState("");
  const [conditionsText, setConditionsText] = useState("");
  const [medicationsText, setMedicationsText] = useState("");
  const [consentGiven, setConsentGiven] = useState(true);
  const [saveNotice, setSaveNotice] = useState<string | null>(null);

  // Medical history form
  const [histCategory, setHistCategory] = useState("allergy");
  const [histSummary, setHistSummary] = useState("");
  const [histDetails, setHistDetails] = useState("");

  // Consent form
  const [consentType, setConsentType] = useState("telemedicine");
  const [consentScope, setConsentScope] = useState("clinic_care");

  useEffect(() => {
    const p = patientQuery.data;
    if (!p) return;
    setFullName(p.full_name);
    setDob(p.date_of_birth);
    setSex(p.sex);
    setBloodGroup(p.blood_group ?? "");
    setPhone(p.phone ?? "");
    setEmail(p.email ?? "");
    setAddress(p.address ?? "");
    setEmergencyName(p.emergency_contact_name ?? "");
    setEmergencyPhone(p.emergency_contact_phone ?? "");
    setEmergencyRelation(p.emergency_contact_relation ?? "");
    setAllergiesText(p.allergies.join(", "));
    setConditionsText(p.existing_conditions.join(", "));
    setMedicationsText(p.current_medications.join(", "));
    setConsentGiven(p.consent_given);
  }, [patientQuery.data]);

  const fullUpdateMutation = useMutation({
    mutationFn: (payload: Parameters<typeof api.updatePatient>[1]) =>
      api.updatePatient(id, payload),
    onSuccess: () => {
      setSaveNotice("Patient profile updated.");
      queryClient.invalidateQueries({ queryKey: ["patient", id] });
      queryClient.invalidateQueries({ queryKey: ["patients-search"] });
    },
  });

  const selfUpdateMutation = useMutation({
    mutationFn: api.updateMyPatientProfile,
    onSuccess: () => {
      setSaveNotice("Personal contact information updated.");
      queryClient.invalidateQueries({ queryKey: ["patient", id] });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: () => api.deletePatient(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["patients-search"] });
      navigate("/patients");
    },
  });

  const addHistoryMutation = useMutation({
    mutationFn: (payload: {
      category: string;
      summary: string;
      details?: string;
    }) => api.addMedicalHistory(id, payload),
    onSuccess: () => {
      setHistSummary("");
      setHistDetails("");
      queryClient.invalidateQueries({ queryKey: ["patient-histories", id] });
    },
  });

  const toggleHistoryMutation = useMutation({
    mutationFn: ({ historyId, is_active }: { historyId: number; is_active: boolean }) =>
      api.updateMedicalHistory(id, historyId, { is_active }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["patient-histories", id] });
    },
  });

  const deleteHistoryMutation = useMutation({
    mutationFn: (historyId: number) => api.deleteMedicalHistory(id, historyId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["patient-histories", id] });
    },
  });

  const addConsentMutation = useMutation({
    mutationFn: (payload: {
      consent_type: string;
      granted: boolean;
      scope: string;
    }) => api.recordPatientConsent(id, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["patient-consents", id] });
    },
  });

  const revokeConsentMutation = useMutation({
    mutationFn: (consentId: number) => api.revokePatientConsent(id, consentId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["patient-consents", id] });
    },
  });

  if (patientQuery.isLoading) {
    return (
      <p className="text-sm text-muted-foreground">
        Loading patient profile...
      </p>
    );
  }

  if (patientQuery.isError || !patientQuery.data) {
    return (
      <Card>
        <CardHeader>
          <CardTitle className="text-destructive">
            Unable to Load Patient Record
          </CardTitle>
          <CardDescription>
            {(patientQuery.error as Error | undefined)?.message ??
              "Patient not found in your clinic."}
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Button asChild variant="outline" size="sm">
            <Link to="/patients">
              <ArrowLeft className="h-4 w-4" />
              Back to Patients
            </Link>
          </Button>
        </CardContent>
      </Card>
    );
  }

  const patient = patientQuery.data;

  const handleSaveProfile = (e: FormEvent) => {
    e.preventDefault();
    setSaveNotice(null);
    if (isPatientUser) {
      selfUpdateMutation.mutate({
        phone: phone.trim() || undefined,
        email: email.trim() || undefined,
        address: address.trim() || undefined,
        emergency_contact_name: emergencyName.trim() || undefined,
        emergency_contact_phone: emergencyPhone.trim() || undefined,
        emergency_contact_relation: emergencyRelation.trim() || undefined,
      });
      return;
    }

    if (canFullEdit) {
      fullUpdateMutation.mutate({
        full_name: fullName.trim(),
        date_of_birth: dob,
        sex,
        blood_group: bloodGroup || undefined,
        phone: phone.trim() || undefined,
        email: email.trim() || undefined,
        address: address.trim() || undefined,
        emergency_contact_name: emergencyName.trim() || undefined,
        emergency_contact_phone: emergencyPhone.trim() || undefined,
        emergency_contact_relation: emergencyRelation.trim() || undefined,
        allergies: parseCsv(allergiesText),
        existing_conditions: parseCsv(conditionsText),
        current_medications: parseCsv(medicationsText),
        consent_given: consentGiven,
      });
    }
  };

  const editError = fullUpdateMutation.error || selfUpdateMutation.error;
  const isSaving = fullUpdateMutation.isPending || selfUpdateMutation.isPending;

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="mb-1">
            <Link
              to="/patients"
              className="inline-flex items-center gap-1 text-xs font-medium text-muted-foreground hover:text-foreground"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Back to Patient Directory
            </Link>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-2xl font-bold tracking-tight">
              {patient.full_name}
            </h1>
            <Badge variant="outline">MRN: {patient.mrn}</Badge>
            {patient.blood_group ? (
              <Badge variant="secondary">{patient.blood_group}</Badge>
            ) : null}
            <Badge variant={patient.consent_given ? "success" : "warning"}>
              {patient.consent_given ? "Consent Active" : "Pending Consent"}
            </Badge>
          </div>
          <p className="text-xs text-muted-foreground">
            Clinic: {session?.clinic.name} · DOB: {patient.date_of_birth} ·
            Gender: {patient.sex}
          </p>
        </div>

        {isClinicAdmin ? (
          <Button
            variant="destructive"
            size="sm"
            disabled={deleteMutation.isPending}
            onClick={() => {
              if (
                window.confirm(
                  `Delete patient ${patient.full_name} (${patient.mrn})?`
                )
              ) {
                deleteMutation.mutate();
              }
            }}
          >
            <Trash2 className="h-4 w-4" />
            Delete Patient
          </Button>
        ) : null}
      </div>

      <Card>
        <CardHeader>
          <CardTitle>
            {isPatientUser
              ? "My Permitted Personal Contact & Emergency Details"
              : "Patient Demographics, Clinical Summary & Contact Profile"}
          </CardTitle>
          <CardDescription>
            {isPatientUser
              ? "You may update your phone, email, street address, and emergency contact. Clinical attributes are managed by your clinic care team."
              : "Clinic administrators and doctors can update demographics, emergency contacts, blood group, allergies, conditions, and medications."}
          </CardDescription>
        </CardHeader>
        <CardContent>
          {editError ? (
            <div className="mb-3 rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">
              {(editError as Error).message}
            </div>
          ) : null}
          {saveNotice ? (
            <div className="mb-3 flex items-center gap-2 rounded-md border border-emerald-300 bg-emerald-50 px-3 py-2 text-sm text-emerald-900">
              <CheckCircle2 className="h-4 w-4" />
              {saveNotice}
            </div>
          ) : null}

          <form onSubmit={handleSaveProfile} className="space-y-4">
            <div className="grid gap-3 sm:grid-cols-3">
              <div>
                <label className="mb-1 block text-xs text-muted-foreground">
                  Full Name
                </label>
                <Input
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  disabled={!canFullEdit}
                  required
                />
              </div>
              <div>
                <label className="mb-1 block text-xs text-muted-foreground">
                  Date of Birth
                </label>
                <Input
                  type="date"
                  value={dob}
                  onChange={(e) => setDob(e.target.value)}
                  disabled={!canFullEdit}
                  required
                />
              </div>
              <div>
                <label className="mb-1 block text-xs text-muted-foreground">
                  Gender
                </label>
                <Select
                  value={sex}
                  onChange={(e) => setSex(e.target.value)}
                  disabled={!canFullEdit}
                >
                  <option value="unspecified">Unspecified</option>
                  <option value="female">Female</option>
                  <option value="male">Male</option>
                  <option value="other">Other</option>
                </Select>
              </div>
              <div>
                <label className="mb-1 block text-xs text-muted-foreground">
                  Blood Group
                </label>
                <Select
                  value={bloodGroup}
                  onChange={(e) => setBloodGroup(e.target.value)}
                  disabled={!canFullEdit}
                >
                  <option value="">Not specified</option>
                  {["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-", "unknown"].map(
                    (bg) => (
                      <option key={bg} value={bg}>
                        {bg}
                      </option>
                    )
                  )}
                </Select>
              </div>
              <div>
                <label className="mb-1 block text-xs text-muted-foreground">
                  Phone
                </label>
                <Input
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  disabled={!canFullEdit && !isPatientUser}
                />
              </div>
              <div>
                <label className="mb-1 block text-xs text-muted-foreground">
                  Email
                </label>
                <Input
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  disabled={!canFullEdit && !isPatientUser}
                />
              </div>
              <div className="sm:col-span-3">
                <label className="mb-1 block text-xs text-muted-foreground">
                  Street Address
                </label>
                <Input
                  value={address}
                  onChange={(e) => setAddress(e.target.value)}
                  disabled={!canFullEdit && !isPatientUser}
                />
              </div>
            </div>

            <div className="grid gap-3 rounded-md border bg-muted/20 p-3 sm:grid-cols-3">
              <div>
                <label className="mb-1 block text-xs text-muted-foreground">
                  Emergency Contact Name
                </label>
                <Input
                  value={emergencyName}
                  onChange={(e) => setEmergencyName(e.target.value)}
                  disabled={!canFullEdit && !isPatientUser}
                />
              </div>
              <div>
                <label className="mb-1 block text-xs text-muted-foreground">
                  Emergency Contact Phone
                </label>
                <Input
                  value={emergencyPhone}
                  onChange={(e) => setEmergencyPhone(e.target.value)}
                  disabled={!canFullEdit && !isPatientUser}
                />
              </div>
              <div>
                <label className="mb-1 block text-xs text-muted-foreground">
                  Relationship
                </label>
                <Input
                  value={emergencyRelation}
                  onChange={(e) => setEmergencyRelation(e.target.value)}
                  disabled={!canFullEdit && !isPatientUser}
                />
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-3">
              <div>
                <label className="mb-1 block text-xs text-muted-foreground">
                  Allergies
                </label>
                <Input
                  value={allergiesText}
                  onChange={(e) => setAllergiesText(e.target.value)}
                  disabled={!canFullEdit}
                />
              </div>
              <div>
                <label className="mb-1 block text-xs text-muted-foreground">
                  Existing Conditions
                </label>
                <Input
                  value={conditionsText}
                  onChange={(e) => setConditionsText(e.target.value)}
                  disabled={!canFullEdit}
                />
              </div>
              <div>
                <label className="mb-1 block text-xs text-muted-foreground">
                  Current Medications
                </label>
                <Input
                  value={medicationsText}
                  onChange={(e) => setMedicationsText(e.target.value)}
                  disabled={!canFullEdit}
                />
              </div>
            </div>

            {canFullEdit || isPatientUser ? (
              <div className="flex flex-wrap items-center justify-between gap-3">
                {canFullEdit ? (
                  <label className="flex items-center gap-2 text-sm">
                    <input
                      type="checkbox"
                      checked={consentGiven}
                      onChange={(e) => setConsentGiven(e.target.checked)}
                    />
                    Care consent active
                  </label>
                ) : (
                  <span />
                )}
                <Button type="submit" disabled={isSaving}>
                  <Save className="h-4 w-4" />
                  {isSaving ? "Saving..." : "Save Changes"}
                </Button>
              </div>
            ) : null}
          </form>
        </CardContent>
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <ClipboardList className="h-4 w-4 text-primary" />
              Structured Medical History
            </CardTitle>
            <CardDescription>
              Allergies, chronic conditions, medications, surgical, and family history.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {canWriteHistory ? (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  if (!histSummary.trim()) return;
                  addHistoryMutation.mutate({
                    category: histCategory,
                    summary: histSummary.trim(),
                    details: histDetails.trim() || undefined,
                  });
                }}
                className="space-y-2 rounded-md border bg-muted/20 p-3"
              >
                <div className="grid gap-2 sm:grid-cols-3">
                  <Select
                    value={histCategory}
                    onChange={(e) => setHistCategory(e.target.value)}
                  >
                    <option value="allergy">Allergy</option>
                    <option value="chronic_condition">Chronic Condition</option>
                    <option value="medication">Medication</option>
                    <option value="surgical">Surgical</option>
                    <option value="family">Family History</option>
                  </Select>
                  <Input
                    className="sm:col-span-2"
                    placeholder="Summary (e.g. Penicillin allergy)"
                    value={histSummary}
                    onChange={(e) => setHistSummary(e.target.value)}
                    required
                  />
                </div>
                <Textarea
                  placeholder="Clinical details (optional)"
                  value={histDetails}
                  onChange={(e) => setHistDetails(e.target.value)}
                />
                <Button
                  type="submit"
                  size="sm"
                  disabled={addHistoryMutation.isPending}
                >
                  <Plus className="h-4 w-4" />
                  Add History Entry
                </Button>
              </form>
            ) : null}

            {(historiesQuery.data ?? []).length === 0 ? (
              <p className="text-sm text-muted-foreground">
                No structured medical history items recorded.
              </p>
            ) : (
              <div className="divide-y">
                {(historiesQuery.data ?? []).map((item) => (
                  <div
                    key={item.id}
                    className="flex items-start justify-between gap-2 py-2.5"
                  >
                    <div>
                      <div className="flex items-center gap-2">
                        <Badge variant="outline">{item.category}</Badge>
                        <span className="text-sm font-medium">
                          {item.summary}
                        </span>
                        <Badge
                          variant={item.is_active ? "success" : "secondary"}
                        >
                          {item.is_active ? "Active" : "Resolved"}
                        </Badge>
                      </div>
                      {item.details ? (
                        <p className="mt-1 text-xs text-muted-foreground">
                          {item.details}
                        </p>
                      ) : null}
                    </div>
                    {canWriteHistory ? (
                      <div className="flex items-center gap-1">
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() =>
                            toggleHistoryMutation.mutate({
                              historyId: item.id,
                              is_active: !item.is_active,
                            })
                          }
                        >
                          {item.is_active ? "Resolve" : "Reopen"}
                        </Button>
                        {canFullEdit ? (
                          <Button
                            size="sm"
                            variant="ghost"
                            onClick={() => deleteHistoryMutation.mutate(item.id)}
                          >
                            <Trash2 className="h-3.5 w-3.5 text-destructive" />
                          </Button>
                        ) : null}
                      </div>
                    ) : null}
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <ShieldCheck className="h-4 w-4 text-primary" />
              Patient Consent Records
            </CardTitle>
            <CardDescription>
              Auditable consent grants for telemedicine care, diagnostic vault, and cross-clinic sharing.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                addConsentMutation.mutate({
                  consent_type: consentType,
                  granted: true,
                  scope: consentScope.trim() || "clinic_care",
                });
              }}
              className="grid gap-2 rounded-md border bg-muted/20 p-3 sm:grid-cols-3"
            >
              <Select
                value={consentType}
                onChange={(e) => setConsentType(e.target.value)}
              >
                <option value="telemedicine">Telemedicine</option>
                <option value="treatment">Treatment</option>
                <option value="diagnostic_storage">Diagnostic Storage</option>
                <option value="cross_clinic_share">Cross-Clinic Share</option>
              </Select>
              <Input
                placeholder="Scope (e.g. clinic_care)"
                value={consentScope}
                onChange={(e) => setConsentScope(e.target.value)}
                required
              />
              <Button
                type="submit"
                size="sm"
                disabled={addConsentMutation.isPending}
              >
                Grant Consent
              </Button>
            </form>

            {(consentsQuery.data ?? []).length === 0 ? (
              <p className="text-sm text-muted-foreground">
                No consent records logged.
              </p>
            ) : (
              <div className="divide-y">
                {(consentsQuery.data ?? []).map((c) => {
                  const isActive = c.granted && !c.revoked_at;
                  return (
                    <div
                      key={c.id}
                      className="flex items-center justify-between gap-2 py-2.5"
                    >
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="text-sm font-medium">
                            {c.consent_type}
                          </span>
                          <Badge variant="outline">{c.scope}</Badge>
                          <Badge
                            variant={isActive ? "success" : "destructive"}
                          >
                            {isActive ? "Granted" : "Revoked"}
                          </Badge>
                        </div>
                        <p className="text-xs text-muted-foreground">
                          Recorded:{" "}
                          {new Date(c.granted_at).toLocaleDateString()}
                        </p>
                      </div>
                      {isActive ? (
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={revokeConsentMutation.isPending}
                          onClick={() => revokeConsentMutation.mutate(c.id)}
                        >
                          Revoke
                        </Button>
                      ) : null}
                    </div>
                  );
                })}
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
