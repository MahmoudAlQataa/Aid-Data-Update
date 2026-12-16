from functools import wraps

from django.contrib.auth import authenticate, login, logout
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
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
from .services import parse_and_validate_admin_family, save_admin_family
from .views import SESSION_FAMILY_KEY

ADMIN_INVALID_CREDENTIALS_ERROR = (
    "اسم المستخدم أو كلمة المرور غير صحيحة، أو ليس لديك صلاحية الوصول."
)
DASHBOARD_PAGE_SIZE = 50


def staff_required(view_func):
    """Ensure the request belongs to an authenticated staff user."""

    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            login_url = reverse("dashboard_login")
            return redirect(f"{login_url}?next={request.get_full_path()}")
        if not request.user.is_staff:
            return HttpResponseForbidden("ليس لديك صلاحية للوصول إلى لوحة التحكم.")
        return view_func(request, *args, **kwargs)

    return _wrapped


def dashboard_login_view(request):
    """Authenticate an admin/staff user for the dashboard."""
    if request.user.is_authenticated and request.user.is_staff:
        return redirect("dashboard_home")

    error_message = None
    username = ""
    next_url = request.POST.get("next") or request.GET.get("next") or ""

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")

        if not username or not password:
            error_message = "يرجى إدخال اسم المستخدم وكلمة المرور."
        else:
            user = authenticate(request, username=username, password=password)
            if user is not None and user.is_active and user.is_staff:
                login(request, user)
                # Keep admin and beneficiary sessions strictly separated.
                request.session.pop(SESSION_FAMILY_KEY, None)
                if next_url and url_has_allowed_host_and_scheme(
                    next_url, allowed_hosts={request.get_host()}
                ):
                    return redirect(next_url)
                return redirect("dashboard_home")
            error_message = ADMIN_INVALID_CREDENTIALS_ERROR

    return render(
        request,
        "beneficiaries/dashboard/login.html",
        {
            "error_message": error_message,
            "username": username,
            "next_url": next_url,
        },
    )


def dashboard_logout_view(request):
    """Log out the current staff user and redirect to the admin login page."""
    logout(request)
    return redirect("dashboard_login")


def _get_family_request_status(family):
    """Return (status_code, status_label) for a Family row."""
    try:
        update_request = family.update_request
    except UpdateRequest.DoesNotExist:
        return "not_submitted", "لم يقدم بعد"
    return update_request.status, update_request.get_status_display()


def _build_dashboard_context(request):
    """Filter, search, and paginate Family records for the admin table."""
    q = request.GET.get("q", "").strip()
    request_status = request.GET.get("request_status", "").strip()
    marital_status_id = request.GET.get("marital_status", "").strip()
    housing_status_id = request.GET.get("housing_status", "").strip()
    gender_id = request.GET.get("gender", "").strip()

    queryset = (
        Family.objects.select_related(
            "head_gender",
            "marital_status",
            "housing_status",
            "update_request",
        )
        .order_by("id")
    )

    if q:
        if q.isdigit():
            queryset = queryset.filter(
                Q(head_national_id__startswith=q) | Q(spouse_national_id__startswith=q)
            )
        else:
            queryset = queryset.filter(
                Q(head_full_name__icontains=q) | Q(spouse_full_name__icontains=q)
            )

    if request_status == "not_submitted":
        queryset = queryset.filter(update_request__isnull=True)
    elif request_status in (
        UpdateRequest.Status.PENDING,
        UpdateRequest.Status.APPROVED,
    ):
        queryset = queryset.filter(update_request__status=request_status)

    if marital_status_id.isdigit():
        queryset = queryset.filter(marital_status_id=int(marital_status_id))
    if housing_status_id.isdigit():
        queryset = queryset.filter(housing_status_id=int(housing_status_id))
    if gender_id.isdigit():
        queryset = queryset.filter(head_gender_id=int(gender_id))

    paginator = Paginator(queryset, DASHBOARD_PAGE_SIZE)
    page_obj = paginator.get_page(request.GET.get("page"))

    rows = []
    for family in page_obj.object_list:
        status_code, status_label = _get_family_request_status(family)
        hide_spouse = family.marital_status.code in ("single", "divorced")
        rows.append(
            {
                "family": family,
                "status_code": status_code,
                "status_label": status_label,
                "spouse_national_id_display": "-" if hide_spouse or not family.spouse_national_id else family.spouse_national_id,
                "spouse_full_name_display": "-" if hide_spouse or not family.spouse_full_name else family.spouse_full_name,
            }
        )

    return {
        "page_obj": page_obj,
        "rows": rows,
        "total_count": paginator.count,
        "filters": {
            "q": q,
            "request_status": request_status,
            "marital_status": marital_status_id,
            "housing_status": housing_status_id,
            "gender": gender_id,
        },
        "genders": Gender.objects.filter(is_active=True),
        "marital_statuses": MaritalStatus.objects.filter(is_active=True),
        "housing_statuses": HousingStatus.objects.filter(is_active=True),
        "injury_types": InjuryType.objects.filter(is_active=True),
        "special_case_types": SpecialCaseType.objects.filter(is_active=True),
    }


