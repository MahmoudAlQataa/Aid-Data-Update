from functools import wraps

from django.contrib.auth import authenticate, login, logout
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponseForbidden
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme

from .models import Family, Gender, HousingStatus, MaritalStatus, UpdateRequest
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
    }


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
