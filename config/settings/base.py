"""الإعدادات المشتركة. القيم الحساسة وقيم البيئة تُقرأ من متغيرات البيئة (.env)."""
from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("SECRET_KEY")
DEBUG = env.bool("DEBUG", default=False)
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=["localhost", "127.0.0.1", "192.168.0.196"])
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=[])

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "apps.core",
    "apps.accounts",
    "apps.audit",
    "apps.lawyers",
    "apps.clients",
    "apps.cases",
    "apps.hearings",
    "apps.documents",
    "apps.finance",
    "apps.tasks",
    "apps.reports",
    "apps.backups",
    "apps.security",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "apps.security.middleware.ContentSecurityPolicyMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "apps.security.middleware.AccountPolicyMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.core.context_processors.office",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# قاعدة البيانات: PostgreSQL افتراضياً عبر DATABASE_URL
DATABASES = {"default": env.db("DATABASE_URL")}
DATABASES["default"]["ATOMIC_REQUESTS"] = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTH_USER_MODEL = "accounts.User"
LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "core:home"
LOGOUT_REDIRECT_URL = "accounts:login"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 10},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# اللغة والمنطقة الزمنية: عربية بالكامل، توقيت الجزائر
LANGUAGE_CODE = "ar"
LANGUAGES = [("ar", "العربية")]
TIME_ZONE = "Africa/Algiers"
USE_I18N = True
USE_TZ = True
LOCALE_PATHS = [BASE_DIR / "locale"]

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

# المرفقات الخاصة: خارج أي مجلد عام، وتُقدَّم لاحقاً عبر views محمية بالصلاحيات فقط
PRIVATE_MEDIA_ROOT = Path(env("PRIVATE_MEDIA_ROOT", default=str(BASE_DIR / "media_private")))

SESSION_COOKIE_AGE = env.int("SESSION_COOKIE_AGE", default=60 * 60 * 8)
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SESSION_COOKIE_HTTPONLY = True

# خلف Nginx فقط: الوثوق بترويسة X-Real-IP لتسجيل عنوان IP الحقيقي
TRUST_PROXY_HEADERS = env.bool("TRUST_PROXY_HEADERS", default=False)
FILE_UPLOAD_PERMISSIONS = 0o640
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024

# اسم المكتب الافتراضي إلى أن تُنشأ إعدادات المكتب في المرحلة 3
OFFICE_NAME_DEFAULT = "ANIE LAW OFFICE"
OFFICE_NAME_AR_DEFAULT = "نظام إدارة مكتب المحاماة"
# === المرحلة 6: الأمان والنسخ الاحتياطي ===
BACKUP_DIR = Path(env("BACKUP_DIR", default=str(BASE_DIR / "backups")))
BACKUP_COPY_DIR = env("BACKUP_COPY_DIR", default="")          # نسخة ثانية (قرص خارجي/مجلد شبكة)
BACKUP_PASSPHRASE = env("BACKUP_PASSPHRASE", default="")      # عبارة تشفير النسخ: احفظها خارج الخادم
BACKUP_KEEP_DAYS = env.int("BACKUP_KEEP_DAYS", default=30)
BACKUP_MIN_KEEP = env.int("BACKUP_MIN_KEEP", default=5)
LOGIN_MAX_FAILURES = env.int("LOGIN_MAX_FAILURES", default=5)     # لكل (مستخدم + عنوان) خلال النافذة
LOGIN_LOCK_MINUTES = env.int("LOGIN_LOCK_MINUTES", default=15)
IDLE_TIMEOUT_MINUTES = env.int("IDLE_TIMEOUT_MINUTES", default=60)  # 0 = بلا حد
CSP_ENFORCE = env.bool("CSP_ENFORCE", default=False)                # False = تقرير فقط
ENABLE_ADMIN = env.bool("ENABLE_ADMIN", default=True)               # أوقفها في الإنتاج: لوحة Django تتجاوز قواعد التطبيق