def _build_requests_context(request):
    """Filter, tabulate, search, and paginate UpdateRequest records for the admin requests table."""
    active_tab = request.GET.get("tab", UpdateRequest.Status.PENDING).strip()
    valid_tabs = [
        UpdateRequest.Status.PENDING,
        UpdateRequest.Status.APPROVED,
        UpdateRequest.Status.REJECTED,
    ]
    if active_tab not in valid_tabs:
        active_tab = UpdateRequest.Status.PENDING

    # Counters across all tabs
    pending_count = UpdateRequest.objects.filter(
        status=UpdateRequest.Status.PENDING
    ).count()
    approved_count = UpdateRequest.objects.filter(
        status=UpdateRequest.Status.APPROVED
    ).count()
    rejected_count = UpdateRequest.objects.filter(
        status=UpdateRequest.Status.REJECTED
    ).count()

    base_qs = UpdateRequest.objects.select_related("family", "reviewed_by")

    # Tab ordering: pending -> oldest first (submitted_at asc), others -> newest reviewed first (-reviewed_at, -id)
    if active_tab == UpdateRequest.Status.PENDING:
        base_qs = base_qs.filter(status=UpdateRequest.Status.PENDING).order_by(
            "submitted_at", "id"
        )
    elif active_tab == UpdateRequest.Status.APPROVED:
        base_qs = base_qs.filter(status=UpdateRequest.Status.APPROVED).order_by(
            "-reviewed_at", "-id"
        )
    else:
        base_qs = base_qs.filter(status=UpdateRequest.Status.REJECTED).order_by(
            "-reviewed_at", "-id"
        )

    # Search filter
    query = request.GET.get("q", "").strip()
    if query:
        if query.isdigit():
            base_qs = base_qs.filter(
                Q(family__head_national_id__startswith=query)
                | Q(spouse_national_id__startswith=query)
            )
        else:
            base_qs = base_qs.filter(
                Q(head_full_name__icontains=query)
                | Q(spouse_full_name__icontains=query)
            )

    paginator = Paginator(base_qs, DASHBOARD_PAGE_SIZE)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    query_params = request.GET.copy()
    query_params.pop("page", None)

    return {
        "page_obj": page_obj,
        "requests": page_obj.object_list,
        "total_count": paginator.count,
        "active_tab": active_tab,
        "counts": {
            "pending": pending_count,
            "approved": approved_count,
            "rejected": rejected_count,
        },
        "query": query,
        "query_string": query_params.urlencode(),
    }


@staff_required
def dashboard_requests_view(request):
    """Display the admin requests management page with tabs, live search, and pagination."""
    context = _build_requests_context(request)
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return render(
            request,
            "beneficiaries/dashboard/_requests_table_section.html",
            context,
        )
    return render(
        request,
        "beneficiaries/dashboard/requests.html",
        context,
    )


