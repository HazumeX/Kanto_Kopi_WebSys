"""
Per-tab multi-account session authentication middleware.

Allows multiple accounts (e.g. Admin in Tab 1, Barista in Tab 2, Customer Menu
in Tab 3) to stay signed in simultaneously inside the same browser without
overwriting each other's sessions or auto-logging the customer view into staff.
"""
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser

TAB_PARAM = '_tab'
TAB_HEADER = 'HTTP_X_KANTO_TAB'
TAB_SESSION_KEY = 'tab_users'


def append_tab_param(url, tab_id):
    """Attach ``_tab=<tab_id>`` to a local URL if not already present."""
    if not url or not tab_id:
        return url
    parts = urlsplit(url)
    if parts.scheme or parts.netloc:
        return url
    query = dict(parse_qsl(parts.query, keep_blank_values=True))
    if TAB_PARAM in query:
        return url
    query[TAB_PARAM] = tab_id
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment))


class TabSessionAuthMiddleware:
    """Resolve ``request.user`` per browser tab for portal routes.

    - Portal logins via ``core.views.login_view`` store ``{tab_id: user_id}`` in
      ``request.session['tab_users']`` instead of overwriting a single global
      ``_auth_user_id``.
    - Each tab carries its own ``_tab`` token via query/form/header so two tabs
      can hold two different accounts at the same time.
    - Public customer pages never inherit a staff/admin tab session.
    - Standard Django auth (``/django-admin/`` and ``Client.force_login()`` in
      tests) continues to work untouched when no tab sessions exist.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        tab_id = (
            request.POST.get(TAB_PARAM)
            or request.GET.get(TAB_PARAM)
            or request.META.get(TAB_HEADER)
            or ''
        ).strip()
        request.tab_id = tab_id

        # Leave Django's built-in /django-admin/ completely untouched
        if not request.path.startswith('/django-admin/'):
            tab_users = request.session.get(TAB_SESSION_KEY)
            if tab_id:
                uid = (tab_users or {}).get(tab_id)
                request.user = self._load_user(uid) if uid else AnonymousUser()
            elif tab_users is not None:
                # Multi-tab session mode is active in this browser, and this tab
                # has no _tab token (e.g. Customer Menu or fresh /login/ tab):
                # keep it anonymous so it never hijacks another tab's account.
                request.user = AnonymousUser()

        response = self.get_response(request)

        # Preserve _tab across internal /portal/... redirects
        active_tab = getattr(request, 'tab_id', '')
        if active_tab and response.status_code in (301, 302, 303, 307, 308):
            location = response.get('Location', '')
            if location.startswith('/portal/'):
                response['Location'] = append_tab_param(location, active_tab)

        return response

    @staticmethod
    def _load_user(user_id):
        User = get_user_model()
        try:
            user = User.objects.select_related('profile').get(pk=user_id, is_active=True)
        except User.DoesNotExist:
            return AnonymousUser()
        return user
