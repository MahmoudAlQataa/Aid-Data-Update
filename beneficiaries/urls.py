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
]
