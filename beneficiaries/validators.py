import re
from datetime import date

from django.core.exceptions import ValidationError
from django.utils import timezone

NATIONAL_ID_RE = re.compile(r"^[0-9]{9}$")
MOBILE_NUMBER_RE = re.compile(r"^05[0-9]{8}$")
MOBILE_LAST4_RE = re.compile(r"^[0-9]{4}$")


def validate_national_id(value):
    """Validate that a national ID consists of exactly 9 ASCII digits."""
    if not isinstance(value, str) or not NATIONAL_ID_RE.fullmatch(value.strip()):
        raise ValidationError("رقم الهوية يجب أن يتكون من 9 أرقام إنجليزية فقط.")


def validate_mobile_number(value):
    """Validate that a mobile number is 10 ASCII digits starting with 05."""
    if not isinstance(value, str) or not MOBILE_NUMBER_RE.fullmatch(value.strip()):
        raise ValidationError("رقم الجوال يجب أن يتكون من 10 أرقام ويبدأ بـ 05.")


def validate_mobile_last4(value):
    """Validate that the last 4 digits of a mobile number are 4 ASCII digits."""
    if not isinstance(value, str) or not MOBILE_LAST4_RE.fullmatch(value.strip()):
        raise ValidationError("آخر 4 أرقام من الجوال يجب أن تتكون من 4 أرقام إنجليزية.")


def validate_not_future_date(value, reference_date=None):
    """Validate that a date is not in the future."""
    if not isinstance(value, date):
        raise ValidationError("صيغة التاريخ غير صالحة.")
    today = reference_date or timezone.localdate()
    if value > today:
        raise ValidationError("لا يمكن إدخال تاريخ في المستقبل.")


def validate_child_age(birth_date, reference_date=None):
    """Validate that a child's age is at most 15 years on the reference date."""
    today = reference_date or timezone.localdate()
    validate_not_future_date(birth_date, reference_date=today)
    age = (
        today.year
        - birth_date.year
        - ((today.month, today.day) < (birth_date.month, birth_date.day))
    )
    if age > 15:
        raise ValidationError("عمر الطفل يجب أن يكون 15 سنة أو أقل.")
