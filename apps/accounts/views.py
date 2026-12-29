from django.contrib import messages
from django.contrib.auth.views import LoginView, LogoutView
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.views import View
from django.views.generic import CreateView, ListView, TemplateView, UpdateView

from apps.audit.models import Action
from apps.audit.services import form_changes, record
from apps.core.mixins import AppPermissionRequiredMixin
from apps.core.rbac import build_matrix

from . import services
from .forms import LoginForm, RoleForm, SetPasswordAdminForm, UserCreateForm, UserUpdateForm
from .models import Role, User


class SignInView(LoginView):
    template_name = "registration/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def form_valid(self, form):
        user = form.get_user()
        if user.totp_enabled:
            # لا نسجّل الدخول بعد: نحفظ المستخدم مؤقتاً في الجلسة وننتقل إلى خطوة الرمز
            self.request.session[PENDING_KEY] = {"uid": str(user.pk), "backend": user.backend, "ts": time.time(),
                                                 "next": self.get_redirect_url()}
            return redirect("accounts:two_factor")
        return super().form_valid(form)


class SignOutView(LogoutView):
    """الخروج عبر POST فقط."""


# ---------------- المستخدمون ----------------
class UserListView(AppPermissionRequiredMixin, ListView):
    required_perm = "users.view"
    template_name = "accounts/user_list.html"
    paginate_by = 25

    def get_queryset(self):
        qs = User.objects.select_related("role").order_by("username")
        q = self.request.GET.get("q", "").strip()
        if q:
            qs = qs.filter(username__icontains=q) | qs.filter(first_name__icontains=q) | qs.filter(last_name__icontains=q)
        return qs


class UserCreateView(AppPermissionRequiredMixin, CreateView):
    required_perm = "users.add"
    model = User
    form_class = UserCreateForm
    template_name = "crud/form.html"
    success_url = reverse_lazy("accounts:user_list")
    extra_context = {"title": "مستخدم جديد", "cancel_url": reverse_lazy("accounts:user_list")}

    def form_valid(self, form):
        form.instance.must_change_password = True
        response = super().form_valid(form)
        record(self.request, Action.CREATE, self.object, {"role": str(self.object.role or "")})
        messages.success(self.request, "تم إنشاء المستخدم.")
        return response


class UserUpdateView(AppPermissionRequiredMixin, UpdateView):
    required_perm = "users.change"
    model = User
    form_class = UserUpdateForm
    template_name = "crud/form.html"
    success_url = reverse_lazy("accounts:user_list")
    extra_context = {"title": "تعديل مستخدم", "cancel_url": reverse_lazy("accounts:user_list")}

    def form_valid(self, form):
        new_role = form.cleaned_data.get("role")
        original = User.objects.get(pk=self.object.pk)  # النسخة قبل تطبيق النموذج على الكائن
        if "role" in form.changed_data and services.would_remove_last_admin(original, new_role=new_role):
            form.add_error("role", "لا يمكن إزالة صلاحيات آخر مدير فعّال في النظام.")
            return self.form_invalid(form)
        changes = form_changes(form)
        response = super().form_valid(form)
        if changes:
            record(self.request, Action.UPDATE, self.object, changes)
        messages.success(self.request, "تم حفظ التعديلات.")
        return response


class UserToggleActiveView(AppPermissionRequiredMixin, View):
    required_perm = "users.change"

    def post(self, request, pk):
        user = get_object_or_404(User, pk=pk)
        if user.pk == request.user.pk:
            messages.error(request, "لا يمكنك تعطيل حسابك بنفسك.")
        elif user.is_active and services.would_remove_last_admin(user, deactivate=True):
            messages.error(request, "لا يمكن تعطيل آخر مدير فعّال في النظام.")
        else:
            user.is_active = not user.is_active
            user.save(update_fields=["is_active"])
            record(request, Action.UPDATE, user, {"is_active": ["", str(user.is_active)]})
            messages.success(request, "تم تفعيل الحساب." if user.is_active else "تم تعطيل الحساب.")
        return redirect("accounts:user_list")


