"""Template filters for the admin dashboard (amendment 10.1)."""

from django import template

from ..services import format_admin_datetime

register = template.Library()


@register.filter
def admin_datetime(value):
    """Show a datetime in Asia/Gaza time as `Y-m-d hh:mm AM/PM`."""
    return format_admin_datetime(value)
