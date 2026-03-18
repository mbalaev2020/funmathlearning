from django.utils.cache import patch_vary_headers
from django.conf import settings
from django.http import HttpResponsePermanentRedirect
from urllib.parse import urlsplit


LOCAL_HOSTS = {"127.0.0.1", "localhost", "testserver"}


def _current_host(request):
    return request.get_host().split(":", 1)[0].lower().strip()


def _has_auth_cookies(request):
    session_cookie_name = getattr(settings, "SESSION_COOKIE_NAME", "sessionid")
    csrf_cookie_name = getattr(settings, "CSRF_COOKIE_NAME", "csrftoken")
    return (
        session_cookie_name in request.COOKIES
        or csrf_cookie_name in request.COOKIES
    )


class NoStoreHTMLMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        content_type = response.get("Content-Type", "")
        if "text/html" not in content_type.lower():
            return response

        # Prevent shared caches from serving anonymous HTML to logged-in users.
        patch_vary_headers(response, ("Cookie",))
        response["Cache-Control"] = "private, no-store, no-cache, must-revalidate, max-age=0"
        response["Pragma"] = "no-cache"
        response["Expires"] = "0"
        return response


class CanonicalHostMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
        parsed = urlsplit(getattr(settings, "SITE_BASE_URL", ""))
        self.canonical_host = (parsed.hostname or "").lower().strip()

    def __call__(self, request):
        if self.canonical_host:
            current_host = _current_host(request)
            if current_host in LOCAL_HOSTS:
                return self.get_response(request)
            if _has_auth_cookies(request):
                return self.get_response(request)
            if current_host and current_host != self.canonical_host and request.method in {"GET", "HEAD"}:
                target = "{}://{}{}".format(
                    request.scheme,
                    self.canonical_host,
                    request.get_full_path(),
                )
                return HttpResponsePermanentRedirect(target)
        return self.get_response(request)


class LocalhostCookieMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        current_host = _current_host(request)
        if current_host not in LOCAL_HOSTS and request.is_secure():
            return response

        for morsel in response.cookies.values():
            morsel["domain"] = ""
            morsel["secure"] = ""

        return response
