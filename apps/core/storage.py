import os

from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.utils.deconstruct import deconstructible


@deconstructible
class PrivateStorage(FileSystemStorage):
    """تخزين خارج أي مسار عام. لا base_url: لا رابط مباشر للملفات.

    المسار يُقرأ من الإعدادات عند كل استعمال (لا عند الاستيراد)، فيحترم `override_settings` في الاختبارات
    ولا تكتب الاختبارات ملفات في مجلد المرفقات الحقيقي.
    """

    def __init__(self, **kwargs):
        super().__init__(base_url=None, **kwargs)

    @property
    def base_location(self):
        return str(settings.PRIVATE_MEDIA_ROOT)

    @property
    def location(self):
        return os.path.abspath(self.base_location)

    def url(self, name):
        raise ValueError("الملفات الخاصة تُقدَّم عبر views محمية فقط.")


private_storage = PrivateStorage()
