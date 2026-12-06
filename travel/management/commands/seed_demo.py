"""Load repeatable fictional Indore demo data. Run: python manage.py seed_demo"""
import os
from datetime import time, timedelta
from decimal import Decimal

from django.contrib.auth.models import Group, Permission, User
from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from travel.models import AvailabilitySlot, Destination, Provider, ServiceListing, Tag

PP, RN, PV, FG = "per_person", "per_room_night", "per_vehicle", "fixed_group"
# (provider, title, area, price, unit, capacity, duration_min, tags)
STAYS = [("Rajwada Stays", "Courtyard Inn Standard Room", "Rajwada", 2400, ["standard"]),
         ("Rajwada Stays", "Courtyard Inn Deluxe Room", "Rajwada", 3200, ["premium"]),
         ("Vijay Nagar Hotels", "Skyline Business Room", "Vijay Nagar", 2800, ["standard"]),
         ("Vijay Nagar Hotels", "Skyline Suite", "Vijay Nagar", 4800, ["premium"]),
         ("Sarafa Homestays", "Old-Town Homestay Room", "Sarafa", 1500, ["budget"]),
         ("Sarafa Homestays", "Heritage Haveli Room", "Sarafa", 3600, ["premium", "heritage"]),
         ("Palasia Lodges", "Palasia Budget Room", "Palasia", 1200, ["budget"]),
         ("Palasia Lodges", "Palasia Comfort Room", "Palasia", 2000, ["standard"]),
         ("Bypass Retreats", "Garden Cottage", "Bypass Road", 2600, ["standard", "nature"]),
         ("Bypass Retreats", "Lake-view Villa Room", "Bypass Road", 4200, ["premium", "nature"])]
RIDES = [("Malwa Cabs", "Sedan (up to 4)", "Citywide", 1100, PV, 4), ("Malwa Cabs", "SUV (up to 6)", "Citywide", 1800, PV, 6),
         ("Malwa Cabs", "Tempo Traveller (up to 12)", "Citywide", 3200, PV, 12), ("Indore Rides", "Economy Hatchback", "Citywide", 900, PV, 4),
         ("Indore Rides", "Shared Shuttle Seat", "Citywide", 250, PP, 20), ("Indore Rides", "Day Driver Premium Sedan", "Citywide", 1500, PV, 4)]
# (provider, title, area, price, unit, capacity, duration, tags, start times)
ACTS = [
 ("Sarafa Eats", "Sarafa Night Bazaar Food Walk", "Sarafa", 600, PP, 12, 150, ["food"], [(19, 0)]),
 ("Sarafa Eats", "Poha-Jalebi Breakfast Trail", "Rajwada", 350, PP, 12, 120, ["food"], [(8, 0)]),
 ("Malwa Kitchens", "Home-style Malwa Thali Lunch", "Palasia", 500, PP, 10, 90, ["food"], [(13, 0)]),
 ("Malwa Kitchens", "Street Snacks Cooking Class", "Vijay Nagar", 900, PP, 8, 150, ["food", "heritage"], [(11, 0)]),
 ("Chaat Circle", "Chaat & Sweets Tasting", "56 Dukan", 450, PP, 15, 100, ["food"], [(17, 0)]),
 ("Chaat Circle", "Private Chef Table", "Bypass Road", 3500, FG, 6, 120, ["food"], [(20, 0)]),
 ("Indore Dairy Co", "Lassi & Kulfi Stop", "Rajwada", 250, PP, 20, 60, ["food"], [(16, 0)]),
 ("Zaika Tours", "Mithai Makers Visit", "Chhoti Gwaltoli", 400, PP, 10, 90, ["food", "heritage"], [(10, 0)]),
 ("Heritage Indore", "Rajwada Palace Heritage Walk", "Rajwada", 400, PP, 15, 120, ["heritage"], [(9, 0), (16, 0)]),
 ("Heritage Indore", "Lal Baag Palace Visit", "Lal Baag", 500, PP, 15, 120, ["heritage"], [(10, 30)]),
 ("Heritage Indore", "Old City Temples Walk", "Old City", 350, PP, 12, 150, ["heritage"], [(7, 30)]),
 ("Holkar Stories", "Holkar Dynasty Storytelling", "Rajwada", 300, PP, 20, 90, ["heritage"], [(11, 0)]),
 ("Holkar Stories", "Chhatri Bagh Architecture Tour", "Chhatri Bagh", 450, PP, 12, 90, ["heritage"], [(15, 0)]),
 ("Museum Friends", "Central Museum Guided Tour", "Race Course", 250, PP, 20, 90, ["heritage"], [(11, 0)]),
 ("Museum Friends", "Gandhi Hall Photo Walk", "Rajwada", 350, PP, 10, 100, ["heritage", "shopping"], [(17, 0)]),
 ("Maheshwar Day Trips", "Maheshwar Fort Day Guide", "Maheshwar", 1800, FG, 8, 480, ["heritage", "nature"], [(8, 0)]),
 ("Green Malwa", "Pipliyapala Lake Sunrise Walk", "Pipliyapala", 300, PP, 15, 120, ["nature"], [(6, 0)]),
 ("Green Malwa", "Ralamandal Wildlife Trail", "Ralamandal", 450, PP, 12, 180, ["nature"], [(7, 0)]),
 ("Green Malwa", "Patalpani Waterfall Day Hike", "Patalpani", 700, PP, 10, 300, ["nature"], [(8, 0)]),
 ("Outdoor Indore", "Sirpur Lake Birdwatching", "Sirpur", 400, PP, 10, 150, ["nature"], [(6, 30)]),
 ("Outdoor Indore", "Cycle the Green Belt", "Bypass Road", 500, PP, 10, 120, ["nature"], [(7, 0)]),
 ("Outdoor Indore", "Sunset Picnic Setup", "Bypass Road", 2200, FG, 6, 150, ["nature"], [(17, 0)]),
 ("Bazaar Guides", "Textile & Maheshwari Saree Shop Tour", "Rajwada", 300, PP, 10, 120, ["shopping"], [(11, 0)]),
 ("Bazaar Guides", "Sarafa Jewellery Market Walk", "Sarafa", 300, PP, 10, 90, ["shopping", "heritage"], [(15, 0)]),
 ("Bazaar Guides", "Handicraft Market Visit", "Palasia", 250, PP, 12, 90, ["shopping"], [(12, 0)]),
 ("Pehchan Culture", "Folk Music Evening", "Vijay Nagar", 700, PP, 25, 120, ["heritage"], [(18, 30)]),
 ("Pehchan Culture", "Pottery Workshop", "Palasia", 850, PP, 8, 120, ["heritage", "shopping"], [(14, 0)]),
]
DAYS = 90


