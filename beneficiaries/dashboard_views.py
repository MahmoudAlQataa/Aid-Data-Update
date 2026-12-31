from functools import wraps
import os

from django.contrib.auth import (
    authenticate,
    get_user_model,
    login,
    logout,
    update_session_auth_hash,
)
from django.core.exceptions import ValidationError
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
from .services import (
    EDITABLE_LOOKUPS,
    approve_update_request,
    build_request_diff,
    change_staff_password,
    count_lookup_usage,
    create_lookup_item,
    create_reviewer_account,
    delete_lookup_item,
    delete_reviewer_account,
    get_client_ip,
    get_editable_lookup_spec,
    get_login_lock_error,
    ip_lockout_key,
    record_login_failure,
    reset_login_failures,
    staff_lockout_key,
    parse_and_validate_admin_family,
    reject_update_request,
    reopen_update_request,
    save_admin_family,
    toggle_lookup_item_active,
    update_lookup_item,
)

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
        user_key = staff_lockout_key(username) if username else None
        ip_key = ip_lockout_key(get_client_ip(request))

        lock_error = get_login_lock_error(user_key, ip_key)
        if lock_error:
            error_message = lock_error
        elif not username or not password:
            error_message = "يرجى إدخال اسم المستخدم وكلمة المرور."
        else:
            user = authenticate(request, username=username, password=password)
            if user is not None and user.is_active and user.is_staff:
                reset_login_failures(user_key)
                # End any beneficiary session completely before the staff login.
                request.session.flush()
                login(request, user)
                if next_url and url_has_allowed_host_and_scheme(
                    next_url, allowed_hosts={request.get_host()}
                ):
                    return redirect(next_url)
                return redirect("dashboard_home")
            error_message = ADMIN_INVALID_CREDENTIALS_ERROR
            record_login_failure(user_key, ip_key)

    return render(
        request,
        "beneficiaries/dashboard/login.html",
        {
            "error_message": error_message,
            "username": username,
            "next_url": next_url,
        },
    )


@require_POST
def dashboard_logout_view(request):
    """Log out the current staff user (POST only) and redirect to the admin login page."""
    logout(request)
    return redirect("dashboard_login")


def _name_or_empty(obj):
    """Return a lookup's Arabic name, or an empty string when the FK is not set."""
    return obj.name_ar if obj is not None else ""


