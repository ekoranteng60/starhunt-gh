from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from .forms import SignUpForm
from .models import Account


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