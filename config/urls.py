from django.conf import settings
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_not_required
from django.contrib.staticfiles.views import serve as serve_static
from django.urls import include, path, re_path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("login/", auth_views.LoginView.as_view(), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("compress/", include("compressor.urls")),
    path("", include("tools.urls")),
]

if settings.DEBUG:
    # Serves static files even when STATIC_URL carries a proxy prefix.
    urlpatterns += [re_path(r"^static/(?P<path>.*)$", login_not_required(serve_static))]
