from django.http import HttpResponse


class HealthCheckMiddleware:
    """Answer /healthz before host validation, so container health checks
    (which use Host: 127.0.0.1) pass even when ALLOWED_HOSTS lists only the domain."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path_info == "/healthz":
            return HttpResponse("ok")
        return self.get_response(request)
