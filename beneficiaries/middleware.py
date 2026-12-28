import time

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import logout
from django.utils.cache import add_never_cache_headers

from .views import SESSION_FAMILY_KEY

SESSION_LAST_ACTIVITY_KEY = "last_activity"
SESSION_EXPIRED_MESSAGE = "انتهت الجلسة بسبب عدم النشاط، يرجى تسجيل الدخول مرة أخرى"
NO_STORE_PATH_PREFIXES = ("/review/", "/dashboard/")


def _idle_timeout_seconds(request):
    """Return the idle timeout for the signed-in session, or None when nobody is signed in."""
    if request.session.get(SESSION_FAMILY_KEY):
        return settings.BENEFICIARY_SESSION_IDLE_SECONDS
    if request.user.is_authenticated:
        return settings.STAFF_SESSION_IDLE_SECONDS
    return None


class SessionIdleTimeoutMiddleware:
    """End beneficiary/staff sessions after inactivity and stop browsers caching private pages.

    docs/PRD.md amendment 5 (5.1): every request renews the idle timer; an expired session
    is flushed and the user is sent back to the login page by the view's own login check.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        timeout = _idle_timeout_seconds(request)
        if timeout is not None:
            last_activity = request.session.get(SESSION_LAST_ACTIVITY_KEY)
            if last_activity is not None and time.time() - last_activity > timeout:
                logout(request)  # Flushes the whole session (beneficiary and staff keys).
                messages.warning(request, SESSION_EXPIRED_MESSAGE)

        response = self.get_response(request)

        if _idle_timeout_seconds(request) is not None:
            request.session[SESSION_LAST_ACTIVITY_KEY] = int(time.time())

        if request.path_info.startswith(NO_STORE_PATH_PREFIXES):
            add_never_cache_headers(response)
        return response
