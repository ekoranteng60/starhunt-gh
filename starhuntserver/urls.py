from django.contrib import admin
from django.urls import include, path

from players.views import LockoutLoginView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/login/", LockoutLoginView.as_view(), name="login"),
    path("accounts/", include("django.contrib.auth.urls")),
    path("", include("players.urls")),
]
