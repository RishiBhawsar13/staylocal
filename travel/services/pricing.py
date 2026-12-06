"""Pure pricing rules (no database). Easy to unit test and explain."""
from decimal import Decimal

PER_PERSON, PER_ROOM_NIGHT, PER_VEHICLE, FIXED_GROUP = "per_person", "per_room_night", "per_vehicle", "fixed_group"


class PricingError(ValueError):
    pass


def count_nights(arrival, departure):
    if departure < arrival:
        raise PricingError("Departure cannot be before arrival.")
    return (departure - arrival).days  # 0 means a day trip


def units_needed(unit, capacity, travellers):
    """How many people-seats / rooms / vehicles / groups must be available."""
    if travellers < 1:
        raise PricingError("At least one traveller is required.")
    if capacity < 1:
        raise PricingError("Listing capacity must be at least 1.")
    if unit == PER_PERSON:
        return travellers
    if unit in (PER_ROOM_NIGHT, PER_VEHICLE):
        return -(-travellers // capacity)  # ceiling division
    if unit == FIXED_GROUP:
        if travellers > capacity:
            raise PricingError(f"Group of {travellers} exceeds the maximum of {capacity}.")
        return 1
    raise PricingError(f"Unknown price unit: {unit}")


def price_line(unit, rate, capacity, travellers, nights):
    """Return (quantity, line_total) as Decimal rupees."""
    units = units_needed(unit, capacity, travellers)
    rate = Decimal(rate)
    if rate < 0:
        raise PricingError("Price cannot be negative.")
    if unit == PER_ROOM_NIGHT:
        if nights < 1:
            raise PricingError("A stay needs at least one night.")
        qty = units * nights
    else:
        qty = units
    return qty, (rate * qty).quantize(Decimal("0.01"))


def format_inr(value):
    """12345.5 -> ₹12,345.50 ; 5500 -> ₹5,500 (Indian digit grouping)."""
    value = Decimal(value).quantize(Decimal("0.01"))
    sign = "-" if value < 0 else ""
    whole, _, frac = f"{abs(value):.2f}".partition(".")
    if len(whole) > 3:
        head, tail, parts = whole[:-3], whole[-3:], []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        whole = ",".join(parts + [tail])
    return f"{sign}₹{whole}" + ("" if frac == "00" else f".{frac}")
