import uuid
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from .services.pricing import FIXED_GROUP, PER_PERSON, PER_ROOM_NIGHT, PER_VEHICLE


class Destination(models.Model):
    name = models.CharField(max_length=80)
    slug = models.SlugField(unique=True)
    region = models.CharField(max_length=80)
    description = models.TextField()

    def __str__(self):
        return self.name


class Tag(models.Model):
    name = models.CharField(max_length=40, unique=True)
    is_interest = models.BooleanField(default=False, help_text="Shown as an interest chip in the planner")

    def __str__(self):
        return self.name


class Provider(models.Model):
    destination = models.ForeignKey(Destination, on_delete=models.CASCADE, related_name="providers")
    name = models.CharField(max_length=120)
    business_category = models.CharField(max_length=60)
    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name


class ServiceListing(models.Model):
    STAY, RIDE, ACTIVITY = "stay", "ride", "activity"
    CATEGORIES = [(STAY, "Stay"), (RIDE, "Ride"), (ACTIVITY, "Activity")]
    UNITS = [(PER_PERSON, "per person"), (PER_ROOM_NIGHT, "per room per night"),
             (PER_VEHICLE, "per vehicle"), (FIXED_GROUP, "fixed group price")]
    STATUSES = [("active", "Active"), ("inactive", "Inactive")]

    provider = models.ForeignKey(Provider, on_delete=models.CASCADE, related_name="listings")
    category = models.CharField(max_length=10, choices=CATEGORIES)
    title = models.CharField(max_length=140)
    description = models.TextField(blank=True)
    area = models.CharField(max_length=80)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    price_unit = models.CharField(max_length=20, choices=UNITS)
    capacity = models.PositiveIntegerField(default=2, help_text="Per room / vehicle / group maximum")
    duration_minutes = models.PositiveIntegerField(null=True, blank=True)
    tags = models.ManyToManyField(Tag, blank=True, related_name="listings")
    status = models.CharField(max_length=10, choices=STATUSES, default="active")

    def clean(self):
        if self.price is not None and self.price <= 0:
            raise ValidationError({"price": "Price must be greater than zero."})
        if self.capacity is not None and self.capacity < 1:
            raise ValidationError({"capacity": "Capacity must be at least 1."})

    def __str__(self):
        return f"{self.title} ({self.provider.name})"


class AvailabilitySlot(models.Model):
    """Demo availability. Real availability must be confirmed with the provider."""
    listing = models.ForeignKey(ServiceListing, on_delete=models.CASCADE, related_name="slots")
    date = models.DateField()
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
    available_quantity = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["date", "start_time"]

    def clean(self):
        if self.start_time and self.end_time and self.end_time <= self.start_time:
            raise ValidationError({"end_time": "End time must be after start time."})

    def __str__(self):
        return f"{self.listing.title} {self.date} {self.start_time or ''}"


class TripRequest(models.Model):
    destination = models.ForeignKey(Destination, on_delete=models.PROTECT)
    arrival_date = models.DateField()
    departure_date = models.DateField()
    travellers = models.PositiveIntegerField()
    budget = models.DecimalField(max_digits=10, decimal_places=2)
    interests = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.destination} {self.arrival_date}→{self.departure_date} x{self.travellers}"


def new_reference():
    return "SL-" + uuid.uuid4().hex[:8].upper()


class Quote(models.Model):
    STATUSES = [("pending_confirmation", "Pending provider confirmation"),
                ("confirmed", "Confirmed"), ("cancelled", "Cancelled")]
    reference = models.CharField(max_length=20, unique=True, default=new_reference)
    operator = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="quotes")
    trip_request = models.OneToOneField(TripRequest, on_delete=models.PROTECT)  # snapshot of the request
    total = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=24, choices=STATUSES, default="pending_confirmation")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        permissions = [("view_all_quotes", "Can view quotes created by other operators")]

    def __str__(self):
        return self.reference


class QuoteItem(models.Model):
    """Snapshot rows: later listing price edits never change a saved quote."""
    quote = models.ForeignKey(Quote, on_delete=models.CASCADE, related_name="items")
    listing = models.ForeignKey(ServiceListing, null=True, blank=True, on_delete=models.SET_NULL)
    category = models.CharField(max_length=10)
    provider_name = models.CharField(max_length=120)
    service_name = models.CharField(max_length=140)
    date = models.DateField()
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
    unit_rate = models.DecimalField(max_digits=10, decimal_places=2)
    price_unit = models.CharField(max_length=20)
    quantity = models.PositiveIntegerField()
    line_total = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        ordering = ["date", "start_time", "id"]