class UserPasswordView(AppPermissionRequiredMixin, TemplateView):
    required_perm = "users.change"
    template_name = "crud/form.html"

    def dispatch(self, request, *args, **kwargs):
        self.target = get_object_or_404(User, pk=kwargs["pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(
            title=f"إعادة تعيين كلمة مرور: {self.target}",
            form=kwargs.get("form") or SetPasswordAdminForm(self.target),
            cancel_url=reverse("accounts:user_list"),
        )
        return ctx

    def post(self, request, pk):
        form = SetPasswordAdminForm(self.target, request.POST)
        if not form.is_valid():
            return self.render_to_response(self.get_context_data(form=form))
        self.target.set_password(form.cleaned_data["new_password1"])
        self.target.must_change_password = True  # كلمة المرور عرفها المدير: يغيّرها المستخدم عند أول دخول
        self.target.save(update_fields=["password", "must_change_password"])
        record(request, Action.PASSWORD_RESET, self.target)
        messages.success(request, "تمت إعادة تعيين كلمة المرور.")
        return redirect("accounts:user_list")


class UserPermissionsView(AppPermissionRequiredMixin, TemplateView):
    required_perm = "users.change"
    template_name = "accounts/permissions.html"

    def dispatch(self, request, *args, **kwargs):
        self.target = get_object_or_404(User, pk=kwargs["pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        rows, extras = build_matrix(self.target.get_app_perms())
        ctx.update(
            title=f"صلاحيات: {self.target}", rows=rows, extras=extras,
            locked=self.target.is_full_access, cancel_url=reverse("accounts:user_list"),
            note="الصلاحيات الأساسية تأتي من الدور، وما تغيّره هنا يُحفظ كاستثناء لهذا المستخدم فقط.",
        )
        return ctx

    def post(self, request, pk):
        if self.target.is_full_access:
            messages.error(request, "هذا الحساب يملك كل الصلاحيات ولا يُعدَّل منها.")
            return redirect("accounts:user_list")
        before = self.target.get_app_perms()
        after = services.set_user_permissions(self.target, request.POST.getlist("perms"))
        record(request, Action.PERMISSIONS, self.target,
               {"granted": sorted(after - before), "revoked": sorted(before - after)})
        messages.success(request, "تم حفظ الصلاحيات.")
        return redirect("accounts:user_list")


# ---------------- الأدوار ----------------
class RoleListView(AppPermissionRequiredMixin, ListView):
    required_perm = "users.view"
    model = Role
    template_name = "accounts/role_list.html"


class RoleCreateView(AppPermissionRequiredMixin, CreateView):
    required_perm = "users.add"
    model = Role
    form_class = RoleForm
    template_name = "crud/form.html"
    extra_context = {"title": "دور جديد", "cancel_url": reverse_lazy("accounts:role_list")}

    def form_valid(self, form):
        import uuid
        form.instance.code = f"custom-{uuid.uuid4().hex[:8]}"
        response = super().form_valid(form)
        record(self.request, Action.CREATE, self.object)
        return response

    def get_success_url(self):
        return reverse("accounts:role_permissions", args=[self.object.pk])


class RoleUpdateView(AppPermissionRequiredMixin, UpdateView):
    required_perm = "users.change"
    model = Role
    form_class = RoleForm
    template_name = "crud/form.html"
    success_url = reverse_lazy("accounts:role_list")
    extra_context = {"title": "تعديل دور", "cancel_url": reverse_lazy("accounts:role_list")}

    def get_object(self, queryset=None):
        role = super().get_object(queryset)
        if role.is_full_access:
            raise Http404
        return role

    def form_valid(self, form):
        changes = form_changes(form)
        response = super().form_valid(form)
        record(self.request, Action.UPDATE, self.object, changes)
        return response


class RolePermissionsView(AppPermissionRequiredMixin, TemplateView):
    required_perm = "users.change"
    template_name = "accounts/permissions.html"

    def dispatch(self, request, *args, **kwargs):
        self.role = get_object_or_404(Role, pk=kwargs["pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        rows, extras = build_matrix(self.role.codenames())
        ctx.update(title=f"صلاحيات الدور: {self.role}", rows=rows, extras=extras,
                   locked=self.role.is_full_access, cancel_url=reverse("accounts:role_list"))
        return ctx

    def post(self, request, pk):
        if self.role.is_full_access:
            messages.error(request, "دور المدير يملك كل الصلاحيات ولا يُعدَّل.")
            return redirect("accounts:role_list")
        before = self.role.codenames()
        after = services.set_role_permissions(self.role, request.POST.getlist("perms"))
        record(request, Action.PERMISSIONS, self.role,
               {"granted": sorted(after - before), "revoked": sorted(before - after)})
        messages.success(request, "تم حفظ صلاحيات الدور.")
        return redirect("accounts:role_list")


# ================= المرحلة 6: كلمة المرور والتحقق بخطوتين =================
import time  # noqa: E402

from django.contrib.auth import login as auth_login  # noqa: E402
from django.contrib.auth import update_session_auth_hash  # noqa: E402
from django.contrib.auth.mixins import LoginRequiredMixin  # noqa: E402
from django.contrib.auth.views import PasswordChangeView  # noqa: E402
from django.conf import settings  # noqa: E402
from django.utils import timezone  # noqa: E402

from apps.audit.services import client_ip  # noqa: E402

from . import throttle, totp  # noqa: E402
from .forms import PasswordConfirmForm, TwoFactorForm  # noqa: E402

PENDING_KEY = "pending_2fa"
PENDING_TTL = 300


class AccountView(LoginRequiredMixin, TemplateView):
    template_name = "accounts/account.html"


class PasswordChange(LoginRequiredMixin, PasswordChangeView):
    template_name = "accounts/password_change.html"
    success_url = reverse_lazy("core:home")

    def form_valid(self, form):
        response = super().form_valid(form)
        user = self.request.user
        if user.must_change_password:
            user.must_change_password = False
            user.save(update_fields=["must_change_password"])
        record(self.request, Action.PASSWORD_CHANGE, user)
        messages.success(self.request, "تم تغيير كلمة المرور.")
        return response


def _verify_second_factor(user, raw_code):
    """يقبل رمز TOTP أو رمز استرداد (يُستهلك). يرجع 'totp' أو 'recovery' أو None."""
    step = totp.verify(user.totp_secret, raw_code, user.totp_last_step)
    if step is not None:
        user.totp_last_step = step
        user.save(update_fields=["totp_last_step"])
        return "totp"
    digest = totp.hash_recovery(raw_code, settings.SECRET_KEY)
    if digest in user.recovery_codes:
        user.recovery_codes = [c for c in user.recovery_codes if c != digest]
        user.save(update_fields=["recovery_codes"])
        return "recovery"
    return None


class TwoFactorVerifyView(TemplateView):
    """الخطوة الثانية من الدخول: لا يُسجَّل الدخول فعلياً قبل نجاحها."""

    template_name = "accounts/two_factor.html"

    def dispatch(self, request, *args, **kwargs):
        pending = request.session.get(PENDING_KEY)
        if not pending or time.time() - pending["ts"] > PENDING_TTL:
            request.session.pop(PENDING_KEY, None)
            messages.info(request, "انتهت جلسة التحقق. سجّل الدخول من جديد.")
            return redirect("accounts:login")
        self.user = User.objects.filter(pk=pending["uid"], is_active=True).first()
        if self.user is None or not self.user.totp_enabled:
            request.session.pop(PENDING_KEY, None)
            return redirect("accounts:login")
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["form"] = kwargs.get("form") or TwoFactorForm()
        return ctx

    def post(self, request, *args, **kwargs):
        form = TwoFactorForm(request.POST)
        ip = client_ip(request)
        if throttle.is_locked(self.user.get_username(), ip):
            throttle.record_lockout_once(request, self.user.get_username())
            form.add_error(None, "تم تعليق المحاولات مؤقتاً بسبب كثرة الأخطاء. حاول بعد قليل.")
            return self.render_to_response(self.get_context_data(form=form))
        if form.is_valid():
            used = _verify_second_factor(self.user, form.cleaned_data["code"])
            if used:
                pending = request.session.pop(PENDING_KEY)
                auth_login(request, self.user, backend=pending["backend"])
                if used == "recovery":
                    messages.warning(request, f"استُعمل رمز استرداد. المتبقي: {len(self.user.recovery_codes)}. أنشئ رموزاً جديدة قريباً.")
                nxt = pending.get("next") or ""
                return redirect(nxt if nxt.startswith("/") and not nxt.startswith("//") else "core:home")
            record(request, Action.TWOFA_FAILED, username=self.user.get_username())
            form.add_error("code", "الرمز غير صحيح.")
        return self.render_to_response(self.get_context_data(form=form))


class TwoFactorSetupView(LoginRequiredMixin, TemplateView):
    template_name = "accounts/two_factor_setup.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        user = self.request.user
        ctx["enabled"] = user.totp_enabled
        if not user.totp_enabled:
            secret = self.request.session.get("twofa_setup_secret") or totp.new_secret()
            self.request.session["twofa_setup_secret"] = secret
            issuer = "ANIE LAW OFFICE"
            uri = totp.otpauth_uri(secret, user.get_username(), issuer)
            ctx.update(secret=" ".join(secret[i:i + 4] for i in range(0, len(secret), 4)), qr=totp.qr_svg(uri),
                       form=kwargs.get("form") or TwoFactorForm())
        ctx["required"] = bool(user.role and user.role.require_2fa)
        return ctx

    def post(self, request, *args, **kwargs):
        user = request.user
        if user.totp_enabled:
            return redirect("accounts:two_factor_setup")
        secret = request.session.get("twofa_setup_secret")
        form = TwoFactorForm(request.POST)
        if secret and form.is_valid():
            step = totp.verify(secret, form.cleaned_data["code"])
            if step is not None:
                codes = totp.generate_recovery_codes()
                user.totp_secret, user.totp_enabled, user.totp_last_step = secret, True, step
                user.recovery_codes = [totp.hash_recovery(c, settings.SECRET_KEY) for c in codes]
                user.save(update_fields=["totp_secret", "totp_enabled", "totp_last_step", "recovery_codes"])
                request.session.pop("twofa_setup_secret", None)
                record(request, Action.TWOFA_ENABLE, user)
                return render(request, "accounts/recovery_codes.html", {"codes": codes})
            form.add_error("code", "الرمز غير صحيح. تأكد من ساعة هاتفك وأعد المحاولة.")
        return self.render_to_response(self.get_context_data(form=form))


class TwoFactorDisableView(LoginRequiredMixin, TemplateView):
    template_name = "crud/form.html"

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not request.user.totp_enabled:
            return redirect("accounts:account")
        if request.user.is_authenticated and request.user.role and request.user.role.require_2fa:
            messages.error(request, "دورك الوظيفي يُلزم بالتحقق بخطوتين فلا يمكن إيقافه.")
            return redirect("accounts:account")
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(title="إيقاف التحقق بخطوتين", form=kwargs.get("form") or PasswordConfirmForm(),
                   cancel_url=reverse("accounts:account"))
        return ctx

    def post(self, request, *args, **kwargs):
        form = PasswordConfirmForm(request.POST)
        user = request.user
        if form.is_valid():
            if not user.check_password(form.cleaned_data["password"]):
                form.add_error("password", "كلمة المرور غير صحيحة.")
            elif not _verify_second_factor(user, form.cleaned_data["code"]):
                record(request, Action.TWOFA_FAILED)
                form.add_error("code", "الرمز غير صحيح.")
            else:
                user.totp_secret, user.totp_enabled, user.totp_last_step, user.recovery_codes = "", False, 0, []
                user.save(update_fields=["totp_secret", "totp_enabled", "totp_last_step", "recovery_codes"])
                record(request, Action.TWOFA_DISABLE, user)
                messages.success(request, "تم إيقاف التحقق بخطوتين.")
                return redirect("accounts:account")
        return self.render_to_response(self.get_context_data(form=form))


class TwoFactorRegenerateView(LoginRequiredMixin, View):
    def post(self, request):
        user = request.user
        if not user.totp_enabled:
            return redirect("accounts:account")
        codes = totp.generate_recovery_codes()
        user.recovery_codes = [totp.hash_recovery(c, settings.SECRET_KEY) for c in codes]
        user.save(update_fields=["recovery_codes"])
        record(request, Action.TWOFA_ENABLE, user, {"recovery_codes": ["", "regenerated"]})
        return render(request, "accounts/recovery_codes.html", {"codes": codes})


class UserResetTwoFactorView(AppPermissionRequiredMixin, View):
    """المدير يُعيد تعيين التحقق بخطوتين لمستخدم فقد هاتفه ورموز الاسترداد."""

    required_perm = "users.change"

    def post(self, request, pk):
        user = get_object_or_404(User, pk=pk)
        user.totp_secret, user.totp_enabled, user.totp_last_step, user.recovery_codes = "", False, 0, []
        user.save(update_fields=["totp_secret", "totp_enabled", "totp_last_step", "recovery_codes"])
        record(request, Action.TWOFA_RESET, user)
        messages.success(request, "أُعيد تعيين التحقق بخطوتين لهذا المستخدم.")
        return redirect("accounts:user_list")
