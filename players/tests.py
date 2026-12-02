from datetime import date

from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.urls import reverse
from django.core.cache import cache


from .models import Account, PlayerProfile

PASSWORD = "StrongPass!2026"


def make_user(username, role, verified=False):
    """Create a user plus their Account with a role."""
    user = User.objects.create_user(
        username=username, email=f"{username}@test.com", password=PASSWORD
    )
    Account.objects.create(user=user, role=role, is_verified=verified)
    return user


def born(years_old):
    """A date of birth for someone this many years old."""
    return date(date.today().year - years_old, 1, 1)


def profile_data(**changes):
    """Valid profile form data, with optional changes."""
    data = {
        "full_name": "Test Player",
        "date_of_birth": born(20).isoformat(),
        "position": "ST",
        "region": "AS",
        "town": "Kumasi",
        "current_team": "Test FC",
        "preferred_foot": "R",
        "height_cm": 175,
        "weight_kg": 70,
        "goals": 5,
        "assists": 3,
        "matches_played": 10,
        "highlight_link": "https://youtu.be/abc123",
        "guardian_email": "",
    }
    data.update(changes)
    return data


def make_profile(user, approved=True, **changes):
    """Create a player profile directly in the database."""
    fields = {
        "full_name": "Test Player",
        "date_of_birth": born(20),
        "position": "ST",
        "region": "AS",
        "preferred_foot": "R",
        "guardian_approved": approved,
    }
    fields.update(changes)
    return PlayerProfile.objects.create(user=user, **fields)


class SignUpAndLoginTests(TestCase):
    def test_signup_creates_account_with_role(self):
        """Expected: a new user can sign up as a scout and gets the scout role."""
        response = self.client.post(reverse("signup"), {
            "username": "newscout", "email": "newscout@test.com", "role": "scout",
            "password1": PASSWORD, "password2": PASSWORD,
        })
        self.assertRedirects(response, reverse("home"))
        self.assertEqual(Account.objects.get(user__username="newscout").role, "scout")

    def test_signup_rejects_weak_password(self):
        """Expected: an all-number password is rejected and no user is created."""
        self.client.post(reverse("signup"), {
            "username": "weak", "email": "weak@test.com", "role": "player",
            "password1": "12345678", "password2": "12345678",
        })
        self.assertFalse(User.objects.filter(username="weak").exists())

    def test_signup_rejects_duplicate_email(self):
        """Expected: an email that is already used (any capitals) is rejected."""
        make_user("first", "player")
        response = self.client.post(reverse("signup"), {
            "username": "second", "email": "FIRST@test.com", "role": "player",
            "password1": PASSWORD, "password2": PASSWORD,
        })
        self.assertContains(response, "An account with this email already exists.")

    def test_wrong_password_gives_generic_error(self):
        """Expected: a wrong password and an unknown user get the same message."""
        make_user("realuser", "player")
        for username in ("realuser", "nobody"):
            response = self.client.post(reverse("login"), {"username": username, "password": "wrong"})
            self.assertContains(response, "Please enter a correct username and password")

    def test_home_requires_login(self):
        """Expected: a logged-out visitor is sent to the login page."""
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response.url)

    def test_forms_need_csrf_token(self):
        """Expected: a form submitted without a CSRF token is blocked (403)."""
        csrf_client = Client(enforce_csrf_checks=True)
        response = csrf_client.post(reverse("signup"), {"username": "x"})
        self.assertEqual(response.status_code, 403)


