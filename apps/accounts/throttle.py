"""تحديد محاولات الدخول: يعتمد على سجل التدقيق نفسه، فيعمل عبر كل عمليات Gunicorn دون حالة في الذاكرة."""
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from apps.audit.models import Action, AuditLog

FAIL_ACTIONS = [Action.LOGIN_FAILED, Action.TWOFA_FAILED]


def _count(since, username=None, ip=None):
    qs = AuditLog.objects.filter(action__in=FAIL_ACTIONS, created_at__gte=since)
    if username is not None:
        qs = qs.filter(username__iexact=username)
    if ip:
        qs = qs.filter(ip_address=ip)
    return qs.count()


def _since_for_user(username):
    window_start = timezone.now() - timedelta(minutes=settings.LOGIN_LOCK_MINUTES)
    last_ok = (AuditLog.objects.filter(action=Action.LOGIN, username__iexact=username)
               .order_by("-created_at").values_list("created_at", flat=True).first())
    return max(window_start, last_ok) if last_ok else window_start


def is_locked(username, ip):
    """قفل إذا كثرت الإخفاقات لهذا (المستخدم + العنوان)، أو لهذا المستخدم من عناوين شتى، أو من هذا العنوان لمستخدمين شتى.
    القفل بحسب العنوان أيضاً يمنع المهاجم من تعطيل حساب المدير الحقيقي من جهاز آخر بسهولة."""
    username = (username or "").strip()
    since_user = _since_for_user(username) if username else timezone.now() - timedelta(minutes=settings.LOGIN_LOCK_MINUTES)
    window = timezone.now() - timedelta(minutes=settings.LOGIN_LOCK_MINUTES)
    limit = settings.LOGIN_MAX_FAILURES
    if username and ip and _count(since_user, username, ip) >= limit:
        return True
    if username and _count(since_user, username) >= limit * 4:
        return True
    if ip and _count(window, ip=ip) >= limit * 8:
        return True
    return False


def record_lockout_once(request, username):
    """يسجّل واقعة القفل مرة كل دقيقة فقط حتى لا يمتلئ السجل بمحاولات المهاجم."""
    from apps.audit.services import record

    recent = AuditLog.objects.filter(action=Action.LOCKOUT, username__iexact=username,
                                     created_at__gte=timezone.now() - timedelta(minutes=1)).exists()
    if not recent:
        record(request, Action.LOCKOUT, username=username[:150])
