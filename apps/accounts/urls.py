from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("accounts/login/", views.SignInView.as_view(), name="login"),
    path("accounts/logout/", views.SignOutView.as_view(), name="logout"),
    path("accounts/me/", views.AccountView.as_view(), name="account"),
    path("accounts/password/", views.PasswordChange.as_view(), name="password_change"),
    path("accounts/2fa/", views.TwoFactorVerifyView.as_view(), name="two_factor"),
    path("accounts/2fa/setup/", views.TwoFactorSetupView.as_view(), name="two_factor_setup"),
    path("accounts/2fa/disable/", views.TwoFactorDisableView.as_view(), name="two_factor_disable"),
    path("accounts/2fa/recovery/", views.TwoFactorRegenerateView.as_view(), name="two_factor_recovery"),
    path("settings/users/<uuid:pk>/reset-2fa/", views.UserResetTwoFactorView.as_view(), name="user_reset_2fa"),
    path("settings/users/", views.UserListView.as_view(), name="user_list"),
    path("settings/users/new/", views.UserCreateView.as_view(), name="user_create"),
    path("settings/users/<uuid:pk>/edit/", views.UserUpdateView.as_view(), name="user_edit"),
    path("settings/users/<uuid:pk>/toggle/", views.UserToggleActiveView.as_view(), name="user_toggle"),
    path("settings/users/<uuid:pk>/password/", views.UserPasswordView.as_view(), name="user_password"),
    path("settings/users/<uuid:pk>/permissions/", views.UserPermissionsView.as_view(), name="user_permissions"),
    path("settings/roles/", views.RoleListView.as_view(), name="role_list"),
    path("settings/roles/new/", views.RoleCreateView.as_view(), name="role_create"),
    path("settings/roles/<uuid:pk>/edit/", views.RoleUpdateView.as_view(), name="role_edit"),
    path("settings/roles/<uuid:pk>/permissions/", views.RolePermissionsView.as_view(), name="role_permissions"),
]