class PlayerProfileTests(TestCase):
    def setUp(self):
        self.player = make_user("player1", "player")
        self.client.login(username="player1", password=PASSWORD)

    def test_player_can_create_profile_and_adult_is_auto_approved(self):
        """Expected: an adult player's profile saves and is approved automatically."""
        response = self.client.post(reverse("my_profile"), profile_data())
        self.assertRedirects(response, reverse("my_profile"))
        self.assertTrue(PlayerProfile.objects.get(user=self.player).guardian_approved)

    def test_profile_always_belongs_to_logged_in_user(self):
        """Expected: a player can't attach a profile to someone else's account."""
        other = make_user("other", "player")
        self.client.post(reverse("my_profile"), profile_data(user=other.id))
        self.assertTrue(PlayerProfile.objects.filter(user=self.player).exists())
        self.assertFalse(PlayerProfile.objects.filter(user=other).exists())

    def test_non_youtube_link_rejected(self):
        """Expected: a highlight link that isn't YouTube is rejected."""
        response = self.client.post(reverse("my_profile"), profile_data(highlight_link="https://google.com"))
        self.assertIn("highlight_link", response.context["form"].errors)

    def test_height_out_of_range_rejected(self):
        """Expected: a height of 500 cm is rejected."""
        response = self.client.post(reverse("my_profile"), profile_data(height_cm=500))
        self.assertIn("height_cm", response.context["form"].errors)

    def test_future_birthdate_rejected(self):
        """Expected: a date of birth in the future is rejected."""
        future = date(date.today().year + 1, 1, 1).isoformat()
        response = self.client.post(reverse("my_profile"), profile_data(date_of_birth=future))
        self.assertIn("date_of_birth", response.context["form"].errors)

    def test_minor_must_give_guardian_email(self):
        """Expected: a player under 18 can't save without a guardian email."""
        response = self.client.post(reverse("my_profile"), profile_data(date_of_birth=born(15).isoformat()))
        self.assertIn("guardian_email", response.context["form"].errors)
        self.assertFalse(PlayerProfile.objects.filter(user=self.player).exists())

    def test_minor_cannot_use_own_email_as_guardian(self):
        """Expected: a player can't list their own email as their guardian."""
        response = self.client.post(reverse("my_profile"), profile_data(
            date_of_birth=born(15).isoformat(), guardian_email="player1@test.com"))
        self.assertIn("guardian_email", response.context["form"].errors)

    def test_minor_cannot_approve_themselves(self):
        """Expected: a minor's profile stays unapproved even if they send guardian_approved."""
        self.client.post(reverse("my_profile"), profile_data(
            date_of_birth=born(15).isoformat(), guardian_email="mum@test.com", guardian_approved="on"))
        self.assertFalse(PlayerProfile.objects.get(user=self.player).guardian_approved)

    def test_scout_cannot_open_profile_page(self):
        """Expected: a scout is blocked from the player profile page (403)."""
        make_user("scout1", "scout", verified=True)
        self.client.login(username="scout1", password=PASSWORD)
        self.assertEqual(self.client.get(reverse("my_profile")).status_code, 403)


