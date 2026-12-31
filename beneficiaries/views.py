from django.conf import settings
from django.contrib import messages
from django.contrib.auth import logout
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from .models import (
    Family,
    Gender,
    HousingStatus,
    InjuryType,
    MaritalStatus,
    SpecialCaseType,
    UpdateRequest,
)
from .services import (
    MAX_MEMBER_CARDS,
    FormErrors,
    beneficiary_lockout_key,
    get_client_ip,
    get_login_lock_error,
    ip_lockout_key,
    parse_and_validate_review_submission,
    record_login_failure,
    reset_login_failures,
    save_update_request,
)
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
        id_key = beneficiary_lockout_key(national_id) if national_id else None
        ip_key = ip_lockout_key(get_client_ip(request))

        lock_error = get_login_lock_error(id_key, ip_key)
        if lock_error:
            error_message = lock_error
        else:
            try:
                validate_national_id(national_id)
                validate_mobile_last4(mobile_last4)
            except ValidationError as exc:
                error_message = exc.message
            else:
                family = Family.objects.filter(head_national_id=national_id).first()
                if family is not None and family.mobile_1[-4:] == mobile_last4:
                    reset_login_failures(id_key)
                    # End any staff session and get a new session key (no session fixation).
                    logout(request)
                    request.session[SESSION_FAMILY_KEY] = family.id
                    return redirect("review")
                if family is None and Family.objects.filter(
                    spouse_national_id=national_id
                ).exists():
                    error_message = SPOUSE_LOGIN_ERROR
                else:
                    error_message = INVALID_CREDENTIALS_ERROR
                # Wrong mobile, unknown ID and spouse ID all count as failed attempts.
                record_login_failure(id_key, ip_key)

    return render(
        request,
        "beneficiaries/login.html",
        {
            "error_message": error_message,
            "national_id": national_id,
            "admin_contact_phone": settings.ADMIN_CONTACT_PHONE,
        },
    )


@require_POST
def logout_view(request):
    """Clear the beneficiary session (POST only) and redirect to the login page."""
    request.session.flush()
    return redirect("login")


def review_view(request):
    """Display the beneficiary review and edit page pre-filled from UpdateRequest or Family."""
    family_id = request.session.get(SESSION_FAMILY_KEY)
    if not family_id:
        return redirect("login")

    family = (
        Family.objects.select_related(
            "head_gender",
            "marital_status",
            "housing_status",
            "head_injury_type",
            "head_special_case_type",
            "spouse_injury_type",
            "spouse_special_case_type",
        )
        .filter(id=family_id)
        .first()
    )
    if family is None:
        request.session.flush()
        return redirect("login")

    update_request = (
        UpdateRequest.objects.select_related(
            "head_gender",
            "marital_status",
            "housing_status",
            "head_injury_type",
            "head_special_case_type",
            "spouse_injury_type",
            "spouse_special_case_type",
        )
        .filter(family=family)
        .first()
    )

    if update_request is not None:
        source = update_request
        members = list(
            update_request.members.select_related(
                "injury_type", "special_case_type"
            ).order_by("id")
        )
        status_code = update_request.status
        status_label = update_request.get_status_display()
    else:
        source = family
        members = list(
            family.members.select_related(
                "injury_type", "special_case_type"
            ).order_by("id")
        )
        status_code = "not_submitted"
        status_label = "لم يقدم بعد"

    is_readonly = status_code == UpdateRequest.Status.APPROVED
    rejection_note = (
        update_request.rejection_note
        if (update_request is not None and status_code == UpdateRequest.Status.REJECTED)
        else ""
    )
    errors = FormErrors(beneficiary=True)

    if request.method == "POST":
        if is_readonly:
            errors.add("لا يمكن تعديل الطلب بعد قبوله واعتماده.")
        else:
            cleaned_data, errors, form_state = parse_and_validate_review_submission(
                request.POST, family
            )
            if not errors:
                save_update_request(family, cleaned_data)
                messages.success(
                    request, "تم حفظ التعديلات وإرسال الطلب للمراجعة بنجاح."
                )
                return redirect("review")
            source = form_state["source"]
            members = form_state["members"]

    context = {
        "family": family,
        "source": source,
        "members": members,
        "status_code": status_code,
        "status_label": status_label,
        "is_readonly": is_readonly,
        "rejection_note": rejection_note,
        "errors": errors,
        # Amendment 9.1: messages under their fields, member-card errors on each
        # member (`member.field_errors`), and the rest in the summary.
        "field_errors": errors.fields,
        "general_errors": errors.general,
        "has_field_errors": bool(errors.fields or errors.members),
        "genders": Gender.objects.filter(is_active=True),
        "marital_statuses": MaritalStatus.objects.filter(is_active=True),
        "housing_statuses": HousingStatus.objects.filter(is_active=True),
        "special_case_types": SpecialCaseType.objects.filter(is_active=True),
        "injury_types": InjuryType.objects.filter(is_active=True),
        "admin_contact_phone": settings.ADMIN_CONTACT_PHONE,
        "max_member_cards": MAX_MEMBER_CARDS,
    }
    response = render(request, "beneficiaries/review.html", context)
    if request.method == "POST" and is_readonly:
        response.status_code = 403
    return response
