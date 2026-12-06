from datetime import date, time, timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .forms import TripForm
from .models import AvailabilitySlot, Destination, Provider, Quote, ServiceListing, Tag
from .services.packages import TripParams, diagnose, evaluate, generate_packages
from .services.pricing import PricingError, format_inr, price_line
from .services.quotes import create_quote, quotes_for
from .services.recommend import rank_activities

D = Decimal


class Base(TestCase):
    """Deterministic fixture from the brief: 2 travellers, 1 night, Rs 6,000, food + heritage."""

    @classmethod
    def setUpTestData(cls):
        cls.dest = Destination.objects.create(name="Indore", slug="indore", region="MP", description="x")
        cls.tags = {n: Tag.objects.create(name=n, is_interest=True) for n in ["food", "heritage", "nature"]}
        cls.a = timezone.localdate() + timedelta(days=10)
        cls.d = cls.a + timedelta(days=1)
        cls.prov = Provider.objects.create(destination=cls.dest, name="Demo Provider", business_category="x")
        cls.stay = cls.mk("stay", "Standard Room", 2400, "per_room_night", 2, [], None)
        cls.premium = cls.mk("stay", "Premium Room", 3200, "per_room_night", 2, [], None)
        cls.ride = cls.mk("ride", "Sedan", 1100, "per_vehicle", 4, [], None)
        cls.walk = cls.mk("activity", "Heritage Walk", 400, "per_person", 10, ["heritage"], (9, 0))
        cls.food = cls.mk("activity", "Food Tour", 600, "per_person", 10, ["food"], (14, 0))
        cls.nature = cls.mk("activity", "Nature Trail", 600, "per_person", 10, ["nature"], (14, 0))
        cls.params = TripParams(cls.dest, cls.a, cls.d, 2, D("6000"), ["food", "heritage"])

    @classmethod
    def mk(cls, cat, title, price, unit, cap, tags, start, qty=5, days=3):
        l = ServiceListing.objects.create(provider=cls.prov, category=cat, title=title, area="Rajwada",
                                          price=D(price), price_unit=unit, capacity=cap, duration_minutes=120)
        l.tags.set([cls.tags[t] for t in tags])
        s = time(*start) if start else None
        e = time(start[0] + 2, start[1]) if start else None
        for i in range(days):
            AvailabilitySlot.objects.create(listing=l, date=cls.a + timedelta(days=i), start_time=s, end_time=e,
                                            available_quantity=qty)
        return l

    def sel(self, *listings):
        return [(l, l.slots.filter(date=self.a).first() if l.category == "activity" else None) for l in listings]


class PricingTests(TestCase):
    def test_units(self):
        self.assertEqual(price_line("per_person", 400, 10, 2, 1), (2, D("800")))
        self.assertEqual(price_line("per_room_night", 2400, 2, 3, 2), (4, D("9600")))  # 2 rooms x 2 nights
        self.assertEqual(price_line("per_vehicle", 1100, 4, 5, 1), (2, D("2200")))
        self.assertEqual(price_line("fixed_group", 1800, 8, 8, 1), (1, D("1800")))
        with self.assertRaises(PricingError):
            price_line("fixed_group", 1800, 8, 9, 1)

    def test_zero_travellers_and_day_trip_stay(self):
        with self.assertRaises(PricingError):
            price_line("per_person", 400, 10, 0, 0)
        with self.assertRaises(PricingError):
            price_line("per_room_night", 2400, 2, 2, 0)

    def test_inr_format(self):
        self.assertEqual(format_inr(D("5500")), "₹5,500")
        self.assertEqual(format_inr(D("1234567.5")), "₹12,34,567.50")


