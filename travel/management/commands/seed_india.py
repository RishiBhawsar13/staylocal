"""Load an illustrative travel catalogue for Indian destinations beyond Indore."""
from datetime import datetime, time, timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from travel.models import AvailabilitySlot, Destination, Provider, ServiceListing, Tag
from travel.services.pricing import PER_PERSON, PER_ROOM_NIGHT, PER_VEHICLE

# Destination, state or UT, and local themes for fictional guided experiences.
DESTINATIONS = (
    ("Visakhapatnam", "Andhra Pradesh", "Coastal Andhra snacks", "Harbour heritage", "Beachfront sunrise", "Local craft stalls"),
    ("Tirupati", "Andhra Pradesh", "Andhra breakfast", "Temple-town heritage", "Foothill walk", "Traditional craft market"),
    ("Itanagar", "Arunachal Pradesh", "Arunachali food", "Ita Fort heritage", "Hill scenery", "Local textile stalls"),
    ("Tawang", "Arunachal Pradesh", "Monpa kitchen", "Monastery-town heritage", "Mountain viewpoints", "Handwoven crafts"),
    ("Guwahati", "Assam", "Assamese breakfast", "Old Guwahati heritage", "Brahmaputra riverfront", "Assam silk market"),
    ("Bodh Gaya", "Bihar", "Bihari food", "Buddhist heritage", "Riverbank walk", "Local crafts"),
    ("Patna", "Bihar", "Bihari snacks", "Old Patna heritage", "Ganga riverfront", "Local bazaars"),
    ("Raipur", "Chhattisgarh", "Chhattisgarhi food", "Old Raipur heritage", "Lakefront walk", "Regional handicrafts"),
    ("Goa (Panaji)", "Goa", "Goan market food", "Fontainhas heritage", "Mandovi waterfront", "Local maker market"),
    ("South Goa (Margao)", "Goa", "Goan breakfast", "Old Margao heritage", "Coastal walk", "Traditional market stalls"),
    ("Ahmedabad", "Gujarat", "Gujarati snacks", "Old City heritage", "Sabarmati waterfront", "Textile market"),
    ("Bhuj", "Gujarat", "Kutchi food", "Bhuj heritage", "Lakeside walk", "Kutchi embroidery"),
    ("Kurukshetra", "Haryana", "Haryanvi breakfast", "Kurukshetra heritage", "Lakeside walk", "Local bazaars"),
    ("Shimla", "Himachal Pradesh", "Himachali food", "Mall Road heritage", "Woodland viewpoints", "Lakkar Bazaar crafts"),
    ("Manali", "Himachal Pradesh", "Himachali breakfast", "Old Manali heritage", "Valley walk", "Woollen crafts"),
    ("Ranchi", "Jharkhand", "Jharkhandi food", "Ranchi heritage", "Lake views", "Regional crafts"),
    ("Bengaluru", "Karnataka", "Bengaluru breakfast", "Old Bengaluru heritage", "Garden walk", "Local market stalls"),
    ("Mysuru", "Karnataka", "Mysuru breakfast", "Palace district heritage", "Lakeside walk", "Silk and craft bazaars"),
    ("Hampi", "Karnataka", "Karnataka home cooking", "Hampi heritage", "Riverside scenery", "Local craft stalls"),
    ("Coorg (Madikeri)", "Karnataka", "Kodava cuisine", "Madikeri heritage", "Coffee-country walk", "Local spice stalls"),
    ("Kochi", "Kerala", "Kerala breakfast", "Fort Kochi heritage", "Waterfront walk", "Spice and craft market"),
    ("Alappuzha", "Kerala", "Backwater-region food", "Canal-town heritage", "Backwater scenery", "Coir craft stalls"),
    ("Munnar", "Kerala", "Hill-station snacks", "Tea-country heritage", "Tea-hill viewpoints", "Tea and spice shops"),
    ("Bhopal", "Madhya Pradesh", "Bhopali food", "Old Bhopal heritage", "Upper Lake walk", "Local bazaars"),
    ("Ujjain", "Madhya Pradesh", "Malwa breakfast", "Ujjain heritage", "Shipra riverfront", "Old-town markets"),
    ("Khajuraho", "Madhya Pradesh", "Bundelkhandi food", "Temple-town heritage", "Countryside walk", "Local artisan stalls"),
    ("Mumbai", "Maharashtra", "Mumbai street food", "Fort district heritage", "Seafront walk", "Market lanes"),
    ("Pune", "Maharashtra", "Pune breakfast", "Old Pune heritage", "Riverside walk", "Neighbourhood markets"),
    ("Aurangabad", "Maharashtra", "Regional street food", "Old Aurangabad heritage", "Countryside viewpoints", "Local craft stalls"),
    ("Imphal", "Manipur", "Manipuri cooking", "Imphal heritage", "Foothill scenery", "Handloom markets"),
    ("Shillong", "Meghalaya", "Khasi food", "Shillong heritage", "Hill and lake scenery", "Local bazaar stalls"),
    ("Sohra", "Meghalaya", "Khasi home cooking", "Sohra heritage", "Valley viewpoints", "Regional crafts"),
    ("Aizawl", "Mizoram", "Mizo food", "Aizawl heritage", "Hillside views", "Local handlooms"),
    ("Kohima", "Nagaland", "Naga home cooking", "Kohima heritage", "Hill scenery", "Local craft markets"),
    ("Puri", "Odisha", "Odia snacks", "Puri heritage", "Coastal sunrise", "Odisha handicrafts"),
    ("Bhubaneswar", "Odisha", "Odia breakfast", "Old Town heritage", "Garden walk", "Regional handicrafts"),
    ("Amritsar", "Punjab", "Punjabi breakfast", "Old Amritsar heritage", "Countryside walk", "Old-city bazaars"),
    ("Jaipur", "Rajasthan", "Rajasthani breakfast", "Pink City heritage", "Aravalli viewpoints", "Block-print bazaars"),
    ("Udaipur", "Rajasthan", "Mewar food", "Old Udaipur heritage", "Lakeside sunset", "Local craft lanes"),
    ("Jaisalmer", "Rajasthan", "Desert-region food", "Fort quarter heritage", "Desert scenery", "Textile and craft stalls"),
    ("Jodhpur", "Rajasthan", "Marwari breakfast", "Blue City heritage", "Hill viewpoints", "Old-city bazaars"),
    ("Gangtok", "Sikkim", "Sikkimese snacks", "Gangtok heritage", "Mountain views", "Local artisan shops"),
    ("Chennai", "Tamil Nadu", "Chennai breakfast", "Old Madras heritage", "Coastal walk", "Local market lanes"),
    ("Madurai", "Tamil Nadu", "Madurai breakfast", "Old Madurai heritage", "Riverfront walk", "Traditional bazaars"),
    ("Ooty", "Tamil Nadu", "Nilgiri snacks", "Hill-station heritage", "Woodland views", "Tea and local produce"),
    ("Hyderabad", "Telangana", "Hyderabadi food", "Charminar district heritage", "Lakefront walk", "Local bazaars"),
    ("Agartala", "Tripura", "Tripuri food", "Agartala heritage", "Garden walk", "Bamboo crafts"),
    ("Agra", "Uttar Pradesh", "Agra snacks", "Mughal-era heritage", "Riverfront viewpoints", "Local artisan markets"),
    ("Varanasi", "Uttar Pradesh", "Banarasi breakfast", "Old Varanasi heritage", "Ganga riverfront", "Banarasi textile lanes"),
    ("Lucknow", "Uttar Pradesh", "Awadhi food", "Old Lucknow heritage", "Gomti riverfront", "Chikankari bazaars"),
    ("Rishikesh", "Uttarakhand", "Garhwali food", "Riverside-town heritage", "Foothill walk", "Local markets"),
    ("Nainital", "Uttarakhand", "Kumaoni food", "Hill-town heritage", "Lakeside views", "Local craft shops"),
    ("Kolkata", "West Bengal", "Bengali snacks", "Old Kolkata heritage", "Hooghly riverfront", "Neighbourhood markets"),
    ("Darjeeling", "West Bengal", "Hill-town snacks", "Darjeeling heritage", "Tea-country viewpoints", "Tea and craft shops"),
    ("Sri Vijaya Puram (Port Blair)", "Andaman and Nicobar Islands", "Island market food", "Port-town heritage", "Seafront walk", "Local crafts"),
    ("Chandigarh", "Chandigarh", "Punjabi breakfast", "Modernist city design", "Lakefront walk", "Neighbourhood markets"),
    ("Diu", "Dadra and Nagar Haveli and Daman and Diu", "Coastal Gujarati food", "Diu heritage", "Seaside walk", "Town market stalls"),
    ("New Delhi", "Delhi", "Delhi street food", "Old Delhi heritage", "City garden walk", "Historic bazaars"),
    ("Srinagar", "Jammu and Kashmir", "Kashmiri food", "Old Srinagar heritage", "Lakeside views", "Local craft markets"),
    ("Leh", "Ladakh", "Ladakhi food", "Old Leh heritage", "Highland scenery", "Handmade market goods"),
    ("Kavaratti", "Lakshadweep", "Island food", "Island community heritage", "Coastal scenery", "Local handicrafts"),
    ("Puducherry", "Puducherry", "Local coastal food", "French Quarter heritage", "Promenade walk", "Local artisan shops"),
)

