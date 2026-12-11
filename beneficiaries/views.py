from django.core.exceptions import ValidationError
from django.http import HttpResponse
from django.shortcuts import redirect, render

from .models import Family
from .validators import validate_mobile_last4, validate_national_id

SPOUSE_LOGIN_ERROR = (
    "هذا الرقم مسجل ضمن أسرة، يرجى الدخول برقم هوية رب الأسرة"
)
INVALID_CREDENTIALS_ERROR = (
    "رقم الهوية أو رقم الجوال غير صحيح، يرجى المحاولة مرة أخرى أو مراجعة المسؤول"
)
SESSION_FAMILY_KEY = "beneficiary_family_id"


def login_view(request):
    """Authenticate a head of household using 9-digit national ID and last 4 mobile digits."""
    if request.session.get(SESSION_FAMILY_KEY):
        return redirect("review")

    error_message = None
    national_id = ""

    if request.method == "POST":
        national_id = request.POST.get("national_id", "").strip()
        mobile_last4 = request.POST.get("mobile_last4", "").strip()

        try:
            validate_national_id(national_id)
            validate_mobile_last4(mobile_last4)
        except ValidationError as exc:
            error_message = exc.message
        else:
            family = Family.objects.filter(head_national_id=national_id).first()
            if family is not None:
                if family.mobile_1[-4:] == mobile_last4:
                    request.session[SESSION_FAMILY_KEY] = family.id
                    return redirect("review")
                error_message = INVALID_CREDENTIALS_ERROR
            elif Family.objects.filter(spouse_national_id=national_id).exists():
                error_message = SPOUSE_LOGIN_ERROR
            else:
                error_message = INVALID_CREDENTIALS_ERROR

    return render(
        request,
        "beneficiaries/login.html",
        {
            "error_message": error_message,
            "national_id": national_id,
        },
    )


def logout_view(request):
    """Clear the beneficiary session and redirect to the login page."""
    request.session.flush()
    return redirect("login")


def review_view(request):
    """Protected beneficiary review endpoint (placeholder until TASK-04 UI)."""
    family_id = request.session.get(SESSION_FAMILY_KEY)
    if not family_id:
        return redirect("login")

    family = Family.objects.filter(id=family_id).first()
    if family is None:
        request.session.flush()
        return redirect("login")

    return HttpResponse(
        f'<html lang="ar" dir="rtl"><body>'
        f"<h1>مرحباً {family.head_full_name}</h1>"
        f'<form method="post" action="/logout/">'
        f'<button type="submit">تسجيل الخروج</button>'
        f"</form></body></html>"
    )
