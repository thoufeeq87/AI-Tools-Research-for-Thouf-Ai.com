from django.urls import path

from . import views

urlpatterns = [
    path("", views.compress_home, name="compress_home"),
    path("<uuid:pk>/", views.compress_detail, name="compress_detail"),
    path("<uuid:pk>/status/", views.compress_status, name="compress_status"),
    path("<uuid:pk>/download/", views.compress_download, name="compress_download"),
]
