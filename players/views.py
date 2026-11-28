from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.shortcuts import redirect, render

from .forms import PlayerProfileForm, SignUpForm
from .models import Account, PlayerProfile


def signup(request):
    """Create a new user and their Account with the chosen role."""
    if request.method == "POST":
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = form.save()
            Account.objects.create(user=user, role=form.cleaned_data["role"])
            login(request, user)
            return redirect("home")
    else:
        form = SignUpForm()
    return render(request, "registration/signup.html", {"form": form})


@login_required
def home(request):
    """Home page, only for logged-in users."""
    account = Account.objects.filter(user=request.user).first()
    return render(request, "home.html", {"account": account})


@login_required
def my_profile(request):
    """Players create or edit ONLY their own profile."""
    account = Account.objects.filter(user=request.user).first()
    if not account or account.role != "player":
        return HttpResponseForbidden("Only players can have a player profile.")

    profile = PlayerProfile.objects.filter(user=request.user).first()

    if request.method == "POST":
        form = PlayerProfileForm(request.POST, instance=profile)
        if form.is_valid():
            profile = form.save(commit=False)
            profile.user = request.user  # always the logged-in user
            profile.save()
            return redirect("my_profile")
    else:
        form = PlayerProfileForm(instance=profile)

    return render(request, "players/my_profile.html", {"form": form, "profile": profile})
