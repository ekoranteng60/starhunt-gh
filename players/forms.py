from datetime import date

from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import Account, PlayerProfile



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

class PlayerProfileForm(forms.ModelForm):
    """Form a player uses to create or edit their own profile."""

    class Meta:
        model = PlayerProfile
        exclude = ("user", "guardian_approved", "created_at")
        widgets = {"date_of_birth": forms.DateInput(attrs={"type": "date"})}

    def clean_date_of_birth(self):
        # Make sure the date of birth is realistic for a young player
        dob = self.cleaned_data["date_of_birth"]
        today = date.today()
        age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
        if dob > today:
            raise forms.ValidationError("Date of birth can't be in the future.")
        if age < 10 or age > 35:
            raise forms.ValidationError("Players must be between 10 and 35 years old.")
        return dob

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user

    def clean(self):
        cleaned = super().clean()
        dob = cleaned.get("date_of_birth")
        guardian_email = (cleaned.get("guardian_email") or "").lower()

        # Players under 18 must name a guardian
        if dob:
            today = date.today()
            age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
            if age < 18 and not guardian_email:
                self.add_error("guardian_email", "Players under 18 must give a parent or guardian's email.")

        # A player can't approve themselves
        if guardian_email and self.user and guardian_email == (self.user.email or "").lower():
            self.add_error("guardian_email", "You can't use your own email as your guardian's email.")

        return cleaned