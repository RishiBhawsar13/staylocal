"""Package generation and validation. No views here, so every rule is testable alone."""
import itertools
from dataclasses import dataclass, field
from datetime import date, time, timedelta
from decimal import Decimal

from ..models import ServiceListing
from .pricing import PricingError, format_inr, price_line, units_needed
from .recommend import rank_activities, tag_names

STAY, RIDE, ACTIVITY = ServiceListing.STAY, ServiceListing.RIDE, ServiceListing.ACTIVITY
ORDER = {STAY: 0, RIDE: 1, ACTIVITY: 2}


@dataclass
class TripParams:
    destination: object
    arrival: date
    departure: date
    travellers: int
    budget: Decimal
    interests: list

    @property
    def nights(self):
        return (self.departure - self.arrival).days

    @property
    def is_day_trip(self):
        return self.nights == 0


@dataclass
class Line:
    listing: object
    slot: object
    quantity: int
    unit_rate: Decimal
    line_total: Decimal
    date: date
    start: object
    end: object
    issues: list = field(default_factory=list)
    score: float = 0.0

    @property
    def key(self):
        return f"{self.listing.pk}:{self.slot.pk if self.slot else 0}"

    @property
    def category(self):
        return self.listing.category


@dataclass
class Evaluation:
    lines: list
    total: Decimal
    remaining: Decimal
    issues: list

    @property
    def valid(self):
        return not self.issues


@dataclass
class Package:
    evaluation: Evaluation
    score: float
    match_pct: int
    explanation: list

    @property
    def lines(self):
        return self.evaluation.lines

    @property
    def signature(self):
        return tuple(sorted(l.key for l in self.lines))

    @property
    def activity_ids(self):
        return frozenset(l.listing.pk for l in self.lines if l.category == ACTIVITY)


def join_and(items):
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def build_line(listing, slot, params):
    """Price one selection and check its own rules (status, capacity, availability)."""
    issues, qty, total = [], 0, Decimal("0.00")
    name = listing.title
    line_date, start, end = params.arrival, None, None
    if listing.status != "active" or not listing.provider.is_active:
        issues.append(f"{name} is not currently offered.")
    if listing.category == STAY and params.is_day_trip:
        issues.append("A day trip cannot include a stay.")
    try:
        needed = units_needed(listing.price_unit, listing.capacity, params.travellers)
        qty, total = price_line(listing.price_unit, listing.price, listing.capacity, params.travellers, params.nights)
    except PricingError as exc:
        issues.append(f"{name}: {exc}")
        needed = None
    if needed is not None:
        stock = {}
        for s in listing.slots.all():
            stock[s.date] = stock.get(s.date, 0) + s.available_quantity
        if listing.category == STAY:
            for i in range(params.nights):
                d = params.arrival + timedelta(days=i)
                if stock.get(d, 0) < needed:
                    issues.append(f"{name} is not available on {d:%d %b %Y}.")
                    break
        elif listing.category == RIDE:
            if stock.get(params.arrival, 0) < needed:
                issues.append(f"{name} is not available on {params.arrival:%d %b %Y}.")
        else:
            if slot is None or slot.listing_id != listing.pk:
                issues.append(f"{name}: choose a time slot.")
            else:
                line_date, start, end = slot.date, slot.start_time, slot.end_time
                if not params.arrival <= slot.date <= params.departure:
                    issues.append(f"{name} is outside your trip dates.")
                elif slot.available_quantity < needed:
                    issues.append(f"{name} has fewer than {needed} places left at that time.")
    return Line(listing, slot, qty, listing.price, total, line_date, start, end, issues)


def validate_lines(params, lines):
    """Check the whole package: line issues, stay needed, duplicates, overlaps, budget."""
    issues = [i for l in lines for i in l.issues]
    cats = [l.category for l in lines]
    if not params.is_day_trip and STAY not in cats:
        issues.append("An overnight trip needs a stay.")
    ids = [l.listing.pk for l in lines]
    if len(ids) != len(set(ids)):
        issues.append("The same service is selected more than once.")
    acts = [l for l in lines if l.category == ACTIVITY and l.start and l.end]
    for a, b in itertools.combinations(acts, 2):
        if a.date == b.date and a.start < b.end and b.start < a.end:
            issues.append(f"{a.listing.title} overlaps with {b.listing.title} on {a.date:%d %b}.")
    total = sum((l.line_total for l in lines), Decimal("0.00"))
    remaining = params.budget - total
    if remaining < 0:
        issues.append(f"{format_inr(-remaining)} over budget.")
    return Evaluation(lines, total, remaining, issues)


