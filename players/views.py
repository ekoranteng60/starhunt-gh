from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from django.contrib.auth.views import LoginView
from django.core.cache import cache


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
    old_guardian = profile.guardian_email if profile else None

    if request.method == "POST":
        form = PlayerProfileForm(request.POST, instance=profile, user=request.user)
        if form.is_valid():
            profile = form.save(commit=False)
            profile.user = request.user  # always the logged-in user
            if not profile.is_minor:
                profile.guardian_approved = True  # adults don't need approval
            elif profile.guardian_email != old_guardian:
                profile.guardian_approved = False  # a new guardian must approve
            profile.save()
            return redirect("my_profile")
    else:
        form = PlayerProfileForm(instance=profile, user=request.user)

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

@login_required
def guardian_dashboard(request):
    """Guardians see the profiles that named them."""
    account = Account.objects.filter(user=request.user).first()
    if not account or account.role != "guardian" or not request.user.email:
        return HttpResponseForbidden("Only guardians can view this page.")

    children = PlayerProfile.objects.filter(guardian_email__iexact=request.user.email)
    return render(request, "players/guardian.html", {"children": children})


@login_required
@require_POST
def guardian_decide(request, profile_id):
    """Approve or decline a child's profile."""
    account = Account.objects.filter(user=request.user).first()
    if not account or account.role != "guardian" or not request.user.email:
        return HttpResponseForbidden("Only guardians can approve profiles.")

    # Only the guardian named on THIS profile can change it
    profile = get_object_or_404(
        PlayerProfile, id=profile_id, guardian_email__iexact=request.user.email
    )
    profile.guardian_approved = request.POST.get("decision") == "approve"
    profile.save()
    return redirect("guardian_dashboard")

MAX_FAILED_LOGINS = 5
LOCKOUT_SECONDS = 15 * 60  # 15 minutes


def lockout_key(username):
    # One counter per username (not case-sensitive)
    return f"login-fails:{(username or '').lower()}"


class LockoutLoginView(LoginView):
    """Login page that locks a username after 5 failed attempts (Mis-user Scenario 2)."""

    def post(self, request, *args, **kwargs):
        key = lockout_key(request.POST.get("username"))
        if cache.get(key, 0) >= MAX_FAILED_LOGINS:
            # Locked: refuse even the correct password
            return render(request, "registration/login.html", {
                "form": self.get_form_class()(request),
                "locked": True,
            }, status=429)
        return super().post(request, *args, **kwargs)

    def form_invalid(self, form):
        # Wrong password: add one to the counter
        key = lockout_key(form.data.get("username"))
        cache.set(key, cache.get(key, 0) + 1, LOCKOUT_SECONDS)
        return super().form_invalid(form)

    def form_valid(self, form):
        # Correct password: reset the counter
        cache.delete(lockout_key(form.get_user().username))
        return super().form_valid(form)


