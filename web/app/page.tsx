"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { getJSON, lakh, postJSON, Row } from "@/lib/api";

export default function Portfolio() {
  const [rows, setRows] = useState<Row[]>([]);
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => {
    getJSON<Row[]>("/portfolio").then(setRows).catch((e) => setMsg(e.message));
  }, []);
  useEffect(load, [load]);

  async function run() {
    setBusy(true);
    try {
      const r = await postJSON<Record<string, number>>("/run");
      setMsg(`Read ${r.read} new updates, ${r.failed} failed; ${r.flags} flags; ${r.intros} new intro suggestions.`);
      load();
    } catch (e) {
      setMsg((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const needs = rows.filter((r) => r.flags.length).length;

  return (
    <>
      <div className="row" style={{ justifyContent: "space-between" }}>
        <div>
          <h1>Portfolio</h1>
          <div className="muted">
            {rows.length} startups, {needs} need attention. Figures are the latest month each founder reported, in INR (L = lakh, Cr = crore).
          </div>
        </div>
        <button className="secondary" onClick={run} disabled={busy}>
          {busy ? "Reading..." : "Read new updates"}
        </button>
      </div>
      {msg && <p className="muted">{msg}</p>}
      <table style={{ marginTop: 12 }}>
        <thead>
          <tr>
            <th>Startup</th>
            <th>Month</th>
            <th className="num">Revenue</th>
            <th className="num">MoM</th>
            <th className="num">Burn</th>
            <th className="num">Runway (mo)</th>
            <th className="num">Team</th>
            <th>Needs attention</th>
            <th className="num">Open asks</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.id}>
              <td>
                <Link href={`/companies/${r.id}`}>{r.name}</Link>
                <div className="muted">{r.sector}</div>
              </td>
              <td>{r.latest_month ?? "-"}</td>
              <td className="num">{lakh(r.revenue_inr)}</td>
              <td className="num" style={{ color: (r.revenue_growth_pct ?? 0) < 0 ? "var(--bad)" : undefined }}>
                {r.revenue_growth_pct == null ? "-" : `${r.revenue_growth_pct > 0 ? "+" : ""}${r.revenue_growth_pct}%`}
              </td>
              <td className="num">{lakh(r.burn_inr)}</td>
              <td className="num">{r.runway_months ?? "-"}</td>
              <td className="num">{r.headcount ?? "-"}</td>
              <td>
                {r.flags.map((f) => (
                  <div key={f.kind} title={f.detail}>
                    <span className={`pill ${f.severity === "high" ? "bad" : "warn"}`}>{f.kind.replaceAll("_", " ")}</span> <span className="muted">{f.detail}</span>
                  </div>
                ))}
              </td>
              <td className="num">{r.open_asks || ""}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}
