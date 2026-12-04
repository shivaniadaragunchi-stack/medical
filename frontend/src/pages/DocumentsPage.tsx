import { FormEvent, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, Eye, FileUp, ShieldCheck, X } from "lucide-react";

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
import { api, type DiagnosticDocument } from "@/lib/api";

export function DocumentsPage() {
  const queryClient = useQueryClient();
  const [patientId, setPatientId] = useState("");
  const [category, setCategory] = useState("lab_report");
  const [notes, setNotes] = useState("");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [previewState, setPreviewState] = useState<{
    doc: DiagnosticDocument;
    blobUrl: string;
    contentType: string;
  } | null>(null);

  const patientsQuery = useQuery({
    queryKey: ["patients"],
    queryFn: api.listPatients,
  });

  const docsQuery = useQuery({
    queryKey: ["documents"],
    queryFn: () => api.listDocuments(),
  });

  const uploadMutation = useMutation({
    mutationFn: api.uploadDocument,
    onSuccess: () => {
      setNotes("");
      setSelectedFile(null);
      queryClient.invalidateQueries({ queryKey: ["documents"] });
    },
  });

  const patients = patientsQuery.data ?? [];
  const effectivePatientId =
    patientId || (patients.length > 0 ? String(patients[0].id) : "");
  const patientMap = new Map(patients.map((p) => [p.id, p]));

  const handleUpload = (e: FormEvent) => {
    e.preventDefault();
    setActionError(null);
    if (!effectivePatientId || !selectedFile) return;

    const lower = selectedFile.name.toLowerCase();
    if (
      !lower.endsWith(".pdf") &&
      !lower.endsWith(".jpg") &&
      !lower.endsWith(".jpeg") &&
      !lower.endsWith(".png")
    ) {
      setActionError("Only PDF, JPG, and PNG diagnostic reports are permitted.");
      return;
    }

    const formData = new FormData();
    formData.append("patient_id", effectivePatientId);
    formData.append("category", category);
    if (notes.trim()) formData.append("notes", notes.trim());
    formData.append("file", selectedFile);
    uploadMutation.mutate(formData);
  };

  const closePreview = () => {
    if (previewState) {
      URL.revokeObjectURL(previewState.blobUrl);
      setPreviewState(null);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">
          Secure Diagnostic Report Vault
        </h1>
        <p className="text-sm text-muted-foreground">
          Private tenant-isolated storage for verified PDF, JPG, and PNG reports with malware scanning, consent checks, and access audit logs.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Upload Diagnostic Report</CardTitle>
          <CardDescription>
            Files undergo magic-byte MIME verification and security scanning; never exposed via public URLs.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {actionError || uploadMutation.error ? (
            <div className="mb-3 rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">
              {actionError ?? (uploadMutation.error as Error).message}
            </div>
          ) : null}
          <form onSubmit={handleUpload} className="grid gap-3 sm:grid-cols-2">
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
            <Select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
            >
              <option value="lab_report">Lab Report</option>
              <option value="imaging">Imaging / Radiology</option>
              <option value="ecg">ECG / Cardiac Trace</option>
              <option value="referral">Referral Summary</option>
              <option value="other">Other</option>
            </Select>
            <Input
              placeholder="Optional document notes..."
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
            />
            <Input
              type="file"
              accept=".pdf,.png,.jpg,.jpeg"
              onChange={(e) => setSelectedFile(e.target.files?.[0] ?? null)}
              required
            />
            <div className="sm:col-span-2">
              <Button
                type="submit"
                disabled={
                  uploadMutation.isPending || !effectivePatientId || !selectedFile
                }
              >
                <FileUp className="h-4 w-4" />
                {uploadMutation.isPending
                  ? "Scanning & Uploading..."
                  : "Upload Verified Report"}
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Stored Diagnostic Reports</CardTitle>
        </CardHeader>
        <CardContent>
          {docsQuery.isLoading ? (
            <p className="text-sm text-muted-foreground">
              Loading diagnostic reports...
            </p>
          ) : (docsQuery.data ?? []).length === 0 ? (
            <p className="text-sm text-muted-foreground">
              No diagnostic documents uploaded in this clinic yet.
            </p>
          ) : (
            <div className="divide-y">
              {(docsQuery.data ?? []).map((doc) => {
                const patient = patientMap.get(doc.patient_id);
                return (
                  <div
                    key={doc.id}
                    className="flex flex-col justify-between gap-3 py-3 first:pt-0 last:pb-0 sm:flex-row sm:items-center"
                  >
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-medium">{doc.filename}</span>
                        <Badge variant="outline">{doc.category}</Badge>
                        <Badge variant="secondary">
                          {(doc.size_bytes / 1024).toFixed(1)} KB
                        </Badge>
                        <Badge variant="success">
                          Scan: {doc.scan_status}
                        </Badge>
                      </div>
                      <p className="text-xs text-muted-foreground">
                        Patient: {patient?.full_name ?? `#${doc.patient_id}`}
                        {doc.uploaded_by_name
                          ? ` · Uploaded by: ${doc.uploaded_by_name}`
                          : ""}{" "}
                        · SHA-256:{" "}
                        <code className="inline-flex items-center gap-1">
                          <ShieldCheck className="inline h-3 w-3 text-emerald-600" />
                          {doc.sha256_checksum.slice(0, 16)}…
                        </code>
                      </p>
                      {doc.notes ? (
                        <p className="text-xs text-muted-foreground">
                          {doc.notes}
                        </p>
                      ) : null}
                    </div>
                    <div className="flex items-center gap-2">
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={async () => {
                          setActionError(null);
                          try {
                            const { blobUrl, contentType } =
                              await api.fetchDocumentPreviewUrl(doc.id);
                            setPreviewState({ doc, blobUrl, contentType });
                          } catch (err) {
                            setActionError((err as Error).message);
                          }
                        }}
                      >
                        <Eye className="h-4 w-4" />
                        Preview
                      </Button>
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={async () => {
                          setActionError(null);
                          try {
                            await api.downloadDocumentBlob(doc.id, doc.filename);
                          } catch (err) {
                            setActionError((err as Error).message);
                          }
                        }}
                      >
                        <Download className="h-4 w-4" />
                        Download
                      </Button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </CardContent>
      </Card>

      {previewState ? (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4"
          role="dialog"
          aria-modal="true"
        >
          <div className="flex max-h-[90vh] w-full max-w-4xl flex-col overflow-hidden rounded-lg border bg-card shadow-xl">
            <div className="flex items-center justify-between border-b px-4 py-3">
              <div>
                <h2 className="text-sm font-semibold">
                  {previewState.doc.filename}
                </h2>
                <p className="text-xs text-muted-foreground">
                  Authenticated inline preview ({previewState.contentType})
                </p>
              </div>
              <Button variant="ghost" size="sm" onClick={closePreview}>
                <X className="h-4 w-4" />
              </Button>
            </div>
            <div className="flex-1 overflow-auto bg-muted/30 p-4">
              {previewState.contentType === "application/pdf" ? (
                <iframe
                  title={previewState.doc.filename}
                  src={previewState.blobUrl}
                  className="h-[70vh] w-full rounded border bg-white"
                />
              ) : (
                <img
                  src={previewState.blobUrl}
                  alt={previewState.doc.filename}
                  className="mx-auto max-h-[70vh] rounded border object-contain"
                />
              )}
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}
