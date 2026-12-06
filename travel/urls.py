from django.contrib.auth import views as auth
from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("explore/", views.explore, name="explore"),
    path("plan/", views.plan, name="plan"),
    path("packages/edit/", views.package_edit, name="package_edit"),
    path("packages/recalculate/", views.recalculate, name="recalculate"),
    path("quotes/", views.quote_list, name="quote_list"),
    path("quotes/<int:pk>/", views.quote_detail, name="quote_detail"),
    path("operator/login/", auth.LoginView.as_view(), name="login"),
    path("operator/logout/", auth.LogoutView.as_view(), name="logout"),
    path("operator/password/", auth.PasswordChangeView.as_view(
        template_name="registration/operator_password_change.html",
    ), name="password_change"),
    path("operator/password/done/", auth.PasswordChangeDoneView.as_view(
        template_name="registration/operator_password_changed.html",
    ), name="password_change_done"),
]
