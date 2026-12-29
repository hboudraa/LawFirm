import logging

from django.http import HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

logger = logging.getLogger("anie.csp")


@csrf_exempt
@require_POST
def csp_report(request):
    """يسجّل انتهاكات CSP في سجل الخادم (مقتطع الحجم) ليُفحص قبل تفعيل الإلزام."""
    logger.warning("CSP violation: %s", request.body[:2000].decode("utf-8", "replace"))
    return HttpResponse(status=204)
