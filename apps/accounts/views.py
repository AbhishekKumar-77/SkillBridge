"""Thin views for role-aware authentication and profile management."""
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import reverse_lazy
from django.views.generic import CreateView, UpdateView

from .forms import UserLoginForm, UserProfileForm, UserRegisterForm
from .models import User


def get_role_redirect_url(user: User) -> str:
    """Route Managers/Recruiters to the Recruiter/Manager Hub and Job Seekers to Learner Hub."""
    if user.is_manager:
        return str(reverse_lazy("dashboard:manager"))
    return str(reverse_lazy("dashboard:learner"))


class RegisterView(CreateView):
    model = User
    form_class = UserRegisterForm
    template_name = "accounts/register.html"

    def get_success_url(self):
        return get_role_redirect_url(self.object)

    def form_valid(self, form):
        response = super().form_valid(form)
        login(self.request, self.object)
        if self.object.is_manager:
            messages.success(
                self.request,
                f"Welcome, {self.object.first_name or self.object.username}! Your Manager / Recruiter workspace is ready.",
            )
        else:
            messages.success(
                self.request,
                f"Welcome, {self.object.first_name or self.object.username}! Add your skills and match with open jobs.",
            )
        return response


class CustomLoginView(LoginView):
    form_class = UserLoginForm
    template_name = "accounts/login.html"
    redirect_authenticated_user = True

    def get_success_url(self):
        redirect_to = self.get_redirect_url()
        if redirect_to:
            return redirect_to
        return get_role_redirect_url(self.request.user)

    def form_valid(self, form):
        response = super().form_valid(form)
        role_label = self.request.user.get_role_type_display()
        messages.success(self.request, f"Signed in as {role_label}.")
        return response


class CustomLogoutView(LogoutView):
    next_page = reverse_lazy("home")


class ProfileView(LoginRequiredMixin, UpdateView):
    model = User
    form_class = UserProfileForm
    template_name = "accounts/profile.html"
    success_url = reverse_lazy("accounts:profile")

    def get_object(self, queryset=None):
        return self.request.user

    def form_valid(self, form):
        messages.success(self.request, "Your profile has been updated.")
        return super().form_valid(form)
