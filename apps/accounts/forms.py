from django import forms
from django.contrib.auth import password_validation
from django.contrib.auth.forms import AuthenticationForm

from apps.core.forms import StyledModelForm

from .models import Role, User


class LoginForm(AuthenticationForm):
    def clean(self):
        from apps.audit.services import client_ip

        from . import throttle

        username = self.data.get("username", "")
        ip = client_ip(self.request)
        if throttle.is_locked(username, ip):
            throttle.record_lockout_once(self.request, username)
            raise forms.ValidationError(
                "تم تعليق محاولات الدخول مؤقتاً بسبب كثرة المحاولات الفاشلة. حاول بعد قليل أو اتصل بمدير المكتب.",
                code="locked",
            )
        return super().clean()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].widget.attrs.update(
            {"class": "form-control", "autofocus": True, "autocomplete": "username"}
        )
        self.fields["password"].widget = forms.PasswordInput(
            attrs={"class": "form-control", "autocomplete": "current-password"}
        )


class UserCreateForm(StyledModelForm):
    password1 = forms.CharField(label="كلمة المرور", widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))
    password2 = forms.CharField(label="تأكيد كلمة المرور", widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))

    class Meta:
        model = User
        fields = ["username", "first_name", "last_name", "email", "phone", "role"]

    def clean(self):
        cleaned = super().clean()
        p1, p2 = cleaned.get("password1"), cleaned.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "كلمتا المرور غير متطابقتين.")
        elif p1:
            temp = User(username=cleaned.get("username", ""), first_name=cleaned.get("first_name", ""),
                        last_name=cleaned.get("last_name", ""), email=cleaned.get("email", ""))
            try:
                password_validation.validate_password(p1, temp)
            except forms.ValidationError as exc:
                self.add_error("password1", exc)
        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password1"])
        if commit:
            user.save()
        return user


class UserUpdateForm(StyledModelForm):
    class Meta:
        model = User
        fields = ["username", "first_name", "last_name", "email", "phone", "role"]


class SetPasswordAdminForm(forms.Form):
    new_password1 = forms.CharField(label="كلمة المرور الجديدة", widget=forms.PasswordInput(attrs={"class": "form-control", "autocomplete": "new-password"}))
    new_password2 = forms.CharField(label="تأكيد كلمة المرور", widget=forms.PasswordInput(attrs={"class": "form-control", "autocomplete": "new-password"}))

    def __init__(self, user, *args, **kwargs):
        self.target = user
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned = super().clean()
        p1, p2 = cleaned.get("new_password1"), cleaned.get("new_password2")
        if p1 and p2:
            if p1 != p2:
                self.add_error("new_password2", "كلمتا المرور غير متطابقتين.")
            else:
                try:
                    password_validation.validate_password(p1, self.target)
                except forms.ValidationError as exc:
                    self.add_error("new_password1", exc)
        return cleaned


class RoleForm(StyledModelForm):
    class Meta:
        model = Role
        fields = ["name", "description", "scope_assigned_only", "require_2fa"]


class TwoFactorForm(forms.Form):
    code = forms.CharField(label="رمز التحقق", max_length=20, strip=True,
                           widget=forms.TextInput(attrs={"class": "form-control", "autocomplete": "one-time-code",
                                                         "inputmode": "numeric", "dir": "ltr", "autofocus": True}))


class PasswordConfirmForm(forms.Form):
    password = forms.CharField(label="كلمة المرور الحالية",
                               widget=forms.PasswordInput(attrs={"class": "form-control", "autocomplete": "current-password"}))
    code = forms.CharField(label="رمز التحقق الحالي", max_length=20,
                           widget=forms.TextInput(attrs={"class": "form-control", "dir": "ltr", "inputmode": "numeric"}))