class Command(BaseCommand):
    help = "Load fictional Indore demo data. By default, replaces the Indore catalogue."

    def add_arguments(self, parser):
        parser.add_argument("--if-empty", action="store_true", help="Skip an existing Indore catalogue.")

    @transaction.atomic
    def handle(self, *args, **opts):
        if opts["if_empty"] and Provider.objects.filter(destination__slug="indore").exists():
            self.stdout.write("Indore catalogue already exists. Skipping demo seed.")
            return

        dest, _ = Destination.objects.update_or_create(
            slug="indore", defaults={"name": "Indore", "region": "Madhya Pradesh",
            "description": "Fictional demo catalogue: street food, Holkar heritage and green escapes."})
        dest.providers.all().delete()  # cascades listings and slots, so reruns are clean
        tags = {}
        for name in ["food", "heritage", "nature", "shopping"]:
            tags[name], _ = Tag.objects.update_or_create(name=name, defaults={"is_interest": True})
        for name in ["standard", "premium", "budget"]:
            tags[name], _ = Tag.objects.update_or_create(name=name, defaults={"is_interest": False})
        providers = {}

        def provider(name, cat):
            if name not in providers:
                providers[name] = Provider.objects.create(destination=dest, name=name, business_category=cat,
                                                          phone="+91 00000 00000", email="demo@example.invalid")
            return providers[name]

        listings = []  # (listing, qty, [(start,end)])
        for p, t, area, price, tg in STAYS:
            l = ServiceListing.objects.create(provider=provider(p, "Stay"), category="stay", title=t, area=area,
                price=Decimal(price), price_unit=RN, capacity=2, description=f"{t}. Demo listing.")
            l.tags.set([tags[x] for x in tg]); listings.append((l, 4, [(None, None)]))
        for p, t, area, price, unit, cap in RIDES:
            l = ServiceListing.objects.create(provider=provider(p, "Transport"), category="ride", title=t, area=area,
                price=Decimal(price), price_unit=unit, capacity=cap, description=f"{t}. Demo listing.")
            listings.append((l, 3 if unit == PV else 20, [(None, None)]))
        for p, t, area, price, unit, cap, dur, tg, starts in ACTS:
            l = ServiceListing.objects.create(provider=provider(p, "Experience"), category="activity", title=t, area=area,
                price=Decimal(price), price_unit=unit, capacity=cap, duration_minutes=dur, description=f"{t}. Demo listing.")
            l.tags.set([tags[x] for x in tg])
            times = []
            for h, m in starts:
                s = timezone.datetime(2000, 1, 1, h, m) ; e = s + timedelta(minutes=dur)
                times.append((s.time(), e.time()))
            listings.append((l, cap, times))
        today = timezone.localdate()
        slots = [AvailabilitySlot(listing=l, date=today + timedelta(days=d), start_time=s, end_time=e, available_quantity=q)
                 for l, q, times in listings for d in range(DAYS) for s, e in times]
        AvailabilitySlot.objects.bulk_create(slots)
        group, _ = Group.objects.get_or_create(name="Operators")
        group.permissions.set(Permission.objects.filter(codename__in=["add_quote", "view_quote", "change_quote"]))
        op, created = User.objects.get_or_create(username="operator")
        if created:
            password = os.environ.get("DEMO_OPERATOR_PASSWORD")
            if settings.ON_VERCEL and not password:
                op.set_unusable_password()
            else:
                op.set_password(password or "operator-demo-123")
            op.save()
        op.groups.add(group)
        self.stdout.write(self.style.SUCCESS(f"Loaded {len(listings)} listings, {len(slots)} availability slots. Operator login: operator"))
