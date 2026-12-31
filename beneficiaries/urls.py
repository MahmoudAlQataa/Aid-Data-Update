from django.urls import path

from . import dashboard_views, views

urlpatterns = [
    path("", views.login_view, name="login"),
    path("login/", views.login_view, name="login_alt"),
    path("logout/", views.logout_view, name="logout"),
    path("review/", views.review_view, name="review"),
    path("dashboard/", dashboard_views.dashboard_home_view, name="dashboard_home"),
    path(
        "dashboard/requests/",
        dashboard_views.dashboard_requests_view,
        name="dashboard_requests",
    ),
    path(
        "dashboard/requests/<int:request_id>/",
        dashboard_views.dashboard_request_detail_view,
        name="dashboard_request_detail",
    ),
    path(
        "dashboard/requests/<int:request_id>/approve/",
        dashboard_views.dashboard_request_approve_view,
        name="dashboard_request_approve",
    ),
    path(
        "dashboard/requests/<int:request_id>/reject/",
        dashboard_views.dashboard_request_reject_view,
        name="dashboard_request_reject",
    ),
    path(
        "dashboard/requests/<int:request_id>/reopen/",
        dashboard_views.dashboard_request_reopen_view,
        name="dashboard_request_reopen",
    ),
    path("dashboard/login/", dashboard_views.dashboard_login_view, name="dashboard_login"),
    path("dashboard/logout/", dashboard_views.dashboard_logout_view, name="dashboard_logout"),
    path(
        "dashboard/families/create/",
        dashboard_views.dashboard_family_create_view,
        name="dashboard_family_create",
    ),
    path(
        "dashboard/families/<int:family_id>/",
        dashboard_views.dashboard_family_detail_view,
        name="dashboard_family_detail",
    ),
    path(
        "dashboard/families/<int:family_id>/update/",
        dashboard_views.dashboard_family_update_view,
        name="dashboard_family_update",
    ),
    path(
        "dashboard/families/<int:family_id>/delete/",
        dashboard_views.dashboard_family_delete_view,
        name="dashboard_family_delete",
    ),
    path(
        "dashboard/settings/",
        dashboard_views.dashboard_settings_view,
        name="dashboard_settings",
    ),
    path(
        "dashboard/settings/lookups/<str:lookup_key>/create/",
        dashboard_views.dashboard_lookup_create_view,
        name="dashboard_lookup_create",
    ),
    path(
        "dashboard/settings/lookups/<str:lookup_key>/<int:item_id>/update/",
        dashboard_views.dashboard_lookup_update_view,
        name="dashboard_lookup_update",
    ),
    path(
        "dashboard/settings/lookups/<str:lookup_key>/<int:item_id>/delete/",
        dashboard_views.dashboard_lookup_delete_view,
        name="dashboard_lookup_delete",
    ),
    path(
        "dashboard/settings/lookups/<str:lookup_key>/<int:item_id>/toggle/",
        dashboard_views.dashboard_lookup_toggle_view,
        name="dashboard_lookup_toggle",
    ),
    path(
        "dashboard/settings/password/",
        dashboard_views.dashboard_password_change_view,
        name="dashboard_password_change",
    ),
    path(
        "dashboard/settings/accounts/create/",
        dashboard_views.dashboard_account_create_view,
        name="dashboard_account_create",
    ),
    path(
        "dashboard/settings/accounts/<int:user_id>/delete/",
        dashboard_views.dashboard_account_delete_view,
        name="dashboard_account_delete",
    ),
]
