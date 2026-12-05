from django.urls import path

from . import views

urlpatterns = [
    path("", views.tool_create, name="tool_create"),
    path("tools/", views.tool_list, name="tool_list"),
    path("tools/<int:pk>/edit/", views.tool_edit, name="tool_edit"),
    path("draft/save/", views.draft_save, name="draft_save"),
    path("draft/clear/", views.draft_clear, name="draft_clear"),
]
