import { FormEvent, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, AlertTriangle, HeartPulse, Plus } from "lucide-react";

import {
  VitalTrendChart,
  type TrendPoint,
} from "@/components/charts/VitalTrendChart";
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
import { api, type VitalSign } from "@/lib/api";

type ChartMetric =
  | "bp"
  | "heart_rate"
  | "temperature_c"
  | "spo2"
  | "respiratory_rate"
  | "blood_glucose_mg_dl";

function buildTrendPoints(
  readings: VitalSign[],
  metric: ChartMetric
): TrendPoint[] {
  const out: TrendPoint[] = [];
  for (const r of readings) {
    const label = new Date(r.measured_at).toLocaleDateString(undefined, {
      month: "short",
      day: "numeric",
    });
    const flagged = r.abnormal_flags.length > 0;
    if (metric === "bp" && r.bp_systolic != null) {
      out.push({
        label,
        value: r.bp_systolic,
        secondaryValue: r.bp_diastolic,
        source: r.source,
        flagged,
      });
    } else if (metric !== "bp" && r[metric] != null) {
      out.push({
        label,
        value: Number(r[metric]),
        source: r.source,
        flagged,
      });
    }
  }
  return out;
}

export function VitalsPage() {
  const { session, hasRole } = useAuth();
  const queryClient = useQueryClient();
  const isPatient = hasRole("patient");

  const [patientId, setPatientId] = useState("");
  const [source, setSource] = useState<"patient_reported" | "clinician_measured">(
    isPatient ? "patient_reported" : "clinician_measured"
  );
  const [measuredAt, setMeasuredAt] = useState("");
  const [temp, setTemp] = useState("");
  const [tempUnit, setTempUnit] = useState<"C" | "F">("C");
  const [heartRate, setHeartRate] = useState("");
  const [bpSys, setBpSys] = useState("");
  const [bpDia, setBpDia] = useState("");
  const [respRate, setRespRate] = useState("");
  const [spo2, setSpo2] = useState("");
  const [glucose, setGlucose] = useState("");
  const [glucoseUnit, setGlucoseUnit] = useState<"mg_dl" | "mmol_l">("mg_dl");
  const [heightCm, setHeightCm] = useState("");
  const [weightKg, setWeightKg] = useState("");
  const [notes, setNotes] = useState("");
  const [validationError, setValidationError] = useState<string | null>(null);
  const [activeMetric, setActiveMetric] = useState<ChartMetric>("bp");

  const patientsQuery = useQuery({
    queryKey: ["patients"],
    queryFn: api.listPatients,
  });

  const patients = patientsQuery.data ?? [];
  const effectivePatientId =
    patientId || (patients.length > 0 ? String(patients[0].id) : "");

  const trendsQuery = useQuery({
    queryKey: ["vital-trends", effectivePatientId],
    queryFn: () => api.getPatientVitalTrends(Number(effectivePatientId)),
    enabled: Boolean(effectivePatientId),
  });

  const submitMutation = useMutation({
    mutationFn: api.submitVitalSign,
    onSuccess: () => {
      setTemp("");
      setHeartRate("");
      setBpSys("");
      setBpDia("");
      setRespRate("");
      setSpo2("");
      setGlucose("");
      setHeightCm("");
      setWeightKg("");
      setNotes("");
      queryClient.invalidateQueries({
        queryKey: ["vital-trends", effectivePatientId],
      });
    },
  });

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    setValidationError(null);
    if (!effectivePatientId) return;

    const sys = bpSys ? Number(bpSys) : undefined;
    const dia = bpDia ? Number(bpDia) : undefined;
    if (sys !== undefined && dia !== undefined && dia >= sys) {
      setValidationError(
        "Diastolic BP must be lower than systolic BP."
      );
      return;
    }

    const hasAny = [
      temp,
      heartRate,
      bpSys,
      bpDia,
      respRate,
      spo2,
      glucose,
      heightCm,
      weightKg,
    ].some((v) => v.trim() !== "");
    if (!hasAny) {
      setValidationError("Enter at least one vital sign measurement.");
      return;
    }

    submitMutation.mutate({
      patient_id: Number(effectivePatientId),
      source: isPatient ? "patient_reported" : source,
      measured_at: measuredAt ? new Date(measuredAt).toISOString() : undefined,
      temperature: temp ? Number(temp) : undefined,
      temperature_unit: tempUnit,
      heart_rate: heartRate ? Number(heartRate) : undefined,
      bp_systolic: sys,
      bp_diastolic: dia,
      respiratory_rate: respRate ? Number(respRate) : undefined,
      spo2: spo2 ? Number(spo2) : undefined,
      blood_glucose: glucose ? Number(glucose) : undefined,
      glucose_unit: glucoseUnit,
      height_cm: heightCm ? Number(heightCm) : undefined,
      weight_kg: weightKg ? Number(weightKg) : undefined,
      notes: notes.trim() || undefined,
    });
  };

  const readings = trendsQuery.data?.readings ?? [];
  const reversedReadings = [...readings].reverse();

  const chartConfig: Record<
    ChartMetric,
    {
      title: string;
      unit: string;
      primaryLabel: string;
      normalMin?: number;
      normalMax?: number;
    }
  > = {
    bp: {
      title: "Blood Pressure",
      unit: "mmHg",
      primaryLabel: "Systolic",
      normalMin: 90,
      normalMax: 139,
    },
    heart_rate: {
      title: "Heart Rate",
      unit: "bpm",
      primaryLabel: "Heart Rate",
      normalMin: 50,
      normalMax: 100,
    },
    temperature_c: {
      title: "Body Temperature",
      unit: "°C",
      primaryLabel: "Temp (°C)",
      normalMin: 35.5,
      normalMax: 37.9,
    },
    spo2: {
      title: "Oxygen Saturation",
      unit: "%",
      primaryLabel: "SpO2",
      normalMin: 94,
      normalMax: 100,
    },
    respiratory_rate: {
      title: "Respiratory Rate",
      unit: "/min",
      primaryLabel: "Resp Rate",
      normalMin: 10,
      normalMax: 22,
    },
    blood_glucose_mg_dl: {
      title: "Blood Glucose",
      unit: "mg/dL",
      primaryLabel: "Glucose",
      normalMin: 70,
      normalMax: 179,
    },
  };

  const cfg = chartConfig[activeMetric];

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">
            Vital Signs & Longitudinal Trends
          </h1>
          <p className="text-sm text-muted-foreground">
            Record patient-reported or clinician-measured vitals, preserve full history, and inspect trends.
          </p>
        </div>
        <div className="w-full sm:w-64">
          <Select
            value={effectivePatientId}
            onChange={(e) => setPatientId(e.target.value)}
            disabled={isPatient && patients.length <= 1}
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
        </div>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <HeartPulse className="h-4 w-4 text-primary" />
            Record Vital Signs
          </CardTitle>
          <CardDescription>
            Readings are append-only to preserve historical trends for{" "}
            {session?.clinic.name}.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {validationError || submitMutation.error ? (
            <div className="mb-3 rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">
              {validationError ?? (submitMutation.error as Error).message}
            </div>
          ) : null}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="grid gap-3 sm:grid-cols-3">
              <div>
                <label className="mb-1 block text-xs text-muted-foreground">
                  Measurement Source
                </label>
                <Select
                  value={isPatient ? "patient_reported" : source}
                  disabled={isPatient}
                  onChange={(e) =>
                    setSource(
                      e.target.value as
                        | "patient_reported"
                        | "clinician_measured"
                    )
                  }
                >
                  <option value="clinician_measured">Clinician Measured</option>
                  <option value="patient_reported">Patient Reported</option>
                </Select>
              </div>
              <div className="sm:col-span-2">
                <label className="mb-1 block text-xs text-muted-foreground">
                  Measured At (defaults to current time)
                </label>
                <Input
                  type="datetime-local"
                  value={measuredAt}
                  onChange={(e) => setMeasuredAt(e.target.value)}
                />
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-4">
              <div className="flex gap-1.5">
                <Input
                  type="number"
                  step="0.1"
                  placeholder="Temp"
                  value={temp}
                  onChange={(e) => setTemp(e.target.value)}
                />
                <Select
                  className="w-20"
                  value={tempUnit}
                  onChange={(e) => setTempUnit(e.target.value as "C" | "F")}
                >
                  <option value="C">°C</option>
                  <option value="F">°F</option>
                </Select>
              </div>
              <Input
                type="number"
                placeholder="Heart Rate (bpm)"
                value={heartRate}
                onChange={(e) => setHeartRate(e.target.value)}
              />
              <Input
                type="number"
                placeholder="BP Systolic (mmHg)"
                value={bpSys}
                onChange={(e) => setBpSys(e.target.value)}
              />
              <Input
                type="number"
                placeholder="BP Diastolic (mmHg)"
                value={bpDia}
                onChange={(e) => setBpDia(e.target.value)}
              />
              <Input
                type="number"
                placeholder="Resp Rate (/min)"
                value={respRate}
                onChange={(e) => setRespRate(e.target.value)}
              />
              <Input
                type="number"
                placeholder="SpO2 (%)"
                value={spo2}
                onChange={(e) => setSpo2(e.target.value)}
              />
              <div className="flex gap-1.5 sm:col-span-2">
                <Input
                  type="number"
                  step="0.1"
                  placeholder="Blood Glucose"
                  value={glucose}
                  onChange={(e) => setGlucose(e.target.value)}
                />
                <Select
                  className="w-28"
                  value={glucoseUnit}
                  onChange={(e) =>
                    setGlucoseUnit(e.target.value as "mg_dl" | "mmol_l")
                  }
                >
                  <option value="mg_dl">mg/dL</option>
                  <option value="mmol_l">mmol/L</option>
                </Select>
              </div>
              <Input
                type="number"
                step="0.1"
                placeholder="Height (cm)"
                value={heightCm}
                onChange={(e) => setHeightCm(e.target.value)}
              />
              <Input
                type="number"
                step="0.1"
                placeholder="Weight (kg)"
                value={weightKg}
                onChange={(e) => setWeightKg(e.target.value)}
              />
              <Input
                className="sm:col-span-2"
                placeholder="Optional measurement notes..."
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
              />
            </div>

            <Button
              type="submit"
              disabled={submitMutation.isPending || !effectivePatientId}
            >
              <Plus className="h-4 w-4" />
              {submitMutation.isPending
                ? "Recording Reading..."
                : "Save Vital Sign Reading"}
            </Button>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <CardTitle className="flex items-center gap-2 text-base">
                <Activity className="h-4 w-4 text-primary" />
                Vital Signs Trend Chart
              </CardTitle>
              <CardDescription>
                {trendsQuery.data?.total_readings ?? 0} total historical readings ·{" "}
                {trendsQuery.data?.flagged_readings ?? 0} with informational threshold flags
              </CardDescription>
            </div>
            <div className="flex flex-wrap gap-1.5 text-xs">
              {(
                [
                  ["bp", "BP"],
                  ["heart_rate", "HR"],
                  ["temperature_c", "Temp"],
                  ["spo2", "SpO2"],
                  ["respiratory_rate", "Resp"],
                  ["blood_glucose_mg_dl", "Glucose"],
                ] as const
              ).map(([key, label]) => (
                <button
                  key={key}
                  type="button"
                  onClick={() => setActiveMetric(key)}
                  className={`rounded-md border px-2.5 py-1 font-medium ${
                    activeMetric === key
                      ? "bg-primary text-primary-foreground"
                      : "bg-card text-muted-foreground hover:bg-accent"
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>
        </CardHeader>
        <CardContent>
          <VitalTrendChart
            title={cfg.title}
            unit={cfg.unit}
            primaryLabel={cfg.primaryLabel}
            normalMin={cfg.normalMin}
            normalMax={cfg.normalMax}
            points={buildTrendPoints(readings, activeMetric)}
          />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Historical Readings</CardTitle>
          <CardDescription>
            Informational threshold flags highlight out-of-range readings without diagnosing diseases.
          </CardDescription>
        </CardHeader>
        <CardContent className="divide-y">
          {reversedReadings.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              No vital signs recorded for this patient yet.
            </p>
          ) : (
            reversedReadings.map((v) => (
              <div key={v.id} className="space-y-2 py-3 first:pt-0 last:pb-0">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2 text-xs">
                    <span className="font-semibold text-foreground">
                      {new Date(v.measured_at).toLocaleString()}
                    </span>
                    <Badge variant="outline">
                      {v.source.replace("_", " ")}
                    </Badge>
                    {v.bmi ? <Badge variant="secondary">BMI {v.bmi}</Badge> : null}
                  </div>
                  <div className="text-xs text-muted-foreground">
                    {v.temperature_c != null ? `Temp ${v.temperature_c}°C · ` : ""}
                    {v.heart_rate != null ? `HR ${v.heart_rate} bpm · ` : ""}
                    {v.bp_systolic != null
                      ? `BP ${v.bp_systolic}/${v.bp_diastolic ?? "-"} · `
                      : ""}
                    {v.spo2 != null ? `SpO2 ${v.spo2}% · ` : ""}
                    {v.respiratory_rate != null
                      ? `RR ${v.respiratory_rate}/min · `
                      : ""}
                    {v.blood_glucose_mg_dl != null
                      ? `Glucose ${v.blood_glucose_mg_dl} mg/dL`
                      : ""}
                  </div>
                </div>

                {v.abnormal_flags.length > 0 ? (
                  <div className="space-y-1">
                    <div className="flex flex-wrap gap-1.5">
                      {v.abnormal_flags.map((flag, idx) => (
                        <span
                          key={idx}
                          className="inline-flex items-center gap-1 rounded bg-amber-50 px-2 py-0.5 text-xs font-medium text-amber-800"
                        >
                          <AlertTriangle className="h-3 w-3" />
                          {flag}
                        </span>
                      ))}
                    </div>
                    {v.warning_disclaimer ? (
                      <p className="text-[11px] italic text-muted-foreground">
                        {v.warning_disclaimer}
                      </p>
                    ) : null}
                  </div>
                ) : null}
                {v.notes ? (
                  <p className="text-xs text-muted-foreground">{v.notes}</p>
                ) : null}
              </div>
            ))
          )}
        </CardContent>
      </Card>
    </div>
  );
}
