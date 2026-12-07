from django.urls import path

from .views import verify_view, widget_view

app_name = "varzelo"

urlpatterns = [
    path("widget/", widget_view, name="widget"),
    path("verify/", verify_view, name="verify"),
]
