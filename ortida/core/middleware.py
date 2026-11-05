from base64 import b64encode
from secrets import compare_digest

from django.conf import settings
from django.http import HttpResponse
from django.utils.cache import patch_vary_headers


class HostedPreviewMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not settings.HOSTED_CREATOR_PREVIEW or request.path_info == "/healthz":
            return self.get_response(request)

        scheme, _, credentials = request.headers.get("Authorization", "").partition(" ")
        expected = b64encode(f"preview:{settings.CREATOR_PREVIEW_PASSWORD}".encode())
        if scheme.lower() == "basic" and compare_digest(credentials.encode(), expected):
            request.hosted_creator_preview = True
            response = self.get_response(request)
        else:
            response = HttpResponse("Sign in to the private Ortida preview.", status=401, content_type="text/plain")
            response["WWW-Authenticate"] = 'Basic realm="Ortida preview"'
        response["Cache-Control"] = "private, no-store"
        response["X-Robots-Tag"] = "noindex, nofollow"
        patch_vary_headers(response, ("Authorization",))
        return response


class SecurityHeadersMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'"
        response["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response["X-Robots-Tag"] = "noindex, nofollow"
        response["Cache-Control"] = "no-store"
        return response
