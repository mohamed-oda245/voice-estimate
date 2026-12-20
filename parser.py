#!/usr/bin/env python3
"""Voice note to a line-item estimate, the deterministic half.

A technician talks for twenty seconds on the lift. This turns that transcript into one line
per problem, with a severity, a price, and a customer-approval state per line.

It is rule-based on purpose. Turning free-form speech into structured items is where a model
belongs, and a model needs a key we do not hold. So this file does the part that does not need
one, and says plainly where the model would go.

Input: a transcript string, and a price book.
Output: items, each with severity, price, and a status the customer can act on.
"""
from __future__ import annotations
import re
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta, timezone

# Severity words, strongest first. The technician's own words decide the colour.
RED_WORDS = ["worn", "worn out", "leaking", "leak", "cracked", "crack", "broken", "fails", "failed",
             "unsafe", "dangerous", "metal on metal", "no tread", "burst", "overheating", "smoke"]
YELLOW_WORDS = ["due", "soon", "wearing", "low", "weak", "dirty", "noisy", "slight", "getting low",
                "recommend", "should"]
GREEN_WORDS = ["fine", "ok", "okay", "good", "healthy", "plenty", "no issue", "checks out"]

# Part vocabulary for matching the price book. Order matters: longer phrases first.
PARTS = [
    "front brake pads", "rear brake pads", "brake pads", "brake discs", "brake fluid",
    "oil change", "engine oil", "air filter", "cabin filter", "fuel filter",
    "front tyre", "rear tyre", "tyre", "wheel alignment", "battery", "alternator",
    "timing belt", "serpentine belt", "coolant", "radiator", "shock absorber", "suspension",
    "wiper blades", "spark plugs", "clutch", "exhaust",
]

PRICE_BOOK = {
    "front brake pads": 1200, "rear brake pads": 1100, "brake pads": 1150, "brake discs": 2400,
    "brake fluid": 350, "oil change": 850, "engine oil": 850, "air filter": 250,
    "cabin filter": 300, "fuel filter": 600, "front tyre": 900, "rear tyre": 850,
    "tyre": 880, "wheel alignment": 400, "battery": 1800, "alternator": 3200,
    "timing belt": 2800, "serpentine belt": 700, "coolant": 300, "radiator": 2600,
    "shock absorber": 1500, "suspension": 1900, "wiper blades": 200, "spark plugs": 800,
    "clutch": 4500, "exhaust": 2200,
}

ADVISOR_LIMIT = 500.0      # above this the advisor approves before the customer sees it
NUDGE_AFTER = timedelta(minutes=45)
CALLBACK_AFTER = timedelta(days=30)


@dataclass
class Item:
    part: str
    phrase: str
    severity: str           # red | yellow | green
    price: float | None
    status: str = "pending"  # pending | approved | declined | advisor_review

    @property
    def billable(self) -> bool:
        return self.severity in {"red", "yellow"} and bool(self.price)


@dataclass
class Estimate:
    items: list[Item] = field(default_factory=list)
    created_at: datetime | None = None
    nudged_at: datetime | None = None
    callback_due: datetime | None = None

    @property
    def total(self) -> float:
        # advisor_review is an approved line waiting for the advisor's tap, so it counts
        return sum(i.price for i in self.items
                   if i.status in {"approved", "advisor_review"} and i.billable)

    @property
    def needs_advisor(self) -> bool:
        return self.total > ADVISOR_LIMIT


def split_clauses(text: str) -> list[str]:
    parts = re.split(r"[.;\n]|,\s*(?=[a-z])| and (?=[a-z])", text.lower())
    return [p.strip(" .") for p in parts if p and p.strip(" .")]


def severity_of(clause: str) -> str:
    for w in RED_WORDS:
        if w in clause:
            return "red"
    for w in GREEN_WORDS:
        if w in clause:
            return "green"
    for w in YELLOW_WORDS:
        if w in clause:
            return "yellow"
    return "yellow"          # mentioned at all means worth a look


def part_of(clause: str) -> str | None:
    for p in PARTS:
        if p in clause:
            return p
    return None


def parse(transcript: str, price_book: dict = PRICE_BOOK, now: datetime | None = None) -> Estimate:
    est = Estimate(created_at=now or datetime.now(timezone.utc))
    seen = set()
    for clause in split_clauses(transcript):
        part = part_of(clause)
        if not part or part in seen:
            continue
        seen.add(part)
        sev = severity_of(clause)
        est.items.append(Item(part=part, phrase=clause, severity=sev,
                              price=price_book.get(part)))
    return est


def approve_line(est: Estimate, part: str, approve: bool = True) -> Estimate:
    for i in est.items:
        if i.part == part:
            i.status = "approved" if approve else "declined"
            if not approve:
                est.callback_due = (est.created_at or datetime.now(timezone.utc)) + CALLBACK_AFTER
    # once the approved total crosses the limit, every approved line waits for the advisor
    if est.needs_advisor:
        for i in est.items:
            if i.status == "approved":
                i.status = "advisor_review"
    return est


def advisor_approve(est: Estimate) -> Estimate:
    for i in est.items:
        if i.status == "advisor_review":
            i.status = "approved"
    return est


def due_actions(est: Estimate, now: datetime) -> list[str]:
    """What the system should do next. Rules only."""
    out = []
    pending = [i for i in est.items if i.billable and i.status == "pending"]
    if pending:
        if est.nudged_at is None and now >= (est.created_at + NUDGE_AFTER):
            out.append("nudge_customer")
        elif est.nudged_at is None and now < (est.created_at + NUDGE_AFTER):
            out.append("waiting")
    if any(i.status == "advisor_review" for i in est.items):
        out.append("advisor_approval_required")
    if est.callback_due and now >= est.callback_due:
        out.append("callback_declined_item")
    return out


def mark_nudged(est: Estimate, now: datetime) -> None:
    est.nudged_at = now


def to_dict(est: Estimate) -> dict:
    d = asdict(est)
    d["total"] = est.total
    d["needs_advisor"] = est.needs_advisor
    return d
