from functools import wraps

from django.contrib.auth import authenticate, login, logout
from django.http import HttpResponseForbidden
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme

from .views import SESSION_FAMILY_KEY

ADMIN_INVALID_CREDENTIALS_ERROR = (
    "اسم المستخدم أو كلمة المرور غير صحيحة، أو ليس لديك صلاحية الوصول."
)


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


@staff_required
def dashboard_home_view(request):
    """Temporary protected dashboard landing view (to be expanded in TASK-08)."""
    return render(request, "beneficiaries/dashboard/index.html")
