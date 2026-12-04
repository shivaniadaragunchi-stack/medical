import { FormEvent, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronLeft, ChevronRight, Eye, Search, UserPlus } from "lucide-react";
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
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { useAuth } from "@/context/AuthContext";
import { api } from "@/lib/api";

function parseCsvList(raw: string): string[] {
  return raw
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
}

export function PatientsPage() {
  const { session, hasPermission } = useAuth();
  const queryClient = useQueryClient();
  const canRegister = hasPermission("patients:write");

  // Search, filter & pagination state
  const [searchQuery, setSearchQuery] = useState("");
  const [sexFilter, setSexFilter] = useState("");
  const [bloodFilter, setBloodFilter] = useState("");
  const [consentFilter, setConsentFilter] = useState("");
  const [page, setPage] = useState(1);
  const pageSize = 8;

  // Registration form state
  const [showRegister, setShowRegister] = useState(false);
  const [mrn, setMrn] = useState("");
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
  const [validationError, setValidationError] = useState<string | null>(null);

  const searchResult = useQuery({
    queryKey: [
      "patients-search",
      searchQuery,
      sexFilter,
      bloodFilter,
      consentFilter,
      page,
    ],
    queryFn: () =>
      api.searchPatients({
        q: searchQuery.trim() || undefined,
        sex: sexFilter || undefined,
        blood_group: bloodFilter || undefined,
        consent_given: consentFilter || undefined,
        page,
        page_size: pageSize,
      }),
  });

  const createMutation = useMutation({
    mutationFn: api.createPatient,
    onSuccess: () => {
      setMrn("");
      setFullName("");
      setDob("");
      setPhone("");
      setEmail("");
      setAddress("");
      setEmergencyName("");
      setEmergencyPhone("");
      setEmergencyRelation("");
      setAllergiesText("");
      setConditionsText("");
      setMedicationsText("");
      setBloodGroup("");
      setShowRegister(false);
      queryClient.invalidateQueries({ queryKey: ["patients-search"] });
      queryClient.invalidateQueries({ queryKey: ["patients"] });
    },
  });

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    setValidationError(null);
    if (!fullName.trim() || !dob) {
      setValidationError("Full name and date of birth are required.");
      return;
    }
    createMutation.mutate({
      mrn: mrn.trim() || undefined,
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
      allergies: parseCsvList(allergiesText),
      existing_conditions: parseCsvList(conditionsText),
      current_medications: parseCsvList(medicationsText),
      consent_given: consentGiven,
    });
  };

  const patients = searchResult.data?.items ?? [];
  const total = searchResult.data?.total ?? 0;
  const totalPages = searchResult.data?.total_pages ?? 1;

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">
            {session?.user.role === "patient"
              ? "My Patient Profile"
              : "Patient Management & Registration"}
          </h1>
          <p className="text-sm text-muted-foreground">
            Tenant-isolated patient records for {session?.clinic.name}.
          </p>
        </div>
        {canRegister ? (
          <Button
            size="sm"
            onClick={() => setShowRegister((prev) => !prev)}
          >
            <UserPlus className="h-4 w-4" />
            {showRegister ? "Close Registration Form" : "Register Patient"}
          </Button>
        ) : null}
      </div>

      {canRegister && showRegister ? (
        <Card>
          <CardHeader>
            <CardTitle>Register New Patient</CardTitle>
            <CardDescription>
              Leave Clinic Patient ID (MRN) blank to auto-generate a unique clinic-scoped ID.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {validationError || createMutation.error ? (
              <div className="mb-3 rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">
                {validationError ?? (createMutation.error as Error).message}
              </div>
            ) : null}
            <form onSubmit={handleSubmit} className="space-y-4">
              <div className="grid gap-3 sm:grid-cols-3">
                <Input
                  placeholder="Clinic Patient ID / MRN (auto if blank)"
                  value={mrn}
                  onChange={(e) => setMrn(e.target.value)}
                />
                <Input
                  placeholder="Full Name *"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  required
                />
                <Input
                  type="date"
                  value={dob}
                  onChange={(e) => setDob(e.target.value)}
                  required
                />
                <Select value={sex} onChange={(e) => setSex(e.target.value)}>
                  <option value="unspecified">Gender: Unspecified</option>
                  <option value="female">Female</option>
                  <option value="male">Male</option>
                  <option value="other">Other</option>
                </Select>
                <Select
                  value={bloodGroup}
                  onChange={(e) => setBloodGroup(e.target.value)}
                >
                  <option value="">Blood Group (optional)</option>
                  {["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-", "unknown"].map(
                    (bg) => (
                      <option key={bg} value={bg}>
                        {bg}
                      </option>
                    )
                  )}
                </Select>
                <Input
                  placeholder="Phone"
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                />
                <Input
                  type="email"
                  placeholder="Email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                />
                <Input
                  placeholder="Street Address"
                  className="sm:col-span-2"
                  value={address}
                  onChange={(e) => setAddress(e.target.value)}
                />
              </div>

              <div className="grid gap-3 rounded-md border bg-muted/20 p-3 sm:grid-cols-3">
                <Input
                  placeholder="Emergency Contact Name"
                  value={emergencyName}
                  onChange={(e) => setEmergencyName(e.target.value)}
                />
                <Input
                  placeholder="Emergency Contact Phone"
                  value={emergencyPhone}
                  onChange={(e) => setEmergencyPhone(e.target.value)}
                />
                <Input
                  placeholder="Relationship (e.g. Spouse)"
                  value={emergencyRelation}
                  onChange={(e) => setEmergencyRelation(e.target.value)}
                />
              </div>

              <div className="grid gap-3 sm:grid-cols-3">
                <Input
                  placeholder="Allergies (comma-separated)"
                  value={allergiesText}
                  onChange={(e) => setAllergiesText(e.target.value)}
                />
                <Input
                  placeholder="Existing Conditions (comma-separated)"
                  value={conditionsText}
                  onChange={(e) => setConditionsText(e.target.value)}
                />
                <Input
                  placeholder="Current Medications (comma-separated)"
                  value={medicationsText}
                  onChange={(e) => setMedicationsText(e.target.value)}
                />
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3">
                <label className="flex items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    checked={consentGiven}
                    onChange={(e) => setConsentGiven(e.target.checked)}
                  />
                  Record initial telemedicine care consent
                </label>
                <Button type="submit" disabled={createMutation.isPending}>
                  <UserPlus className="h-4 w-4" />
                  {createMutation.isPending ? "Registering..." : "Save Patient"}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      ) : null}

      <Card>
        <CardHeader>
          <CardTitle>Clinic Patient Directory</CardTitle>
          <CardDescription>
            Search by name, MRN, phone, or email and filter by demographics or consent status.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-4">
            <div className="relative sm:col-span-2">
              <Search className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
              <Input
                className="pl-8"
                placeholder="Search name, MRN, phone, or email..."
                value={searchQuery}
                onChange={(e) => {
                  setSearchQuery(e.target.value);
                  setPage(1);
                }}
              />
            </div>
            <Select
              value={sexFilter}
              onChange={(e) => {
                setSexFilter(e.target.value);
                setPage(1);
              }}
            >
              <option value="">All Genders</option>
              <option value="female">Female</option>
              <option value="male">Male</option>
              <option value="other">Other</option>
              <option value="unspecified">Unspecified</option>
            </Select>
            <div className="grid grid-cols-2 gap-2">
              <Select
                value={bloodFilter}
                onChange={(e) => {
                  setBloodFilter(e.target.value);
                  setPage(1);
                }}
              >
                <option value="">Blood: All</option>
                {["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"].map((bg) => (
                  <option key={bg} value={bg}>
                    {bg}
                  </option>
                ))}
              </Select>
              <Select
                value={consentFilter}
                onChange={(e) => {
                  setConsentFilter(e.target.value);
                  setPage(1);
                }}
              >
                <option value="">Consent: All</option>
                <option value="true">Consented</option>
                <option value="false">Pending</option>
              </Select>
            </div>
          </div>

          {searchResult.isLoading ? (
            <p className="text-sm text-muted-foreground">
              Loading patient directory...
            </p>
          ) : searchResult.isError ? (
            <p className="text-sm text-destructive">
              {(searchResult.error as Error).message}
            </p>
          ) : patients.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              No matching patient records found in this clinic.
            </p>
          ) : (
            <div className="divide-y">
              {patients.map((patient) => (
                <div
                  key={patient.id}
                  className="flex flex-col justify-between gap-3 py-3 first:pt-0 last:pb-0 sm:flex-row sm:items-center"
                >
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-semibold">{patient.full_name}</span>
                      <Badge variant="outline">ID: {patient.mrn}</Badge>
                      {patient.blood_group ? (
                        <Badge variant="secondary">{patient.blood_group}</Badge>
                      ) : null}
                      <Badge
                        variant={patient.consent_given ? "success" : "warning"}
                      >
                        {patient.consent_given
                          ? "Consent Active"
                          : "Consent Pending"}
                      </Badge>
                    </div>
                    <p className="text-xs text-muted-foreground">
                      DOB: {patient.date_of_birth} · Gender: {patient.sex}
                      {patient.phone ? ` · ${patient.phone}` : ""}
                      {patient.allergies.length > 0
                        ? ` · Allergies: ${patient.allergies.join(", ")}`
                        : ""}
                    </p>
                  </div>
                  <Button asChild variant="outline" size="sm">
                    <Link to={`/patients/${patient.id}`}>
                      <Eye className="h-4 w-4" />
                      View Profile
                    </Link>
                  </Button>
                </div>
              ))}
            </div>
          )}

          <div className="flex items-center justify-between border-t pt-3 text-xs text-muted-foreground">
            <span>
              Showing {patients.length} of {total} patients (Page {page} of{" "}
              {totalPages})
            </span>
            <div className="flex items-center gap-2">
              <Button
                variant="outline"
                size="sm"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
              >
                <ChevronLeft className="h-4 w-4" />
                Prev
              </Button>
              <Button
                variant="outline"
                size="sm"
                disabled={page >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              >
                Next
                <ChevronRight className="h-4 w-4" />
              </Button>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
