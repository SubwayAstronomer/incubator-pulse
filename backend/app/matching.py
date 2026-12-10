"""Matches a founder's ask to mentors.

Score = 2 for expertise matching the ask's category + 1 for sector + 0-1 for word overlap
between the ask and the mentor's note, minus mentors already at their monthly capacity.
Simple on purpose: the programme manager sees why each mentor was suggested and approves.
"""

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

WORD = re.compile(r"[a-z]{4,}")


@dataclass(frozen=True)
class Mentor:
    id: str
    name: str
    email: str
    expertise: tuple
    sectors: tuple
    note: str
    capacity_per_month: int


def load_mentors(path: Path) -> list[Mentor]:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))["mentors"]
    return [Mentor(m["id"], m["name"], m["email"], tuple(m["expertise"]), tuple(m["sectors"]), m.get("note", ""), int(m.get("capacity_per_month", 2))) for m in raw]


def match(category: str, ask_text: str, sector: str, mentors: list[Mentor], load: dict, k: int = 2) -> list[tuple[Mentor, float, str]]:
    """load: mentor id -> intros approved this month."""
    ask_words = set(WORD.findall(ask_text.lower()))
    scored = []
    for m in mentors:
        if load.get(m.id, 0) >= m.capacity_per_month:
            continue
        score, why = 0.0, []
        if category in m.expertise:
            score += 2
            why.append(f"expertise in {category}")
        if sector in m.sectors:
            score += 1
            why.append(f"works with {sector} startups")
        overlap = ask_words & set(WORD.findall(m.note.lower()))
        if overlap:
            score += min(1.0, len(overlap) / 3)
            why.append("note mentions " + ", ".join(sorted(overlap)[:3]))
        if score >= 2:
            scored.append((m, round(score, 2), "; ".join(why)))
    scored.sort(key=lambda t: -t[1])
    return scored[:k]