def _code_or_empty(obj):
    return obj.code if obj is not None else ""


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

    queryset = (
        Family.objects.select_related(
            "marital_status",
            "housing_status",
            "update_request",
            "last_updated_by",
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
        UpdateRequest.Status.REJECTED,
    ):
        queryset = queryset.filter(update_request__status=request_status)

    if marital_status_id.isdigit():
        queryset = queryset.filter(marital_status_id=int(marital_status_id))
    if housing_status_id.isdigit():
        queryset = queryset.filter(housing_status_id=int(housing_status_id))

    paginator = Paginator(queryset, DASHBOARD_PAGE_SIZE)
    page_obj = paginator.get_page(request.GET.get("page"))

    rows = []
    for family in page_obj.object_list:
        status_code, status_label = _get_family_request_status(family)
        hide_spouse = _code_or_empty(family.marital_status) in ("single", "divorced")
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
    update_request_id = None
    try:
        update_request_id = family.update_request.id
    except UpdateRequest.DoesNotExist:
        pass
    members_qs = family.members.select_related(
        "gender", "injury_type", "special_case_type"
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
                "gender_name": _name_or_empty(member.gender),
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
        "head_full_name": family.head_full_name or "",
        "head_gender_id": family.head_gender_id,
        "head_gender_name": _name_or_empty(family.head_gender),
        "head_birth_date": family.head_birth_date.isoformat() if family.head_birth_date else "",
        "marital_status_id": family.marital_status_id,
        "marital_status_code": _code_or_empty(family.marital_status),
        "marital_status_name": _name_or_empty(family.marital_status),
        "mobile_1": family.mobile_1,
        "mobile_2": family.mobile_2 or "",
        "family_size": family.family_size,
        "male_children_count": family.male_children_count,
        "female_children_count": family.female_children_count,
        "housing_status_id": family.housing_status_id,
        "housing_status_name": _name_or_empty(family.housing_status),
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
        "update_request_id": update_request_id,
        "last_updated_by": family.last_updated_by.username if family.last_updated_by else "",
        "members": members,
    }


def _member_statuses_list(member):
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
    return statuses


def _member_details_text(member):
    details = []
    if member.birth_date:
        details.append(f"ميلاد: {member.birth_date.isoformat()}")
    if member.is_injured:
        inj_type = member.injury_type.name_ar if member.injury_type else ""
        inj_date = member.injury_date.isoformat() if member.injury_date else ""
        inj_str = f"إصابة: {inj_type} ({inj_date})"
        if member.injury_notes:
            inj_str += f" - {member.injury_notes}"
        details.append(inj_str)
    if member.is_martyr:
        m_date = member.martyrdom_date.isoformat() if member.martyrdom_date else ""
        details.append(f"استشهاد: {m_date}")
    if member.is_special_case:
        sc_type = member.special_case_type.name_ar if member.special_case_type else ""
        sc_str = f"حالة خاصة: {sc_type}"
        if member.special_case_notes:
            sc_str += f" - {member.special_case_notes}"
        details.append(sc_str)
    return " | ".join(details)


def _serialize_request_detail(update_request):
    """Serialize an UpdateRequest along with its diff against the original Family."""
    diff = build_request_diff(update_request.family, update_request)

    serialized_member_diffs = []
    for item in diff["member_diffs"]:
        member = item["member"]
        serialized_member_diffs.append(
            {
                "national_id": item["national_id"],
                "full_name": member.full_name,
                "gender_name": _name_or_empty(member.gender),
                "change_type": item["change_type"],
                "statuses": _member_statuses_list(member),
                "details": _member_details_text(member),
                "changed_fields": item["changed_fields"],
            }
        )

    serialized_removed_members = [
        {
            "national_id": rm.national_id,
            "full_name": rm.full_name,
            "statuses": _member_statuses_list(rm),
        }
        for rm in diff["removed_members"]
    ]

    return {
        "id": update_request.id,
        "status": update_request.status,
        "status_label": update_request.get_status_display(),
        "can_review": update_request.status == UpdateRequest.Status.PENDING,
        "submitted_at": (
            update_request.submitted_at.strftime("%Y-%m-%d %H:%M")
            if update_request.submitted_at
            else ""
        ),
        "reviewed_at": (
            update_request.reviewed_at.strftime("%Y-%m-%d %H:%M")
            if update_request.reviewed_at
            else ""
        ),
        "reviewed_by": update_request.reviewed_by.username if update_request.reviewed_by else "",
        "rejection_note": update_request.rejection_note,
        "head_national_id": update_request.family.head_national_id,
        "head_full_name": update_request.head_full_name or "",
        "head_gender_name": _name_or_empty(update_request.head_gender),
        "head_birth_date": (
            update_request.head_birth_date.isoformat()
            if update_request.head_birth_date
            else ""
        ),
        "marital_status_code": _code_or_empty(update_request.marital_status),
        "marital_status_name": _name_or_empty(update_request.marital_status),
        "mobile_1": update_request.mobile_1,
        "mobile_2": update_request.mobile_2 or "-",
        "family_size": update_request.family_size,
        "male_children_count": update_request.male_children_count,
        "female_children_count": update_request.female_children_count,
        "housing_status_name": _name_or_empty(update_request.housing_status),
        "head_is_injured": update_request.head_is_injured,
        "head_injury_date": (
            update_request.head_injury_date.isoformat()
            if update_request.head_injury_date
            else ""
        ),
        "head_injury_type_name": (
            update_request.head_injury_type.name_ar
            if update_request.head_injury_type
            else ""
        ),
        "head_injury_notes": update_request.head_injury_notes,
        "head_is_special_case": update_request.head_is_special_case,
        "head_special_case_type_name": (
            update_request.head_special_case_type.name_ar
            if update_request.head_special_case_type
            else ""
        ),
        "head_special_case_notes": update_request.head_special_case_notes,
        "spouse_national_id": update_request.spouse_national_id or "-",
        "spouse_full_name": update_request.spouse_full_name or "-",
        "spouse_is_injured": update_request.spouse_is_injured,
        "spouse_injury_date": (
            update_request.spouse_injury_date.isoformat()
            if update_request.spouse_injury_date
            else ""
        ),
        "spouse_injury_type_name": (
            update_request.spouse_injury_type.name_ar
            if update_request.spouse_injury_type
            else ""
        ),
        "spouse_injury_notes": update_request.spouse_injury_notes,
        "spouse_is_martyr": update_request.spouse_is_martyr,
        "spouse_martyrdom_date": (
            update_request.spouse_martyrdom_date.isoformat()
            if update_request.spouse_martyrdom_date
            else ""
        ),
        "spouse_is_special_case": update_request.spouse_is_special_case,
        "spouse_special_case_type_name": (
            update_request.spouse_special_case_type.name_ar
            if update_request.spouse_special_case_type
            else ""
        ),
        "spouse_special_case_notes": update_request.spouse_special_case_notes,
        "diff": {
            "has_changes": diff["has_changes"],
            "family_changes": diff["family_changes"],
            "member_diffs": serialized_member_diffs,
            "removed_members": serialized_removed_members,
        },
    }


@staff_required
def dashboard_request_detail_view(request, request_id):
    """Return full UpdateRequest details and diff against original Family as JSON."""
    update_request = get_object_or_404(
        UpdateRequest.objects.select_related(
            "family",
            "family__head_gender",
            "family__marital_status",
            "family__housing_status",
            "family__head_injury_type",
            "family__head_special_case_type",
            "family__spouse_injury_type",
            "family__spouse_special_case_type",
            "head_gender",
            "marital_status",
            "housing_status",
            "head_injury_type",
            "head_special_case_type",
            "spouse_injury_type",
            "spouse_special_case_type",
            "reviewed_by",
        ),
        id=request_id,
    )
    return JsonResponse({"ok": True, "request": _serialize_request_detail(update_request)})


@staff_required
@require_POST
def dashboard_request_approve_view(request, request_id):
    """Approve a pending UpdateRequest and migrate data to Family/FamilyMember."""
    update_request = get_object_or_404(UpdateRequest, id=request_id)
    try:
        approve_update_request(update_request, reviewer=request.user)
    except ValidationError as exc:
        return JsonResponse({"ok": False, "errors": [exc.message]}, status=400)
    return JsonResponse(
        {"ok": True, "message": "تم قبول طلب التعديل وترحيل البيانات بنجاح."}
    )


@staff_required
@require_POST
def dashboard_request_reject_view(request, request_id):
    """Reject a pending UpdateRequest with an optional note."""
    update_request = get_object_or_404(UpdateRequest, id=request_id)
    rejection_note = request.POST.get("rejection_note", "").strip()
    try:
        reject_update_request(update_request, reviewer=request.user, note=rejection_note)
    except ValidationError as exc:
        return JsonResponse({"ok": False, "errors": [exc.message]}, status=400)
    return JsonResponse(
        {"ok": True, "message": "تم رفض طلب التعديل وإرسال الملاحظة للمستفيد."}
    )


@staff_required
@require_POST
def dashboard_request_reopen_view(request, request_id):
    """Reopen an approved UpdateRequest as rejected with a mandatory note."""
    update_request = get_object_or_404(UpdateRequest, id=request_id)
    reopen_note = request.POST.get("reopen_note", "").strip()
    try:
        reopen_update_request(update_request, reviewer=request.user, note=reopen_note)
    except ValidationError as exc:
        return JsonResponse({"ok": False, "errors": [exc.message]}, status=400)
    return JsonResponse(
        {"ok": True, "message": "تمت إعادة فتح الطلب وإرسال الملاحظة للمستفيد."}
    )


@staff_required
@require_POST
def dashboard_family_create_view(request):
    """Validate and create a new original Family record from the admin modal."""
    cleaned_data, errors = parse_and_validate_admin_family(request.POST, family=None)
    if errors:
        return JsonResponse({"ok": False, "errors": errors}, status=400)

    created = save_admin_family(cleaned_data, family=None, updated_by=request.user)
    created = Family.objects.select_related(
        "head_gender",
        "marital_status",
        "housing_status",
        "head_injury_type",
        "head_special_case_type",
        "spouse_injury_type",
        "spouse_special_case_type",
        "update_request",
        "last_updated_by",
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
            "last_updated_by",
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

    updated = save_admin_family(cleaned_data, family=family, updated_by=request.user)
    updated = Family.objects.select_related(
        "head_gender",
        "marital_status",
        "housing_status",
        "head_injury_type",
        "head_special_case_type",
        "spouse_injury_type",
        "spouse_special_case_type",
        "update_request",
        "last_updated_by",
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


def is_primary_admin(user):
    """Return True if the authenticated user matches ADMIN_USERNAME from environment."""
    admin_username = os.environ.get("ADMIN_USERNAME", "").strip()
    return bool(
        user
        and user.is_authenticated
        and admin_username
        and user.username == admin_username
    )


def primary_admin_required(view_func):
    """Ensure the request belongs to the primary admin defined by ADMIN_USERNAME."""

    @wraps(view_func)
    @staff_required
    def _wrapped(request, *args, **kwargs):
        if not is_primary_admin(request.user):
            return HttpResponseForbidden("ليس لديك صلاحية لإدارة حسابات المراجعين.")
        return view_func(request, *args, **kwargs)

    return _wrapped


def _serialize_lookup_item(lookup_key, item):
    usage_count = count_lookup_usage(lookup_key, item.id)
    return {
        "id": item.id,
        "name_ar": item.name_ar,
        "code": item.code,
        "is_active": item.is_active,
        "sort_order": item.sort_order,
        "usage_count": usage_count,
        "can_delete": usage_count == 0,
    }


def _build_settings_lookups_context():
    lookup_groups = []
    for key, (model_cls, label) in EDITABLE_LOOKUPS.items():
        items = [
            _serialize_lookup_item(key, item)
            for item in model_cls.objects.order_by("sort_order", "id")
        ]
        lookup_groups.append(
            {
                "key": key,
                "label": label,
                "items": items,
            }
        )
    return lookup_groups


@staff_required
def dashboard_settings_view(request):
    """Display the admin settings page with tabs for lookups, password, and accounts."""
    primary_admin = is_primary_admin(request.user)
    active_tab = request.GET.get("tab", "lookups").strip()
    valid_tabs = ["lookups", "password"]
    if primary_admin:
        valid_tabs.append("accounts")
    if active_tab not in valid_tabs:
        active_tab = "lookups"

    reviewer_accounts = []
    if primary_admin:
        admin_username = os.environ.get("ADMIN_USERNAME", "").strip()
        reviewer_accounts = list(
            get_user_model()
            .objects.filter(is_staff=True)
            .exclude(username=admin_username)
            .order_by("id")
        )

    return render(
        request,
        "beneficiaries/dashboard/settings.html",
        {
            "active_tab": active_tab,
            "is_primary_admin": primary_admin,
            "lookup_groups": _build_settings_lookups_context(),
            "reviewer_accounts": reviewer_accounts,
        },
    )


@staff_required
@require_POST
def dashboard_lookup_create_view(request, lookup_key):
    """Create a new item in one of the editable lookup tables."""
    try:
        item = create_lookup_item(lookup_key, request.POST.get("name_ar", ""))
    except ValidationError as exc:
        return JsonResponse({"ok": False, "errors": [exc.message]}, status=400)
    return JsonResponse(
        {
            "ok": True,
            "item": _serialize_lookup_item(lookup_key, item),
            "message": "تمت إضافة القيمة بنجاح.",
        },
        status=201,
    )


@staff_required
@require_POST
def dashboard_lookup_update_view(request, lookup_key, item_id):
    """Update the Arabic display name of an item in an editable lookup table."""
    try:
        model_cls, _ = get_editable_lookup_spec(lookup_key)
    except ValidationError as exc:
        return JsonResponse({"ok": False, "errors": [exc.message]}, status=400)

    get_object_or_404(model_cls, pk=item_id)
    try:
        item = update_lookup_item(lookup_key, item_id, request.POST.get("name_ar", ""))
    except ValidationError as exc:
        return JsonResponse({"ok": False, "errors": [exc.message]}, status=400)
    return JsonResponse(
        {
            "ok": True,
            "item": _serialize_lookup_item(lookup_key, item),
            "message": "تم تحديث الاسم بنجاح.",
        }
    )


@staff_required
@require_POST
def dashboard_lookup_delete_view(request, lookup_key, item_id):
    """Delete an unused lookup item; block deletion when referenced."""
    try:
        model_cls, _ = get_editable_lookup_spec(lookup_key)
    except ValidationError as exc:
        return JsonResponse({"ok": False, "errors": [exc.message]}, status=400)

    get_object_or_404(model_cls, pk=item_id)
    try:
        delete_lookup_item(lookup_key, item_id)
    except ValidationError as exc:
        return JsonResponse({"ok": False, "errors": [exc.message]}, status=400)
    return JsonResponse({"ok": True, "message": "تم حذف القيمة بنجاح."})


@staff_required
@require_POST
def dashboard_lookup_toggle_view(request, lookup_key, item_id):
    """Toggle is_active status on an editable lookup item."""
    try:
        model_cls, _ = get_editable_lookup_spec(lookup_key)
    except ValidationError as exc:
        return JsonResponse({"ok": False, "errors": [exc.message]}, status=400)

    get_object_or_404(model_cls, pk=item_id)
    item = toggle_lookup_item_active(lookup_key, item_id)
    message = "تم تفعيل القيمة بنجاح." if item.is_active else "تم تعطيل القيمة بنجاح."
    return JsonResponse(
        {
            "ok": True,
            "item": _serialize_lookup_item(lookup_key, item),
            "message": message,
        }
    )


@staff_required
@require_POST
def dashboard_password_change_view(request):
    """Change the currently logged-in staff user's password and keep the session active."""
    current_password = request.POST.get("current_password", "")
    new_password = request.POST.get("new_password", "")
    confirm_password = request.POST.get("confirm_password", "")
    try:
        change_staff_password(
            request.user, current_password, new_password, confirm_password
        )
    except ValidationError as exc:
        return JsonResponse({"ok": False, "errors": [exc.message]}, status=400)
    update_session_auth_hash(request, request.user)
    return JsonResponse({"ok": True, "message": "تم تغيير كلمة المرور بنجاح."})


@primary_admin_required
@require_POST
def dashboard_account_create_view(request):
    """Create a new staff reviewer account (primary admin only)."""
    username = request.POST.get("username", "")
    password = request.POST.get("password", "")
    try:
        user = create_reviewer_account(username, password)
    except ValidationError as exc:
        return JsonResponse({"ok": False, "errors": [exc.message]}, status=400)
    return JsonResponse(
        {
            "ok": True,
            "account": {
                "id": user.id,
                "username": user.username,
                "date_joined": user.date_joined.strftime("%Y-%m-%d %H:%M"),
            },
            "message": "تم إضافة حساب المراجع بنجاح.",
        },
        status=201,
    )


@primary_admin_required
@require_POST
def dashboard_account_delete_view(request, user_id):
    """Delete a staff reviewer account while protecting the primary admin account."""
    get_object_or_404(get_user_model(), pk=user_id, is_staff=True)
    primary_username = os.environ.get("ADMIN_USERNAME", "").strip()
    try:
        delete_reviewer_account(user_id, primary_username)
    except ValidationError as exc:
        return JsonResponse({"ok": False, "errors": [exc.message]}, status=400)
    return JsonResponse({"ok": True, "message": "تم حذف حساب المراجع بنجاح."})
