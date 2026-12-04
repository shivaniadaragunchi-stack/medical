import { FormEvent, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Lock, MessageSquarePlus, Send } from "lucide-react";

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

export function ConsultationsPage() {
  const { session } = useAuth();
  const queryClient = useQueryClient();
  const isStaff = session?.user.role !== "patient";

  const [patientId, setPatientId] = useState("");
  const [specialistId, setSpecialistId] = useState("");
  const [subject, setSubject] = useState("");
  const [initialMessage, setInitialMessage] = useState("");
  const [replyById, setReplyById] = useState<Record<number, string>>({});
  const [internalById, setInternalById] = useState<Record<number, boolean>>({});

  const patientsQuery = useQuery({
    queryKey: ["patients"],
    queryFn: api.listPatients,
  });

  const specialistsQuery = useQuery({
    queryKey: ["clinic-specialists"],
    queryFn: () => api.listClinicUsers("specialist"),
    enabled: isStaff,
  });

  const consultationsQuery = useQuery({
    queryKey: ["consultations"],
    queryFn: api.listConsultations,
    refetchInterval: 8000,
  });

  const createMutation = useMutation({
    mutationFn: api.createConsultation,
    onSuccess: () => {
      setSubject("");
      setInitialMessage("");
      queryClient.invalidateQueries({ queryKey: ["consultations"] });
    },
  });

  const messageMutation = useMutation({
    mutationFn: ({
      consultationId,
      body,
      is_internal_note,
    }: {
      consultationId: number;
      body: string;
      is_internal_note: boolean;
    }) =>
      api.addConsultationMessage(consultationId, { body, is_internal_note }),
    onSuccess: (_, vars) => {
      setReplyById((prev) => ({ ...prev, [vars.consultationId]: "" }));
      queryClient.invalidateQueries({ queryKey: ["consultations"] });
    },
  });

  const statusMutation = useMutation({
    mutationFn: ({ id, status }: { id: number; status: string }) =>
      api.updateConsultationStatus(id, status),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["consultations"] });
    },
  });

  const patients = patientsQuery.data ?? [];
  const effectivePatientId =
    patientId || (patients.length > 0 ? String(patients[0].id) : "");
  const patientMap = new Map(patients.map((p) => [p.id, p]));
  const specialists = specialistsQuery.data ?? [];

  const handleCreate = (e: FormEvent) => {
    e.preventDefault();
    if (!effectivePatientId) return;
    createMutation.mutate({
      patient_id: Number(effectivePatientId),
      specialist_id: specialistId ? Number(specialistId) : undefined,
      subject: subject.trim(),
      initial_message: initialMessage.trim(),
    });
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">
          Asynchronous Consultations
        </h1>
        <p className="text-sm text-muted-foreground">
          Store-and-forward specialist messaging with optional clinician-only internal notes.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Start Asynchronous Consultation</CardTitle>
          <CardDescription>
            Route a patient intake question or diagnostic review to a clinic specialist.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleCreate} className="space-y-3">
            <div className="grid gap-3 sm:grid-cols-2">
              <Select
                value={effectivePatientId}
                onChange={(e) => setPatientId(e.target.value)}
                required
              >
                {patients.length === 0 ? (
                  <option value="">No patients available</option>
                ) : (
                  patients.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.full_name} ({p.mrn})
                    </option>
                  ))
                )}
              </Select>
              {isStaff ? (
                <Select
                  value={specialistId}
                  onChange={(e) => setSpecialistId(e.target.value)}
                >
                  <option value="">Any Clinic Specialist</option>
                  {specialists.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.full_name} ({s.specialty ?? "General"})
                    </option>
                  ))}
                </Select>
              ) : null}
            </div>
            <Input
              placeholder="Consultation Subject"
              value={subject}
              onChange={(e) => setSubject(e.target.value)}
              required
            />
            <Textarea
              placeholder="Initial clinical summary or patient question..."
              value={initialMessage}
              onChange={(e) => setInitialMessage(e.target.value)}
              required
            />
            <Button
              type="submit"
              disabled={createMutation.isPending || !effectivePatientId}
            >
              <MessageSquarePlus className="h-4 w-4" />
              {createMutation.isPending ? "Creating..." : "Create Consultation"}
            </Button>
          </form>
        </CardContent>
      </Card>

      <div className="space-y-4">
        {(consultationsQuery.data ?? []).map((consult) => {
          const patient = patientMap.get(consult.patient_id);
          const draft = replyById[consult.id] ?? "";
          const isInternal = internalById[consult.id] ?? false;

          return (
            <Card key={consult.id}>
              <CardHeader className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <CardTitle className="text-base">{consult.subject}</CardTitle>
                  <CardDescription>
                    Patient: {patient?.full_name ?? `#${consult.patient_id}`}
                  </CardDescription>
                </div>
                <div className="flex items-center gap-2">
                  <Badge
                    variant={
                      consult.status === "completed"
                        ? "success"
                        : consult.status === "pending_specialist"
                          ? "warning"
                          : "default"
                    }
                  >
                    {consult.status.replace("_", " ")}
                  </Badge>
                  {isStaff ? (
                    <Select
                      className="h-8 w-40 text-xs"
                      value={consult.status}
                      onChange={(e) =>
                        statusMutation.mutate({
                          id: consult.id,
                          status: e.target.value,
                        })
                      }
                    >
                      <option value="pending_specialist">pending_specialist</option>
                      <option value="awaiting_patient">awaiting_patient</option>
                      <option value="completed">completed</option>
                    </Select>
                  ) : null}
                </div>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="space-y-2">
                  {consult.messages.map((msg) => (
                    <div
                      key={msg.id}
                      className={`rounded-md border p-3 text-sm ${
                        msg.is_internal_note
                          ? "border-amber-200 bg-amber-50/70"
                          : "bg-muted/40"
                      }`}
                    >
                      <div className="mb-1 flex items-center justify-between text-xs text-muted-foreground">
                        <span className="font-medium text-foreground">
                          {msg.sender_role.replace("_", " ")}
                        </span>
                        {msg.is_internal_note ? (
                          <span className="inline-flex items-center gap-1 font-medium text-amber-800">
                            <Lock className="h-3 w-3" />
                            Internal Clinician Note
                          </span>
                        ) : null}
                      </div>
                      <p>{msg.body}</p>
                    </div>
                  ))}
                </div>

                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    if (!draft.trim()) return;
                    messageMutation.mutate({
                      consultationId: consult.id,
                      body: draft.trim(),
                      is_internal_note: isStaff ? isInternal : false,
                    });
                  }}
                  className="space-y-2"
                >
                  <Textarea
                    placeholder="Write an asynchronous reply..."
                    value={draft}
                    onChange={(e) =>
                      setReplyById((prev) => ({
                        ...prev,
                        [consult.id]: e.target.value,
                      }))
                    }
                  />
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    {isStaff ? (
                      <label className="flex items-center gap-2 text-xs text-muted-foreground">
                        <input
                          type="checkbox"
                          checked={isInternal}
                          onChange={(e) =>
                            setInternalById((prev) => ({
                              ...prev,
                              [consult.id]: e.target.checked,
                            }))
                          }
                        />
                        Internal clinician note (hidden from patient portal)
                      </label>
                    ) : (
                      <span />
                    )}
                    <Button
                      type="submit"
                      size="sm"
                      disabled={messageMutation.isPending || !draft.trim()}
                    >
                      <Send className="h-3.5 w-3.5" />
                      Send Reply
                    </Button>
                  </div>
                </form>
              </CardContent>
            </Card>
          );
        })}
      </div>
    </div>
  );
}
