from django.urls import path

from . import dashboard_views, views

urlpatterns = [
    path("", views.login_view, name="login"),
    path("login/", views.login_view, name="login_alt"),
    path("logout/", views.logout_view, name="logout"),
    path("review/", views.review_view, name="review"),
    path("dashboard/", dashboard_views.dashboard_home_view, name="dashboard_home"),
    path("dashboard/login/", dashboard_views.dashboard_login_view, name="dashboard_login"),
    path("dashboard/logout/", dashboard_views.dashboard_logout_view, name="dashboard_logout"),
]
