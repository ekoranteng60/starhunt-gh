from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import Account


class SignUpForm(UserCreationForm):
    """Sign-up form where new users also choose their role."""

    email = forms.EmailField(required=True)
    role = forms.ChoiceField(choices=Account.ROLE_CHOICES)

    class Meta:
        model = User
        fields = ("username", "email", "role", "password1", "password2")

    def clean_email(self):
        # Don't allow two accounts with the same email
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email