class AcceptanceTests(Base):
    def test_expected_total(self):
        ev = evaluate(self.params, self.sel(self.stay, self.ride, self.walk, self.food))
        self.assertEqual((ev.total, ev.remaining, ev.valid), (D("5500"), D("500"), True))

    def test_nature_outranks_food_when_preferred(self):
        ranked = rank_activities(["nature", "heritage"], [self.food, self.nature, self.walk])
        names = [l.title for l, _ in ranked]
        self.assertLess(names.index("Nature Trail"), names.index("Food Tour") if "Food Tour" in names else 99)

    def test_premium_swap_over_budget_blocks_save(self):
        ev = evaluate(self.params, self.sel(self.premium, self.ride, self.walk, self.food))
        self.assertEqual((ev.total, ev.remaining), (D("6300"), D("-300")))
        self.assertIn("₹300 over budget.", ev.issues)
        op = User.objects.create_user("op", password="pw12345678")
        with self.assertRaises(ValueError):
            create_quote(op, self.params, ev)

    def test_exact_budget_accepted(self):
        p = TripParams(self.dest, self.a, self.d, 2, D("5500"), ["food"])
        self.assertTrue(evaluate(p, self.sel(self.stay, self.ride, self.walk, self.food)).valid)

    def test_overlap_detected(self):
        self.food.slots.update(start_time=time(9, 30), end_time=time(11, 30))
        ev = evaluate(self.params, self.sel(self.stay, self.ride, self.walk, self.food))
        self.assertTrue(any("overlaps" in i for i in ev.issues))

    def test_unavailable_and_capacity(self):
        self.stay.slots.filter(date=self.d - timedelta(days=0)).update(available_quantity=0)
        self.stay.slots.filter(date=self.a).update(available_quantity=0)
        self.assertFalse(evaluate(self.params, self.sel(self.stay, self.ride)).valid)
        big = TripParams(self.dest, self.a, self.d, 5, D("90000"), [])  # 5 people -> 3 rooms but only 5 in stock is fine
        self.assertTrue(any("available" in i for i in evaluate(big, self.sel(self.stay)).issues))
        self.ride.slots.update(available_quantity=1)
        ten = TripParams(self.dest, self.a, self.d, 9, D("90000"), [])  # 9 people -> 3 vehicles needed
        self.assertTrue(any("not available" in i for i in evaluate(ten, self.sel(self.ride)).issues))

    def test_day_trip_has_no_stay(self):
        p = TripParams(self.dest, self.a, self.a, 2, D("2500"), ["food", "heritage"])
        pk = generate_packages(p)
        self.assertTrue(pk and all(l.category != "stay" for l in pk[0].lines))
        self.assertEqual(pk[0].evaluation.total, D("1900"))  # tie on match, cheaper wins: ride 1100 + walk 2x400

    def test_generation_and_no_feasible(self):
        packs = generate_packages(self.params)
        self.assertTrue(1 <= len(packs) <= 3)
        self.assertEqual(packs[0].evaluation.total, D("5500"))
        self.assertTrue(all(p.evaluation.valid for p in packs))
        tight = TripParams(self.dest, self.a, self.d, 2, D("3000"), ["food"])
        self.assertEqual(generate_packages(tight), [])
        self.assertIn("above your budget", diagnose(tight))

    def test_saved_quote_survives_price_change_and_permissions(self):
        op = User.objects.create_user("op", password="pw12345678")
        other = User.objects.create_user("other", password="pw12345678")
        ev = evaluate(self.params, self.sel(self.stay, self.ride, self.walk, self.food))
        q = create_quote(op, self.params, ev)
        self.stay.price = D("9999"); self.stay.save()
        q.refresh_from_db()
        self.assertEqual(q.total, D("5500"))
        self.assertEqual(q.items.get(category="stay").unit_rate, D("2400"))
        self.assertEqual(q.status, "pending_confirmation")
        self.assertEqual(list(quotes_for(op)), [q])
        self.assertEqual(list(quotes_for(other)), [])
        self.client.login(username="other", password="pw12345678")
        self.assertEqual(self.client.get(reverse("quote_detail", args=[q.pk])).status_code, 404)
        self.client.login(username="op", password="pw12345678")
        self.assertEqual(self.client.get(reverse("quote_detail", args=[q.pk])).status_code, 200)


class FormAndViewTests(Base):
    def data(self, **kw):
        d = {"destination": self.dest.pk, "arrival_date": self.a, "departure_date": self.d, "travellers": 2, "budget": 6000}
        d.update(kw)
        return d

    def test_invalid_inputs(self):
        self.assertTrue(TripForm(self.data()).is_valid())
        self.assertIn("departure_date", TripForm(self.data(departure_date=self.a - timedelta(days=1))).errors)
        self.assertIn("arrival_date", TripForm(self.data(arrival_date=date(2020, 1, 1), departure_date=date(2020, 1, 2))).errors)
        self.assertIn("travellers", TripForm(self.data(travellers=0)).errors)

    def test_pages_and_editor_flow(self):
        self.assertEqual(self.client.get(reverse("home")).status_code, 200)
        r = self.client.get(reverse("plan"), self.data(interests=["food", "heritage"]))
        self.assertContains(r, "Option 1")
        self.assertEqual(self.client.get(reverse("package_edit"), self.data()).status_code, 302)  # needs sign in
        User.objects.create_user("op", password="pw12345678")
        self.client.login(username="op", password="pw12345678")
        sel = [f"{l.pk}:{(l.slots.filter(date=self.a).first().pk if l.category == 'activity' else 0)}"
               for l in (self.premium, self.ride, self.walk, self.food)]
        r = self.client.post(reverse("recalculate"), self.data(sel=sel))
        self.assertEqual(r.json()["total"], "₹6,300")
        self.assertTrue(r.json()["over"])
        r = self.client.post(reverse("package_edit"), self.data(sel=sel))  # save blocked
        self.assertEqual(Quote.objects.count(), 0)
        self.assertContains(r, "₹300 over budget")
