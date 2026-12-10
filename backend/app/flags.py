"""Who needs attention. Deterministic rules over the metric time series, so a flag can always
be explained by the numbers behind it."""

from dataclasses import dataclass
from datetime import date
from pathlib import Path

import yaml


@dataclass
class FlagResult:
    kind: str
    severity: str
    detail: str


def load_rules(path: Path) -> dict:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def _series(series: dict, name: str) -> list[tuple[str, float]]:
    return sorted((m, v[name]) for m, v in series.items() if name in v)


def evaluate(series: dict, last_update: date | None, today: date, rules: dict) -> list[FlagResult]:
    """series: {YYYY-MM: {metric: value}}"""
    flags = []

    burns = _series(series, "burn_inr")
    cash = _series(series, "cash_inr")
    if cash and burns:
        recent = [v for _, v in burns[-3:]]
        avg_burn = sum(recent) / len(recent)
        if avg_burn > 0:
            runway = cash[-1][1] / avg_burn
            if runway < rules["runway_months_below"]:
                flags.append(FlagResult("low_runway", "high" if runway < 3 else "medium", f"{runway:.1f} months of runway: cash Rs {cash[-1][1]:,.0f} ({cash[-1][0]}) / average burn Rs {avg_burn:,.0f} over {len(recent)} months"))

    rev = _series(series, "revenue_inr")
    if len(rev) >= 2:
        (m0, v0), (m1, v1) = rev[-2], rev[-1]
        if v0 > 0 and (v0 - v1) / v0 * 100 >= rules["revenue_drop_pct"]:
            flags.append(FlagResult("revenue_drop", "high", f"revenue fell {(v0 - v1) / v0 * 100:.0f}% from {m0} (Rs {v0:,.0f}) to {m1} (Rs {v1:,.0f})"))
    n = rules["revenue_flat_months"]
    if len(rev) >= n + 1:
        window = rev[-(n + 1):]
        growth = [(b[1] - a[1]) / a[1] * 100 if a[1] else 0 for a, b in zip(window, window[1:])]
        if all(abs(g) < rules["flat_growth_pct"] for g in growth):
            flags.append(FlagResult("revenue_flat", "medium", f"revenue flat for {n} months ({', '.join(f'{g:+.1f}%' for g in growth)})"))

    k = rules["burn_outpacing_months"]
    if len(rev) >= k + 1 and len(burns) >= k + 1:
        rmap, bmap = dict(rev), dict(burns)
        months = sorted(set(rmap) & set(bmap))[-(k + 1):]
        if len(months) == k + 1:
            out = 0
            for a, b in zip(months, months[1:]):
                rg = (rmap[b] - rmap[a]) / rmap[a] if rmap[a] else 0
                bg = (bmap[b] - bmap[a]) / bmap[a] if bmap[a] else 0
                out += bg > rg
            if out == k:
                flags.append(FlagResult("burn_outpacing", "medium", f"burn grew faster than revenue in each of the last {k} months"))

    if last_update is not None and (today - last_update).days > rules["silent_days"]:
        flags.append(FlagResult("silent", "medium", f"no update for {(today - last_update).days} days (last on {last_update})"))
    return flags
