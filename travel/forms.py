from decimal import Decimal
from django import forms
from django.utils import timezone
from .models import Destination, Tag
from .services.packages import TripParams


class DestinationChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, destination):
        return f"{destination.name} · {destination.region}"


class TripForm(forms.Form):
    destination = DestinationChoiceField(
        queryset=Destination.objects.order_by("name"), empty_label="Choose a destination",
    )
    arrival_date = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}))
    departure_date = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}),
                                     help_text="Same day as arrival for a day trip")
    travellers = forms.IntegerField(min_value=1, max_value=30)
    budget = forms.DecimalField(min_value=Decimal("1"), max_digits=10, decimal_places=2, label="Total budget (₹)")
    interests = forms.ModelMultipleChoiceField(queryset=Tag.objects.filter(is_interest=True), to_field_name="name",
                                               required=False, widget=forms.CheckboxSelectMultiple)

    def clean(self):
        data = super().clean()
        a, d = data.get("arrival_date"), data.get("departure_date")
        if a and a < timezone.localdate():
            self.add_error("arrival_date", "Arrival cannot be in the past.")
        if a and d:
            if d < a:
                self.add_error("departure_date", "Departure cannot be before arrival.")
            elif (d - a).days > 14:
                self.add_error("departure_date", "Trips longer than 14 nights are not supported in this demo.")
        return data

    def to_params(self):
        c = self.cleaned_data
        return TripParams(c["destination"], c["arrival_date"], c["departure_date"], c["travellers"],
                          c["budget"], [t.name for t in c["interests"]])
