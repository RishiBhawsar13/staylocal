from django import template
from ..services.pricing import format_inr

register = template.Library()
register.filter("inr", format_inr)
