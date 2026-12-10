"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { getJSON, IntroRow, postJSON } from "@/lib/api";

type Draft = { to: string; subject: string; body: string };

export default function Intros() {
  const [rows, setRows] = useState<IntroRow[]>([]);
  const [reviewer, setReviewer] = useState("");
  const [draft, setDraft] = useState<Draft | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const load = useCallback(() => {
    getJSON<IntroRow[]>("/intros").then(setRows).catch((e) => setErr(e.message));
  }, []);
  useEffect(() => {
    load();
    setReviewer(localStorage.getItem("reviewer") ?? "");
  }, [load]);

  async function decide(id: number, verb: "approve" | "decline") {
    localStorage.setItem("reviewer", reviewer);
    try {
      const r = await postJSON<{ email_draft: Draft | null }>(`/intros/${id}/${verb}`, { reviewer });
      setDraft(r.email_draft);
      load();
    } catch (e) {
      setErr((e as Error).message);
    }
  }

  return (
    <>
      <h1>Suggested mentor intros</h1>
      <p className="muted">Matched from founders&apos; asks against the mentor list. Nothing is sent: approving gives you a drafted intro email to send yourself.</p>
      <input placeholder="your name" value={reviewer} onChange={(e) => setReviewer(e.target.value)} />
      {err && <p className="error">{err}</p>}
      {draft && (
        <div className="card" style={{ margin: "12px 0" }}>
          <div className="muted">To: {draft.to}</div>
          <strong>{draft.subject}</strong>
          <pre style={{ whiteSpace: "pre-wrap", font: "inherit" }}>{draft.body}</pre>
          <a href={`mailto:${draft.to}?subject=${encodeURIComponent(draft.subject)}&body=${encodeURIComponent(draft.body)}`}>Open in mail app</a>
        </div>
      )}
      <table style={{ marginTop: 12 }}>
        <thead>
          <tr>
            <th>Startup and ask</th>
            <th>Mentor</th>
            <th>Why</th>
            <th />
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.id}>
              <td>
                <Link href={`/companies/${r.company_id}`}>{r.company}</Link> <span className="pill">{r.category}</span>
                <div>{r.ask}</div>
              </td>
              <td>
                {r.mentor}
                <div className="muted">{r.mentor_note}</div>
              </td>
              <td className="muted">{r.why}</td>
              <td>
                <div className="row">
                  <button disabled={!reviewer} onClick={() => decide(r.id, "approve")}>
                    Approve
                  </button>
                  <button className="secondary" disabled={!reviewer} onClick={() => decide(r.id, "decline")}>
                    Decline
                  </button>
                </div>
              </td>
            </tr>
          ))}
          {!rows.length && (
            <tr>
              <td colSpan={4} className="muted">
                No suggestions waiting.
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </>
  );
}
