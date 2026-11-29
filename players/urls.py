from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("signup/", views.signup, name="signup"),
    path("profile/", views.my_profile, name="my_profile"),
    path("search/", views.scout_search, name="scout_search"),
    path("guardian/", views.guardian_dashboard, name="guardian_dashboard"),
    path("guardian/<int:profile_id>/decide/", views.guardian_decide, name="guardian_decide"),


]
