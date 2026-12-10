export const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type FlagT = { kind: string; severity: "high" | "medium"; detail: string };
export type Row = {
  id: number;
  name: string;
  sector: string;
  latest_month: string | null;
  revenue_inr: number | null;
  revenue_growth_pct: number | null;
  burn_inr: number | null;
  runway_months: number | null;
  headcount: number | null;
  flags: FlagT[];
  open_asks: number;
};
export type Point = { month: string; revenue_inr?: number; burn_inr?: number; cash_inr?: number; headcount?: number; customers?: number };
export type IntroT = { id: number; mentor: string; score: number; why: string; status: string };
export type CompanyT = {
  id: number;
  name: string;
  sector: string;
  founder_email: string;
  series: Point[];
  quotes: Record<string, string>;
  flags: FlagT[];
  asks: { id: number; category: string; text: string; quote: string; status: string; intros: IntroT[] }[];
  updates: { id: number; month: string | null; received_on: string; subject: string; highlights: string[]; status: string; error: string | null }[];
};
export type IntroRow = { id: number; company: string; company_id: number; ask: string; category: string; mentor: string; mentor_note: string; score: number; why: string; status: string };

async function handle<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let msg = `${res.status}`;
    try {
      const b = await res.json();
      msg = typeof b.detail === "string" ? b.detail : JSON.stringify(b.detail);
    } catch {}
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

export const getJSON = <T,>(p: string) => fetch(`${API}${p}`, { cache: "no-store" }).then((r) => handle<T>(r));
export const postJSON = <T,>(p: string, body?: unknown) =>
  fetch(`${API}${p}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: body === undefined ? undefined : JSON.stringify(body) }).then((r) => handle<T>(r));

export function lakh(n: number | null | undefined) {
  if (n == null) return "-";
  if (n >= 1e7) return `${(n / 1e7).toFixed(2)} Cr`;
  return `${(n / 1e5).toFixed(1)} L`;
}
