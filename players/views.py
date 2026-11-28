from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.shortcuts import redirect, render

from .forms import PlayerProfileForm, SignUpForm
from .models import POSITION_CHOICES, REGION_CHOICES, Account, PlayerProfile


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

@login_required
def scout_search(request):
    """Verified scouts search approved players by position and region."""
    account = Account.objects.filter(user=request.user).first()
    is_verified_scout = account and account.role == "scout" and account.is_verified
    if not (is_verified_scout or request.user.is_staff):
        return HttpResponseForbidden("Only verified scouts can search players.")

    # Scouts only ever see approved profiles
    players = PlayerProfile.objects.filter(guardian_approved=True)

    # Only accept filter values from the fixed lists
    position = request.GET.get("position", "")
    region = request.GET.get("region", "")
    if position in dict(POSITION_CHOICES):
        players = players.filter(position=position)
    if region in dict(REGION_CHOICES):
        players = players.filter(region=region)

    return render(request, "players/search.html", {
        "players": players.order_by("full_name"),
        "positions": POSITION_CHOICES,
        "regions": REGION_CHOICES,
        "selected_position": position,
        "selected_region": region,
    })
