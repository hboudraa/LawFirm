from .base import *  # noqa: F403

DEBUG = True

# في التطوير والاختبار لا حاجة لملف manifest الخاص بالملفات الثابتة
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
MIDDLEWARE = [m for m in MIDDLEWARE if "whitenoise" not in m]  # noqa: F405

# تسريع الاختبارات فقط (لا يُستعمل في الإنتاج)
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