AVAILABILITY_DAYS = 90
ACTIVITY_THEMES = (
    ("food", "tasting", 450, time(8, 30)),
    ("heritage", "tour", 550, time(11)),
    ("nature", "walk", 650, time(15)),
    ("shopping", "visit", 350, time(17, 30)),
)


class Command(BaseCommand):
    help = "Add fictional nationwide listings and extend their demo availability without replacing existing rows."

    @transaction.atomic
    def handle(self, *args, **options):
        today = timezone.localdate()
        dates = [today + timedelta(days=offset) for offset in range(AVAILABILITY_DAYS)]
        tags = {
            label: Tag.objects.get_or_create(name=label, defaults={"is_interest": True})[0]
            for label, _, _, _ in ACTIVITY_THEMES
        }
        cities = [
            Destination(
                slug=slugify(name), name=name, region=region,
                description=f"Explore sample stays, local rides and guided experiences in {name}.",
            )
            for name, region, *_ in DESTINATIONS
        ]
        # Acquire the same lock on every run before checking for missing rows.
        first = cities[0]
        anchor, _ = Destination.objects.get_or_create(
            slug=first.slug,
            defaults={"name": first.name, "region": first.region, "description": first.description},
        )
        Destination.objects.select_for_update().get(pk=anchor.pk)
        Destination.objects.bulk_create(cities[1:], ignore_conflicts=True)
        destinations = Destination.objects.in_bulk([city.slug for city in cities], field_name="slug")

        categories = ("Stay", "Transport", "Experiences")
        expected_providers = {
            (destination.pk, f"{destination.name} Demo {category}"): category
            for destination in destinations.values() for category in categories
        }
        providers = {
            (provider.destination_id, provider.name): provider
            for provider in Provider.objects.filter(destination__in=destinations.values())
        }
        missing_providers = [
            Provider(destination_id=city_id, name=name, business_category=category,
                     email="india-demo@example.invalid")
            for (city_id, name), category in expected_providers.items()
            if (city_id, name) not in providers
        ]
        for provider in Provider.objects.bulk_create(missing_providers):
            providers[provider.destination_id, provider.name] = provider

        existing_listings = {
            (listing.provider_id, listing.title): listing
            for listing in ServiceListing.objects.filter(provider__destination__in=destinations.values())
        }
        new_listings = []
        schedules = []
        for name, _, *attractions in DESTINATIONS:
            destination = destinations[slugify(name)]
            services = [
                ("Stay", "stay", "Local guesthouse", 1800, PER_ROOM_NIGHT, 2, None, None),
                ("Stay", "stay", "Boutique homestay", 2800, PER_ROOM_NIGHT, 2, None, None),
                ("Transport", "ride", "Local city transfer", 1050, PER_VEHICLE, 4, None, None),
                ("Transport", "ride", "Group transfer", 2250, PER_VEHICLE, 8, None, None),
            ]
            services.extend(
                ("Experiences", "activity", f"{attraction} {format_name}", price, PER_PERSON, 12, start, tags[label])
                for attraction, (label, format_name, price, start) in zip(attractions, ACTIVITY_THEMES, strict=True)
            )
            for category, kind, title, price, unit, capacity, start, tag in services:
                provider = providers[destination.pk, f"{destination.name} Demo {category}"]
                listing = existing_listings.get((provider.pk, title))
                if listing is None:
                    listing = ServiceListing(
                        provider=provider, title=title, category=kind, area=name, price=price, price_unit=unit,
                        capacity=capacity, duration_minutes=90 if start else None,
                        description="Illustrative service from a fictional provider. Rates and availability are samples.",
                    )
                    new_listings.append((listing, tag))
                end = (datetime.combine(today, start) + timedelta(minutes=90)).time() if start else None
                quantity = {"stay": 8, "ride": 3, "activity": capacity}[kind]
                schedules.append((listing, start, end, quantity))

        ServiceListing.objects.bulk_create([listing for listing, _ in new_listings])
        listing_tags = ServiceListing.tags.through
        listing_tags.objects.bulk_create([
            listing_tags(servicelisting=listing, tag=tag) for listing, tag in new_listings if tag
        ])
        existing_slots = set(AvailabilitySlot.objects.filter(
            date__range=(dates[0], dates[-1]),
            listing_id__in=[listing.pk for listing, _, _, _ in schedules],
        ).values_list("listing_id", "date", "start_time"))
        new_slots = [
            AvailabilitySlot(listing=listing, date=day, start_time=start, end_time=end, available_quantity=quantity)
            for listing, start, end, quantity in schedules for day in dates
            if (listing.pk, day, start) not in existing_slots
        ]
        AvailabilitySlot.objects.bulk_create(new_slots, batch_size=1000)
        self.stdout.write(self.style.SUCCESS(
            f"Nationwide catalogue checked for {len(DESTINATIONS)} destinations. Added {len(new_slots)} demo slots."
        ))
