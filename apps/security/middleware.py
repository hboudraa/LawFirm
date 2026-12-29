import time

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import logout
from django.shortcuts import redirect
from django.urls import reverse

EXEMPT_PREFIXES = ("/accounts/", "/static/", "/csp-report/")


class AccountPolicyMiddleware:
    """سياسات الحساب: انتهاء الجلسة عند الخمول، وإلزام تغيير كلمة المرور، وإلزام التحقق بخطوتين للأدوار المحددة."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            now = int(time.time())
            idle = settings.IDLE_TIMEOUT_MINUTES * 60
            last = request.session.get("_last_seen")
            if idle and last and now - last > idle:
                logout(request)
                messages.info(request, "انتهت الجلسة بسبب عدم النشاط. سجّل الدخول من جديد.")
                return redirect(f"{reverse('accounts:login')}?next={request.path}")
            if not last or now - last >= 60:
                request.session["_last_seen"] = now
            if not request.path.startswith(EXEMPT_PREFIXES):
                if user.must_change_password:
                    return redirect("accounts:password_change")
                if user.needs_2fa_setup:
                    return redirect("accounts:two_factor_setup")
        return self.get_response(request)


class ContentSecurityPolicyMiddleware:
    """سياسة CSP صارمة. تبدأ في وضع «التقرير فقط» (CSP_ENFORCE=False) لاكتشاف أي اعتماد على سكربتات مضمَّنة قبل الإلزام."""

    def __init__(self, get_response):
        self.get_response = get_response
        self.policy = "; ".join([
            "default-src 'self'", "script-src 'self'", "style-src 'self' 'unsafe-inline'", "img-src 'self' data:",
            "font-src 'self'", "connect-src 'self'", "object-src 'none'", "base-uri 'self'", "form-action 'self'",
            "frame-ancestors 'none'",
        ])

    def __call__(self, request):
        response = self.get_response(request)
        if settings.CSP_ENFORCE:
            response["Content-Security-Policy"] = self.policy
        else:
            response["Content-Security-Policy-Report-Only"] = f"{self.policy}; report-uri /csp-report/"
        response.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=()")
        return response
