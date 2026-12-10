"use client";

import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { CompanyT, getJSON, lakh, Point } from "@/lib/api";

const SERIES: { key: keyof Point; label: string; color: string }[] = [
  { key: "revenue_inr", label: "Revenue", color: "#2f5bd3" },
  { key: "burn_inr", label: "Burn", color: "#b3261e" },
];

function Chart({ points }: { points: Point[] }) {
  const W = 640, H = 220, L = 56, R = 16, T = 16, B = 28;
  const vals = points.flatMap((p) => SERIES.map((s) => p[s.key] as number | undefined).filter((v): v is number => v != null));
  if (points.length < 2 || !vals.length) return <p className="muted">Not enough months to chart yet.</p>;
  const max = Math.max(...vals) * 1.1;
  const x = (i: number) => L + (i * (W - L - R)) / (points.length - 1);
  const y = (v: number) => T + (H - T - B) * (1 - v / max);
  const ticks = [0, max / 2, max];
  return (
    <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label="Monthly revenue and burn">
      {ticks.map((t) => (
        <g key={t}>
          <line x1={L} x2={W - R} y1={y(t)} y2={y(t)} stroke="#dfe3e8" />
          <text x={L - 6} y={y(t) + 4} fontSize="11" textAnchor="end" fill="#5d6875">
            {lakh(t)}
          </text>
        </g>
      ))}
      {points.map((p, i) => (
        <text key={p.month} x={x(i)} y={H - 8} fontSize="11" textAnchor="middle" fill="#5d6875">
          {p.month.slice(2)}
        </text>
      ))}
      {SERIES.map((s) => {
        const pts = points.map((p, i) => [i, p[s.key] as number | undefined] as const).filter(([, v]) => v != null);
        return (
          <g key={s.key}>
            <polyline fill="none" stroke={s.color} strokeWidth="2" points={pts.map(([i, v]) => `${x(i)},${y(v as number)}`).join(" ")} />
            {pts.map(([i, v]) => (
              <circle key={i} cx={x(i)} cy={y(v as number)} r="3" fill={s.color} />
            ))}
            {pts.length > 0 && (
              <text x={x(pts[pts.length - 1][0]) + 4} y={y(pts[pts.length - 1][1] as number) - 6} fontSize="11" fill={s.color}>
                {s.label}
              </text>
            )}
          </g>
        );
      })}
    </svg>
  );
}

export default function CompanyPage() {
  const { id } = useParams<{ id: string }>();
  const [c, setC] = useState<CompanyT | null>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    getJSON<CompanyT>(`/companies/${id}`).then(setC).catch((e) => setErr(e.message));
  }, [id]);

  if (!c) return <p className="muted">{err ?? "Loading..."}</p>;
  const metrics: { key: keyof Point; label: string; fmt: (n: number) => string }[] = [
    { key: "revenue_inr", label: "Revenue", fmt: lakh },
    { key: "burn_inr", label: "Burn", fmt: lakh },
    { key: "cash_inr", label: "Cash", fmt: lakh },
    { key: "headcount", label: "Team", fmt: (n) => String(n) },
  ];

  return (
    <>
      <h1>{c.name}</h1>
      <div className="muted">
        {c.sector} . {c.founder_email}
      </div>
      {c.flags.map((f) => (
        <p key={f.kind}>
          <span className={`pill ${f.severity === "high" ? "bad" : "warn"}`}>{f.kind.replaceAll("_", " ")}</span> {f.detail}
        </p>
      ))}

      <h2>Revenue and burn by month (INR)</h2>
      <div className="card">
        <Chart points={c.series} />
      </div>

      <h2>Reported figures</h2>
      <table>
        <thead>
          <tr>
            <th>Month</th>
            {metrics.map((m) => (
              <th key={m.key} className="num">
                {m.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {[...c.series].reverse().map((p) => (
            <tr key={p.month}>
              <td>{p.month}</td>
              {metrics.map((m) => (
                <td key={m.key} className="num" title={c.quotes[`${p.month}|${m.key}`] ?? ""}>
                  {p[m.key] == null ? "-" : m.fmt(p[m.key] as number)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      <p className="muted">Hover a figure to see the founder&apos;s words it was taken from.</p>

      <h2>Asks</h2>
      {c.asks.map((a) => (
        <div className="card" key={a.id} style={{ marginBottom: 8 }}>
          <span className="pill">{a.category}</span> <strong>{a.text}</strong> <span className="muted">({a.status})</span>
          <blockquote>{a.quote}</blockquote>
          {a.intros.map((i) => (
            <div key={i.id} className="muted">
              Suggested: {i.mentor} ({i.why}) - {i.status}
            </div>
          ))}
        </div>
      ))}
      {!c.asks.length && <p className="muted">No asks yet.</p>}

      <h2>Updates</h2>
      <table>
        <tbody>
          {c.updates.map((u) => (
            <tr key={u.id}>
              <td>{u.received_on}</td>
              <td>{u.subject}</td>
              <td>{u.status === "failed" ? <span className="error">{u.error}</span> : u.highlights.join("; ")}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}
