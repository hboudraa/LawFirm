from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Role, RolePermission, User, UserPermissionOverride

admin.site.site_header = "إدارة النظام"
admin.site.site_title = "إدارة النظام"
admin.site.index_title = "لوحة الإدارة"


@admin.register(User)
class AppUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ("الدور والاتصال", {"fields": ("role", "phone", "must_change_password")}),
    )
    list_display = (
        "username", "get_full_name", "role", "phone",
        "is_active", "is_superuser", "must_change_password", "totp_enabled", "last_login",
    )
    list_filter = ("role", "is_active", "is_superuser", "must_change_password", "totp_enabled")
    search_fields = ("username", "first_name", "last_name", "email", "phone")
    ordering = ("username",)


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "is_system", "is_full_access", "scope_assigned_only", "require_2fa")
    list_filter = ("is_system", "is_full_access", "scope_assigned_only", "require_2fa")
    search_fields = ("name", "code", "description")


@admin.register(RolePermission)
class RolePermissionAdmin(admin.ModelAdmin):
    list_display = ("role", "codename")
    list_filter = ("role",)
    search_fields = ("codename",)
    ordering = ("role__name", "codename")


@admin.register(UserPermissionOverride)
class UserPermissionOverrideAdmin(admin.ModelAdmin):
    list_display = ("user", "codename", "granted")
    list_filter = ("granted", "user")
    search_fields = ("codename", "user__username")
    ordering = ("user__username", "codename")