def evaluate(params, selections):
    """selections = [(listing, slot_or_None), ...] -> Evaluation. The server's word is final."""
    return validate_lines(params, [build_line(l, s, params) for l, s in selections])


def load_listings(params):
    return list(ServiceListing.objects.filter(provider__destination=params.destination)
                .select_related("provider").prefetch_related("tags", "slots"))


def option_lines(params, listings, category, per_listing=None):
    out = []
    for l in listings:
        if l.category != category:
            continue
        slots = [None]
        if category == ACTIVITY:
            slots = sorted((s for s in l.slots.all() if params.arrival <= s.date <= params.departure),
                           key=lambda s: (s.date, s.start_time or time.min))
        n = 0
        for s in slots:
            line = build_line(l, s, params)
            if not line.issues:
                out.append(line)
                n += 1
                if per_listing and n >= per_listing:
                    break
    return out


def _spread(lines, n):
    lines = sorted(lines, key=lambda x: (x.line_total, x.listing.pk))
    if len(lines) <= n:
        return lines
    return [lines[i] for i in sorted({round(i * (len(lines) - 1) / (n - 1)) for i in range(n)})]


def explain(params, lines, remaining):
    notes = []
    matched = sorted({t for l in lines if l.category == ACTIVITY for t in tag_names(l.listing)} & set(params.interests))
    if matched:
        notes.append(f"Matches your {join_and(matched)} interests")
    missing = [i for i in params.interests if i not in matched]
    if missing:
        notes.append(f"No activity for {join_and(missing)} fits in this package")
    notes.append(f"{format_inr(remaining)} below your budget" if remaining > 0 else "Uses your exact budget")
    return notes


def generate_packages(params, limit=3):
    """Bounded search: 4 stays x 3 rides x up to 3 of 12 activity slots (about 3.6k checks)."""
    listings = load_listings(params)
    ranked = rank_activities(params.interests, [l for l in listings if l.category == ACTIVITY])
    stays = [None] if params.is_day_trip else _spread(option_lines(params, listings, STAY), 4)
    has_rides = any(l.category == RIDE for l in listings)
    rides = sorted(option_lines(params, listings, RIDE), key=lambda x: (x.line_total, x.listing.pk))[:3] if has_rides else [None]
    acts = []
    for listing, score in ranked[:6]:
        for line in option_lines(params, [listing], ACTIVITY, per_listing=2):
            line.score = score
            acts.append(line)
    found = []
    for stay, ride in itertools.product(stays, rides):
        base = [x for x in (stay, ride) if x]
        for r in range(0, 4):
            for combo in itertools.combinations(acts, r):
                ev = validate_lines(params, base + list(combo))
                if not ev.valid:
                    continue
                ev.lines.sort(key=lambda l: (ORDER[l.category] if l.category != ACTIVITY else 2, l.date, l.start or time.min))
                score = round(sum(l.score for l in combo), 4)
                pct = round(100 * score / len(combo)) if combo else 0
                found.append(Package(ev, score, pct, explain(params, ev.lines, ev.remaining)))
    # Ranking: best preference score, then lower total, then listing ids (stable).
    found.sort(key=lambda p: (-p.score, p.evaluation.total, p.signature))
    chosen = []
    for p in found:  # pass 1: different activity sets
        if len(chosen) < limit and all(p.activity_ids != c.activity_ids for c in chosen):
            chosen.append(p)
    for p in found:  # pass 2: fill with any different package
        if len(chosen) < limit and all(p.signature != c.signature for c in chosen):
            chosen.append(p)
    return chosen


def diagnose(params):
    """Name one constraint the tourist can change when no package fits."""
    listings = load_listings(params)
    cost = Decimal("0.00")
    if not params.is_day_trip:
        stays = option_lines(params, listings, STAY)
        if not stays:
            return (f"No stay has enough rooms for {params.travellers} traveller(s) on every night. "
                    "Try different dates or a smaller group.")
        cost += min(s.line_total for s in stays)
    if any(l.category == RIDE for l in listings):
        rides = option_lines(params, listings, RIDE)
        if not rides:
            return "No vehicle is available for this group on your arrival date. Try another date."
        cost += min(r.line_total for r in rides)
    if cost > params.budget:
        return (f"The cheapest stay and ride cost {format_inr(cost)}, which is "
                f"{format_inr(cost - params.budget)} above your budget. Raise the budget or shorten the trip.")
    return "No combination fits your dates and budget. Try fewer interests or different dates."
