from django.db import transaction
from ..models import Quote, QuoteItem, TripRequest


def quotes_for(user):
    """Operators see their own quotes; superusers and 'view_all_quotes' holders see all."""
    qs = Quote.objects.select_related("operator", "trip_request__destination")
    if user.is_superuser or user.has_perm("travel.view_all_quotes"):
        return qs
    return qs.filter(operator=user)


@transaction.atomic
def create_quote(operator, params, evaluation):
    if not evaluation.valid:
        raise ValueError("A quote with open issues cannot be saved.")
    req = TripRequest.objects.create(destination=params.destination, arrival_date=params.arrival,
                                     departure_date=params.departure, travellers=params.travellers,
                                     budget=params.budget, interests=list(params.interests))
    quote = Quote.objects.create(operator=operator, trip_request=req, total=evaluation.total)
    for l in evaluation.lines:
        QuoteItem.objects.create(quote=quote, listing=l.listing, category=l.category,
                                 provider_name=l.listing.provider.name, service_name=l.listing.title,
                                 date=l.date, start_time=l.start, end_time=l.end, unit_rate=l.unit_rate,
                                 price_unit=l.listing.price_unit, quantity=l.quantity, line_total=l.line_total)
    return quote
