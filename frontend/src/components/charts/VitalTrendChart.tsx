import { useState } from "react";

export interface TrendPoint {
  label: string;
  value: number;
  secondaryValue?: number | null;
  source: string;
  flagged: boolean;
}

interface VitalTrendChartProps {
  title: string;
  unit: string;
  points: TrendPoint[];
  primaryLabel?: string;
  secondaryLabel?: string;
  normalMin?: number;
  normalMax?: number;
}

export function VitalTrendChart({
  title,
  unit,
  points,
  primaryLabel = "Value",
  secondaryLabel = "Diastolic",
  normalMin,
  normalMax,
}: VitalTrendChartProps) {
  const [hoveredIdx, setHoveredIdx] = useState<number | null>(null);

  if (points.length === 0) {
    return (
      <div className="flex h-48 items-center justify-center rounded-md border border-dashed text-xs text-muted-foreground">
        No historical {title.toLowerCase()} readings yet.
      </div>
    );
  }

  const width = 640;
  const height = 220;
  const padX = 46;
  const padY = 24;
  const plotW = width - padX * 2;
  const plotH = height - padY * 2;

  const allValues = points.flatMap((p) =>
    p.secondaryValue != null ? [p.value, p.secondaryValue] : [p.value]
  );
  if (normalMin !== undefined) allValues.push(normalMin);
  if (normalMax !== undefined) allValues.push(normalMax);

  const rawMin = Math.min(...allValues);
  const rawMax = Math.max(...allValues);
  const span = Math.max(1, rawMax - rawMin);
  const yMin = rawMin - span * 0.12;
  const yMax = rawMax + span * 0.12;

  const getX = (idx: number) =>
    points.length === 1
      ? padX + plotW / 2
      : padX + (idx / (points.length - 1)) * plotW;

  const getY = (val: number) =>
    padY + plotH - ((val - yMin) / (yMax - yMin)) * plotH;

  const primaryPath = points
    .map((p, idx) => `${idx === 0 ? "M" : "L"} ${getX(idx)} ${getY(p.value)}`)
    .join(" ");

  const hasSecondary = points.some((p) => p.secondaryValue != null);
  const secondaryPath = hasSecondary
    ? points
        .filter((p) => p.secondaryValue != null)
        .map((p, idx) => {
          const origIdx = points.indexOf(p);
          return `${idx === 0 ? "M" : "L"} ${getX(origIdx)} ${getY(
            p.secondaryValue!
          )}`;
        })
        .join(" ")
    : "";

  const hovered = hoveredIdx !== null ? points[hoveredIdx] : null;

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
        <span className="font-medium">
          {title} ({unit})
        </span>
        {hovered ? (
          <span className="rounded bg-muted px-2 py-0.5 text-foreground">
            {hovered.label}:{" "}
            <strong>
              {hovered.value}
              {hovered.secondaryValue != null
                ? ` / ${hovered.secondaryValue}`
                : ""}{" "}
              {unit}
            </strong>{" "}
            ({hovered.source.replace("_", " ")})
          </span>
        ) : (
          <span className="text-muted-foreground">
            Hover points to inspect readings
          </span>
        )}
      </div>

      <div className="w-full overflow-x-auto rounded-md border bg-card p-2">
        <svg
          viewBox={`0 0 ${width} ${height}`}
          className="h-52 w-full min-w-[360px]"
          role="img"
          aria-label={`${title} trend chart`}
        >
          {/* Optional reference range band */}
          {normalMin !== undefined && normalMax !== undefined ? (
            <rect
              x={padX}
              y={getY(normalMax)}
              width={plotW}
              height={Math.max(2, getY(normalMin) - getY(normalMax))}
              fill="rgb(16 185 129 / 0.1)"
            />
          ) : null}

          {/* Horizontal grid lines */}
          {[0, 0.5, 1].map((t) => {
            const val = yMin + (yMax - yMin) * (1 - t);
            const y = padY + plotH * t;
            return (
              <g key={t}>
                <line
                  x1={padX}
                  y1={y}
                  x2={padX + plotW}
                  y2={y}
                  stroke="hsl(var(--border))"
                  strokeDasharray="3 3"
                />
                <text
                  x={padX - 6}
                  y={y + 4}
                  textAnchor="end"
                  fontSize="10"
                  fill="hsl(var(--muted-foreground))"
                >
                  {val.toFixed(val >= 20 ? 0 : 1)}
                </text>
              </g>
            );
          })}

          <path
            d={primaryPath}
            fill="none"
            stroke="hsl(var(--primary))"
            strokeWidth="2.5"
          />

          {secondaryPath ? (
            <path
              d={secondaryPath}
              fill="none"
              stroke="#0ea5e9"
              strokeWidth="2"
              strokeDasharray="4 3"
            />
          ) : null}

          {points.map((p, idx) => {
            const cx = getX(idx);
            const cy = getY(p.value);
            return (
              <g
                key={idx}
                className="cursor-pointer"
                onMouseEnter={() => setHoveredIdx(idx)}
                onMouseLeave={() => setHoveredIdx(null)}
              >
                <circle
                  cx={cx}
                  cy={cy}
                  r={hoveredIdx === idx ? 6 : 4}
                  fill={p.flagged ? "#ef4444" : "hsl(var(--primary))"}
                  stroke="#ffffff"
                  strokeWidth="1.5"
                />
                {p.secondaryValue != null ? (
                  <circle
                    cx={cx}
                    cy={getY(p.secondaryValue)}
                    r={hoveredIdx === idx ? 5 : 3.5}
                    fill="#0ea5e9"
                    stroke="#ffffff"
                    strokeWidth="1.5"
                  />
                ) : null}
                <text
                  x={cx}
                  y={height - 6}
                  textAnchor="middle"
                  fontSize="9"
                  fill="hsl(var(--muted-foreground))"
                >
                  {p.label}
                </text>
              </g>
            );
          })}
        </svg>
        <div className="mt-1 flex flex-wrap items-center gap-4 px-2 text-[11px] text-muted-foreground">
          <span className="inline-flex items-center gap-1">
            <span className="h-2 w-2 rounded-full bg-primary" /> {primaryLabel}
          </span>
          {hasSecondary ? (
            <span className="inline-flex items-center gap-1">
              <span className="h-2 w-2 rounded-full bg-sky-500" />{" "}
              {secondaryLabel}
            </span>
          ) : null}
          <span className="inline-flex items-center gap-1">
            <span className="h-2 w-2 rounded-full bg-red-500" /> Informational
            Threshold Flag
          </span>
        </div>
      </div>
    </div>
  );
}
