from . import analytics

_PRIVATE_PREFIXES = ("/api/v1/admin/", "/healthz")


class SecurityHeadersMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self'; "
            "img-src 'self' data:; font-src 'self'; connect-src 'self'; "
            "object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'"
        )
        response["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"

        path = request.path or "/"
        is_private = (
            "/admin-dashboard" in path
            or any(path.startswith(prefix) for prefix in _PRIVATE_PREFIXES)
            or response.status_code >= 400
        )
        if is_private:
            response["X-Robots-Tag"] = "noindex, nofollow"
            response["Cache-Control"] = "no-store"
        elif path.startswith("/og/"):
            response.setdefault("Cache-Control", "public, max-age=3600")
        else:
            response.setdefault("Cache-Control", "public, max-age=60")
        return response


class AnalyticsMiddleware:
    """Capture privacy-preserving page views and search telemetry on successful public GET requests."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        analytics.record_request_telemetry(request, response)
        return response
