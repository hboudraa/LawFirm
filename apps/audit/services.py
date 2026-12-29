from django.conf import settings

from .models import Action, AuditLog

SENSITIVE = {"password", "password1", "password2", "new_password1", "new_password2"}


def client_ip(request):
    if request is None:
        return None
    if getattr(settings, "TRUST_PROXY_HEADERS", False):
        ip = request.META.get("HTTP_X_REAL_IP")
        if ip:
            return ip
    return request.META.get("REMOTE_ADDR") or None


def _text(value):
    return "" if value is None else str(value)


def form_changes(form):
    """يستخرج (القديم، الجديد) للحقول التي تغيرت، دون كلمات المرور."""
    changes = {}
    for name in form.changed_data:
        if name in SENSITIVE:
            continue
        changes[name] = [_text(form.initial.get(name)), _text(form.cleaned_data.get(name))]
    return changes


def record(request, action, obj=None, changes=None, user=None, username=""):
    user = user or (getattr(request, "user", None) if request is not None else None)
    if user is not None and not getattr(user, "is_authenticated", False):
        user = None
    meta = getattr(obj, "_meta", None)
    return AuditLog.objects.create(
        user=user,
        username=(user.get_username() if user else username),
        action=action,
        model_label=meta.label if meta else "",
        object_id=str(obj.pk) if obj is not None and obj.pk else "",
        object_repr=_text(obj)[:255] if obj is not None else "",
        changes=changes or {},
        ip_address=client_ip(request),
    )


__all__ = ["record", "form_changes", "Action"]