class ScoutSearchTests(TestCase):
    def setUp(self):
        self.approved = make_profile(make_user("approvedplayer", "player"), full_name="Approved Striker")
        self.hidden = make_profile(make_user("hiddenplayer", "player"), approved=False, full_name="Hidden Minor")

    def test_unverified_scout_blocked(self):
        """Expected: an unverified scout can't search players (403)."""
        make_user("fakescout", "scout", verified=False)
        self.client.login(username="fakescout", password=PASSWORD)
        self.assertEqual(self.client.get(reverse("scout_search")).status_code, 403)

    def test_player_blocked_from_search(self):
        """Expected: a player can't search other players (403)."""
        self.client.login(username="approvedplayer", password=PASSWORD)
        self.assertEqual(self.client.get(reverse("scout_search")).status_code, 403)

    def test_verified_scout_sees_only_approved_players(self):
        """Expected: a verified scout sees approved profiles but not unapproved ones."""
        make_user("realscout", "scout", verified=True)
        self.client.login(username="realscout", password=PASSWORD)
        response = self.client.get(reverse("scout_search"))
        self.assertContains(response, "Approved Striker")
        self.assertNotContains(response, "Hidden Minor")

    def test_filter_by_position(self):
        """Expected: filtering by goalkeeper hides the striker."""
        make_user("realscout", "scout", verified=True)
        self.client.login(username="realscout", password=PASSWORD)
        response = self.client.get(reverse("scout_search"), {"position": "GK"})
        self.assertNotContains(response, "Approved Striker")

    def test_malicious_filter_value_ignored(self):
        """Expected: a SQL-injection style filter value is ignored, not run."""
        make_user("realscout", "scout", verified=True)
        self.client.login(username="realscout", password=PASSWORD)
        response = self.client.get(reverse("scout_search"), {"position": "ST' OR '1'='1"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Approved Striker")

    def test_script_in_name_is_escaped(self):
        """Expected: a <script> in a player's name is shown as text, not run."""
        make_profile(make_user("attacker", "player"), full_name="<script>alert(1)</script>")
        make_user("realscout", "scout", verified=True)
        self.client.login(username="realscout", password=PASSWORD)
        response = self.client.get(reverse("scout_search"))
        self.assertNotContains(response, "<script>alert(1)</script>")
        self.assertContains(response, "&lt;script&gt;")


class GuardianApprovalTests(TestCase):
    def setUp(self):
        self.guardian = make_user("mum", "guardian")
        self.child = make_profile(
            make_user("kid", "player"), approved=False,
            date_of_birth=born(15), guardian_email="mum@test.com", full_name="Young Player",
        )

    def test_guardian_sees_own_child(self):
        """Expected: a guardian sees the profile that lists their email."""
        self.client.login(username="mum", password=PASSWORD)
        self.assertContains(self.client.get(reverse("guardian_dashboard")), "Young Player")

    def test_guardian_can_approve_child(self):
        """Expected: the named guardian can approve their child's profile."""
        self.client.login(username="mum", password=PASSWORD)
        self.client.post(reverse("guardian_decide", args=[self.child.id]), {"decision": "approve"})
        self.child.refresh_from_db()
        self.assertTrue(self.child.guardian_approved)

    def test_other_guardian_cannot_approve(self):
        """Expected: a different guardian can't approve someone else's child (404)."""
        make_user("stranger", "guardian")
        self.client.login(username="stranger", password=PASSWORD)
        response = self.client.post(reverse("guardian_decide", args=[self.child.id]), {"decision": "approve"})
        self.assertEqual(response.status_code, 404)
        self.child.refresh_from_db()
        self.assertFalse(self.child.guardian_approved)

    def test_approval_requires_post(self):
        """Expected: approving through a simple link (GET) is refused (405)."""
        self.client.login(username="mum", password=PASSWORD)
        response = self.client.get(reverse("guardian_decide", args=[self.child.id]))
        self.assertEqual(response.status_code, 405)

    def test_player_blocked_from_guardian_page(self):
        """Expected: a player can't open the guardian page (403)."""
        self.client.login(username="kid", password=PASSWORD)
        self.assertEqual(self.client.get(reverse("guardian_dashboard")).status_code, 403)


class LoginLockoutTests(TestCase):
    def setUp(self):
        cache.clear()
        make_user("locked", "player")

    def test_account_locks_after_five_failed_logins(self):
        """Expected: after 5 wrong passwords, even the right password is refused (429)."""
        for _ in range(5):
            self.client.post(reverse("login"), {"username": "locked", "password": "wrong"})
        response = self.client.post(reverse("login"), {"username": "locked", "password": PASSWORD})
        self.assertEqual(response.status_code, 429)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_successful_login_resets_counter(self):
        """Expected: a correct login before the limit clears the failed attempts."""
        for _ in range(4):
            self.client.post(reverse("login"), {"username": "locked", "password": "wrong"})
        response = self.client.post(reverse("login"), {"username": "locked", "password": PASSWORD})
        self.assertRedirects(response, reverse("home"))
