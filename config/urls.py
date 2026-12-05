from django.conf import settings
from django.contrib import admin
from django.contrib.staticfiles.views import serve as serve_static
from django.urls import include, path, re_path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("tools.urls")),
]

if settings.DEBUG:
    # Serves static files even when STATIC_URL carries a proxy prefix.
    urlpatterns += [re_path(r"^static/(?P<path>.*)$", serve_static)]
