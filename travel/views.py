from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from .forms import TripForm
from .models import Destination, ServiceListing
from .services.packages import (ACTIVITY, RIDE, STAY, build_line, diagnose, generate_packages, option_lines,
                                load_listings, validate_lines)
from .services.pricing import format_inr
from .services.quotes import create_quote, quotes_for


FEATURED_DESTINATIONS = ("jaipur", "goa-panaji", "indore", "kochi", "leh", "mumbai", "shimla", "varanasi")
THEMES = ("food", "heritage", "nature", "shopping")


def home(request):
    featured = Destination.objects.in_bulk(FEATURED_DESTINATIONS, field_name="slug")
    return render(request, "travel/home.html", {
        "destinations": Destination.objects.order_by("name"),
        "featured": [featured[slug] for slug in FEATURED_DESTINATIONS if slug in featured],
    })


def explore(request):
    destinations = Destination.objects.order_by("name")
    slug = request.GET.get("destination")
    dest = get_object_or_404(destinations, slug=slug) if slug else None
    theme = request.GET.get("theme", "")
    qs = (ServiceListing.objects.filter(category=ACTIVITY, status="active", provider__is_active=True)
          .select_related("provider__destination").prefetch_related("tags"))
    if dest:
        qs = qs.filter(provider__destination=dest)
    if theme:
        qs = qs.filter(tags__name=theme)
    page = Paginator(qs.order_by("provider__destination__name", "title", "pk").distinct(), 18).get_page(
        request.GET.get("page"),
    )
    return render(request, "travel/explore.html", {
        "dest": dest, "destinations": destinations, "listings": page, "theme": theme, "themes": THEMES,
    })


def plan(request):
    if "arrival_date" not in request.GET:
        form = TripForm(initial={"destination": request.GET.get("destination")})
        return render(request, "travel/plan.html", {"form": form})
    form = TripForm(request.GET)
    if request.GET.get("edit") == "1":
        return render(request, "travel/plan.html", {"form": form})
    if not form.is_valid():
        return render(request, "travel/plan.html", {"form": form})
    params = form.to_params()
    packages = generate_packages(params)
    for p in packages:
        q = request.GET.copy()
        q.setlist("sel", [l.key for l in p.lines])
        p.edit_query = q.urlencode()
    back = request.GET.copy()
    back["edit"] = "1"
    ctx = {"form": form, "params": params, "packages": packages, "back_query": back.urlencode(),
           "diagnosis": None if packages else diagnose(params)}
    return render(request, "travel/results.html", ctx)


def lines_from_keys(params, keys):
    lines = []
    for k in keys:
        try:
            lid, sid = (int(x) for x in k.split(":"))
        except ValueError:
            continue
        listing = (ServiceListing.objects.select_related("provider").prefetch_related("slots", "tags")
                   .filter(pk=lid, provider__destination=params.destination).first())
        if listing:
            slot = next((s for s in listing.slots.all() if s.pk == sid), None)
            lines.append(build_line(listing, slot, params))
    return lines


def _hidden(params):
    h = [("destination", params.destination.pk), ("arrival_date", params.arrival.isoformat()),
         ("departure_date", params.departure.isoformat()), ("travellers", params.travellers), ("budget", params.budget)]
    return h + [("interests", i) for i in params.interests]


def _editor_context(params, ev):
    listings = load_listings(params)
    pools = {STAY: option_lines(params, listings, STAY), RIDE: option_lines(params, listings, RIDE),
             ACTIVITY: option_lines(params, listings, ACTIVITY)[:80]}
    days = {}
    for l in sorted(ev.lines, key=lambda x: (x.date, x.category != STAY, x.category != RIDE, x.start or __import__("datetime").time.min)):
        choices = {o.key: o for o in pools[l.category]}
        choices.setdefault(l.key, l)
        l.choices = [(k, f"{o.listing.title} · {o.listing.provider.name}"
                         + (f" · {o.start:%H:%M}" if o.start else "") + (f" · {o.date:%d %b}" if l.category == ACTIVITY else "")
                         + f" · {format_inr(o.line_total)}") for k, o in choices.items()]
        days.setdefault(l.date, []).append(l)
    timeline = [(i + 1, d, ls) for i, (d, ls) in enumerate(sorted(days.items()))]
    return {"params": params, "ev": ev, "timeline": timeline, "hidden": _hidden(params)}


@login_required
def package_edit(request):
    data = request.POST if request.method == "POST" else request.GET
    form = TripForm(data)
    if not form.is_valid():
        messages.error(request, "Those trip details need fixing before a package can be edited.")
        return redirect(f"{reverse('plan')}?{data.urlencode()}")
    params = form.to_params()
    ev = validate_lines(params, lines_from_keys(params, data.getlist("sel")))
    if request.method == "POST":
        if ev.valid:
            quote = create_quote(request.user, params, ev)
            messages.success(request, f"Quote {quote.reference} saved. Provider availability still needs confirmation.")
            return redirect("quote_detail", pk=quote.pk)
        messages.error(request, "This draft has open issues, so it cannot be saved as a valid quote yet.")
    return render(request, "travel/editor.html", _editor_context(params, ev))


@login_required
@require_POST
def recalculate(request):
    form = TripForm(request.POST)
    if not form.is_valid():
        return JsonResponse({"error": "Invalid trip details", "fields": form.errors}, status=400)
    params = form.to_params()
    ev = validate_lines(params, lines_from_keys(params, request.POST.getlist("sel")))
    return JsonResponse({
        "valid": ev.valid, "issues": ev.issues, "total": format_inr(ev.total),
        "remaining": format_inr(ev.remaining), "over": ev.remaining < 0,
        "lines": [{"key": l.key, "total": format_inr(l.line_total), "qty": l.quantity,
                   "when": f"{l.date:%d %b}" + (f", {l.start:%H:%M}–{l.end:%H:%M}" if l.start and l.end else ""),
                   "issues": l.issues} for l in ev.lines]})


@login_required
def quote_list(request):
    return render(request, "travel/quote_list.html", {"quotes": quotes_for(request.user)})


@login_required
def quote_detail(request, pk):
    quote = get_object_or_404(quotes_for(request.user), pk=pk)
    return render(request, "travel/quote_detail.html", {"quote": quote, "req": quote.trip_request,
                                                        "nights": (quote.trip_request.departure_date - quote.trip_request.arrival_date).days})