def _serialize_family_detail(family):
    """Serialize a Family record and its read-only FamilyMembers for the preview modal."""
    status_code, status_label = _get_family_request_status(family)
    members_qs = family.members.select_related(
        "injury_type", "special_case_type"
    ).order_by("id")
    members = []
    for member in members_qs:
        statuses = []
        if member.is_orphan:
            statuses.append("يتيم")
        if member.is_child:
            statuses.append("طفل")
        if member.is_injured:
            statuses.append("جريح")
        if member.is_special_case:
            statuses.append("حالة خاصة")
        if member.is_martyr:
            statuses.append("شهيد")
        members.append(
            {
                "id": member.id,
                "national_id": member.national_id,
                "full_name": member.full_name,
                "statuses": statuses,
                "birth_date": member.birth_date.isoformat() if member.birth_date else "",
                "is_injured": member.is_injured,
                "injury_date": member.injury_date.isoformat() if member.injury_date else "",
                "injury_type_name": member.injury_type.name_ar if member.injury_type else "",
                "injury_notes": member.injury_notes,
                "is_martyr": member.is_martyr,
                "martyrdom_date": member.martyrdom_date.isoformat() if member.martyrdom_date else "",
                "is_special_case": member.is_special_case,
                "special_case_type_name": (
                    member.special_case_type.name_ar if member.special_case_type else ""
                ),
                "special_case_notes": member.special_case_notes,
            }
        )

    return {
        "id": family.id,
        "head_national_id": family.head_national_id,
        "head_full_name": family.head_full_name,
        "head_gender_id": family.head_gender_id,
        "head_gender_name": family.head_gender.name_ar,
        "marital_status_id": family.marital_status_id,
        "marital_status_code": family.marital_status.code,
        "marital_status_name": family.marital_status.name_ar,
        "mobile_1": family.mobile_1,
        "mobile_2": family.mobile_2 or "",
        "family_size": family.family_size,
        "housing_status_id": family.housing_status_id,
        "housing_status_name": family.housing_status.name_ar,
        "head_is_injured": family.head_is_injured,
        "head_injury_date": family.head_injury_date.isoformat() if family.head_injury_date else "",
        "head_injury_type_id": family.head_injury_type_id,
        "head_injury_type_name": family.head_injury_type.name_ar if family.head_injury_type else "",
        "head_injury_notes": family.head_injury_notes,
        "head_is_special_case": family.head_is_special_case,
        "head_special_case_type_id": family.head_special_case_type_id,
        "head_special_case_type_name": (
            family.head_special_case_type.name_ar if family.head_special_case_type else ""
        ),
        "head_special_case_notes": family.head_special_case_notes,
        "spouse_national_id": family.spouse_national_id or "",
        "spouse_full_name": family.spouse_full_name,
        "spouse_is_injured": family.spouse_is_injured,
        "spouse_injury_date": family.spouse_injury_date.isoformat() if family.spouse_injury_date else "",
        "spouse_injury_type_id": family.spouse_injury_type_id,
        "spouse_injury_type_name": (
            family.spouse_injury_type.name_ar if family.spouse_injury_type else ""
        ),
        "spouse_injury_notes": family.spouse_injury_notes,
        "spouse_is_martyr": family.spouse_is_martyr,
        "spouse_martyrdom_date": (
            family.spouse_martyrdom_date.isoformat() if family.spouse_martyrdom_date else ""
        ),
        "spouse_is_special_case": family.spouse_is_special_case,
        "spouse_special_case_type_id": family.spouse_special_case_type_id,
        "spouse_special_case_type_name": (
            family.spouse_special_case_type.name_ar if family.spouse_special_case_type else ""
        ),
        "spouse_special_case_notes": family.spouse_special_case_notes,
        "request_status_code": status_code,
        "request_status_label": status_label,
        "members": members,
    }


@staff_required
@require_POST
def dashboard_family_create_view(request):
    """Validate and create a new original Family record from the admin modal."""
    cleaned_data, errors = parse_and_validate_admin_family(request.POST, family=None)
    if errors:
        return JsonResponse({"ok": False, "errors": errors}, status=400)

    created = save_admin_family(cleaned_data, family=None)
    created = Family.objects.select_related(
        "head_gender",
        "marital_status",
        "housing_status",
        "head_injury_type",
        "head_special_case_type",
        "spouse_injury_type",
        "spouse_special_case_type",
        "update_request",
    ).get(id=created.id)
    return JsonResponse({"ok": True, "family": _serialize_family_detail(created)}, status=201)


@staff_required
def dashboard_family_detail_view(request, family_id):
    """Return full Family details and read-only FamilyMembers as JSON for the modal."""
    family = get_object_or_404(
        Family.objects.select_related(
            "head_gender",
            "marital_status",
            "housing_status",
            "head_injury_type",
            "head_special_case_type",
            "spouse_injury_type",
            "spouse_special_case_type",
            "update_request",
        ),
        id=family_id,
    )
    return JsonResponse({"ok": True, "family": _serialize_family_detail(family)})


@staff_required
@require_POST
def dashboard_family_update_view(request, family_id):
    """Validate and update an original Family record from the admin modal."""
    family = get_object_or_404(Family, id=family_id)
    cleaned_data, errors = parse_and_validate_admin_family(request.POST, family=family)
    if errors:
        return JsonResponse({"ok": False, "errors": errors}, status=400)

    updated = save_admin_family(cleaned_data, family=family)
    updated = Family.objects.select_related(
        "head_gender",
        "marital_status",
        "housing_status",
        "head_injury_type",
        "head_special_case_type",
        "spouse_injury_type",
        "spouse_special_case_type",
        "update_request",
    ).get(id=updated.id)
    return JsonResponse({"ok": True, "family": _serialize_family_detail(updated)})


@staff_required
@require_POST
def dashboard_family_delete_view(request, family_id):
    """Delete a Family record and all cascaded child records."""
    family = get_object_or_404(Family, id=family_id)
    family.delete()
    return JsonResponse({"ok": True})


@staff_required
def dashboard_home_view(request):
    """Display the admin dashboard table with pagination, filters, and live search."""
    context = _build_dashboard_context(request)
    is_partial = (
        request.GET.get("partial") == "1"
        or request.headers.get("X-Requested-With") == "XMLHttpRequest"
    )
    if is_partial:
        return render(request, "beneficiaries/dashboard/_table_section.html", context)
    return render(request, "beneficiaries/dashboard/index.html", context)
