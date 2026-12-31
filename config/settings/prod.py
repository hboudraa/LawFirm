from .base import *  # noqa: F403
from .base import env

DEBUG = False

# تفعيل HTTPS: يُفعَّل افتراضياً. على الشبكة المحلية بدون HTTPS اضبط USE_HTTPS=False مؤقتاً فقط.
USE_HTTPS = env.bool("USE_HTTPS", default=True)

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SESSION_COOKIE_SECURE = USE_HTTPS
CSRF_COOKIE_SECURE = USE_HTTPS
SECURE_SSL_REDIRECT = env.bool("SECURE_SSL_REDIRECT", default=USE_HTTPS)
SECURE_HSTS_SECONDS = env.int("SECURE_HSTS_SECONDS", default=0)  # ارفعها بعد اختبار HTTPS على VPS
SECURE_HSTS_INCLUDE_SUBDOMAINS = False
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"

# لوحة Django تتجاوز قواعد التطبيق وسجل التدقيق: معطّلة إجبارياً في الإنتاج.
# للصيانة المؤقتة فقط، تُفعَّل صراحةً بـ ENABLE_ADMIN=True في بيئة مغلقة.
ENABLE_ADMIN = False
