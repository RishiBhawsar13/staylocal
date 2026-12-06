from django.contrib import admin
from .models import AvailabilitySlot, Destination, Provider, Quote, QuoteItem, ServiceListing, Tag, TripRequest
from .services.quotes import quotes_for

admin.site.register([Destination, Tag, TripRequest])


@admin.register(Provider)
class ProviderAdmin(admin.ModelAdmin):
    list_display = ("name", "destination", "business_category", "is_active")
    list_filter = ("destination", "business_category", "is_active")
    search_fields = ("name",)


@admin.register(ServiceListing)
class ListingAdmin(admin.ModelAdmin):
    list_display = ("title", "provider", "category", "price", "price_unit", "capacity", "status")
    list_filter = ("category", "status", "provider__destination", "tags")
    search_fields = ("title", "provider__name")


@admin.register(AvailabilitySlot)
class SlotAdmin(admin.ModelAdmin):
    list_display = ("listing", "date", "start_time", "end_time", "available_quantity")
    list_filter = ("listing__category", "date")


class ItemInline(admin.TabularInline):
    model = QuoteItem
    extra = 0
    readonly_fields = [f.name for f in QuoteItem._meta.fields if f.name != "quote"]
    can_delete = False


@admin.register(Quote)
class QuoteAdmin(admin.ModelAdmin):
    list_display = ("reference", "operator", "total", "status", "created_at")
    list_filter = ("status", "created_at")
    inlines = [ItemInline]

    def get_queryset(self, request):
        return quotes_for(request.user)
