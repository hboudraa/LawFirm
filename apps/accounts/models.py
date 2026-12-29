import uuid

from django.contrib.auth.models import AbstractUser
from django.db import models

from apps.core.rbac import all_codenames


class Role(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.SlugField("الرمز", max_length=50, unique=True)
    name = models.CharField("اسم الدور", max_length=100, unique=True)
    description = models.CharField("الوصف", max_length=255, blank=True)
    is_system = models.BooleanField("دور أساسي", default=False)
    is_full_access = models.BooleanField("كل الصلاحيات", default=False)
    scope_assigned_only = models.BooleanField(
        "يرى الملفات المسندة إليه فقط", default=False
    )
    require_2fa = models.BooleanField("يلزم التحقق بخطوتين", default=False)

    class Meta:
        verbose_name = "دور"
        verbose_name_plural = "الأدوار"
        ordering = ["name"]

    def __str__(self):
        return self.name

    def codenames(self):
        if self.is_full_access:
            return set(all_codenames())
        return set(self.permissions.values_list("codename", flat=True))


class RolePermission(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name="permissions")
    codename = models.CharField(max_length=60)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["role", "codename"], name="uniq_role_codename")]


class User(AbstractUser):
    """المستخدم المخصص بمفتاح UUID ودور وظيفي. الصلاحيات الفعلية = صلاحيات الدور + استثناءات المستخدم."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    role = models.ForeignKey(
        Role, verbose_name="الدور", null=True, blank=True, on_delete=models.PROTECT, related_name="users"
    )
    phone = models.CharField("الهاتف", max_length=30, blank=True)
    must_change_password = models.BooleanField("يلزم تغيير كلمة المرور عند الدخول", default=False)
    totp_secret = models.CharField(max_length=64, blank=True, editable=False)
    totp_enabled = models.BooleanField("التحقق بخطوتين مفعّل", default=False, editable=False)
    totp_last_step = models.BigIntegerField(default=0, editable=False)
    recovery_codes = models.JSONField(default=list, blank=True, editable=False)

    class Meta:
        verbose_name = "مستخدم"
        verbose_name_plural = "المستخدمون"
        ordering = ["username"]

    def __str__(self):
        return self.get_full_name() or self.username

    # ---- الصلاحيات ----
    @property
    def needs_2fa_setup(self):
        return bool(self.role and self.role.require_2fa and not self.totp_enabled)

    @property
    def is_full_access(self):
        return self.is_active and (self.is_superuser or bool(self.role and self.role.is_full_access))

    @property
    def scope_assigned_only(self):
        return bool(self.role and self.role.scope_assigned_only) and not self.is_full_access

    def role_codenames(self):
        return self.role.codenames() if self.role else set()

    def get_app_perms(self):
        cached = getattr(self, "_app_perms", None)
        if cached is not None:
            return cached
        if not self.is_active:
            perms = set()
        elif self.is_full_access:
            perms = set(all_codenames())
        else:
            perms = self.role_codenames()
            for ov in self.permission_overrides.all():
                if ov.granted:
                    perms.add(ov.codename)
                else:
                    perms.discard(ov.codename)
        self._app_perms = perms
        return perms

    def has_app_perm(self, codename):
        return codename in self.get_app_perms()


class UserPermissionOverride(models.Model):
    """استثناء فردي: منح أو منع صلاحية بغض النظر عن الدور."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="permission_overrides")
    codename = models.CharField(max_length=60)
    granted = models.BooleanField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "codename"], name="uniq_user_codename")]
