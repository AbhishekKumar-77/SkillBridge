"""Forms for registration, login, and profile updates."""
from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from .models import User


PUBLIC_ROLE_CHOICES = [
    (User.RoleType.LEARNER, "Employee / Job Seeker — Find jobs, analyze skill gaps & study"),
    (User.RoleType.MANAGER, "Manager / Recruiter — Post Tech/Non-Tech jobs & review teams"),
]


class UserRegisterForm(UserCreationForm):
    role_type = forms.ChoiceField(
        choices=PUBLIC_ROLE_CHOICES,
        initial=User.RoleType.LEARNER,
        required=False,
        label="I am registering as",
        widget=forms.RadioSelect(attrs={"class": "form-check-input"}),
    )
    email = forms.EmailField(required=True)
    first_name = forms.CharField(max_length=150, required=True)
    last_name = forms.CharField(max_length=150, required=True)

    class Meta:
        model = User
        fields = [
            "role_type",
            "username",
            "first_name",
            "last_name",
            "email",
            "job_role",
            "department",
            "designation",
            "password1",
            "password2",
        ]
        labels = {
            "job_role": "Target / Current Govt Role (Optional)",
            "department": "Department / Organization",
            "designation": "Current Designation / Title",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if name != "role_type":
                field.widget.attrs.setdefault("class", "form-control glass-input")

    def clean_role_type(self):
        val = self.cleaned_data.get("role_type")
        if val in (User.RoleType.LEARNER, User.RoleType.MANAGER):
            return val
        return User.RoleType.LEARNER


class UserLoginForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-control glass-input")


class UserProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = [
            "first_name",
            "last_name",
            "email",
            "job_role",
            "department",
            "designation",
            "avatar",
        ]
        labels = {
            "job_role": "Target / Current Govt Role",
            "department": "Department / Organization",
            "designation": "Current Designation / Title",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-control glass-input")
