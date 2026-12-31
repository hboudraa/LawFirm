# دليل نقل وتشغيل المشروع على جهاز جديد

## 1. محتوى الأرشيف `anie_lawP4_transfer.zip`
- كل الكود والقوالب والملفات الثابتة (`apps/`, `config/`, `templates/`, `static/`, `deploy/`, `docs/`, `requirements/`, `manage.py`, ...).
- `.env` المحلي (SQLite، `DEBUG=True`).
- `db.sqlite3` (قاعدة البيانات الحالية بكل البيانات التجريبية).
- `media_private/` (الشعار والوثائق والملفات الخاصة).
- `CHANGES.md` (سجل كل التغييرات) و`TRANSFER_GUIDE.md` (هذا الدليل).
- **غير مضمّن:** `.venv/`، `__pycache__/`، `.idea/`، `staticfiles/`، `deploy/certs/` (تُنشأ أو تُنسخ حسب الحاجة).

## 2. خطوات التشغيل على الجهاز الجديد (Windows / PowerShell)

1. فك الضغط في مجلد، مثلاً `C:\Users\<اسمك>\PycharmProjects\anie_lawP4`.
2. تأكد من تثبيت **Python 3.15** (أو 3.12+ المتوافق مع Django 6.1) وأن `python` و`pip` يعملان.
3. أنشئ بيئة افتراضية وثبّت الحزم:
   ```powershell
   cd C:\Users\<اسمك>\PycharmProjects\anie_lawP4
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install --upgrade pip
   .\.venv\Scripts\python.exe -m pip install -r requirements/base.txt
   ```
   > ملاحظة: `requirements/base.txt` يتضمن `algeria-geo==1.1.0`، وهو ضروري لوحدة الموكلين.
4. تحقق من قاعدة البيانات (الهجرات مطبّقة أصلاً في `db.sqlite3`، والأمر آمن للتكرار):
   ```powershell
   .\.venv\Scripts\python.exe manage.py migrate
   ```
5. شغّل الاختبارات للتأكد من سلامة النقل:
   ```powershell
   .\.venv\Scripts\python.exe manage.py test
   ```
   المتوقع: **283 اختباراً ناجحاً**.
6. شغّل خادم التطوير:
   ```powershell
   .\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
   ```
7. افتح `http://127.0.0.1:8000/` وسجّل الدخول بحساب المدير الذي أنشأته محلياً بـ `createsuperuser`.

## 3. ملاحظات مهمة لمتابعة العمل
- **قبل أي نشر فعلي:** غيّر `SECRET_KEY` في `.env` واضبط `DEBUG=False` و`ALLOWED_HOSTS` و`CSRF_TRUSTED_ORIGINS`.
- **الملفات الخاصة:** لا تُفتح مباشرة من `media_private/`؛ كل التحميل يمر عبر views محمية (`/files/office-logo/`, `/files/lawyer-photo/`, `/documents/<pk>/file/`). لا تُزَل `PrivateFileWidget` من `apps/core/forms.py`.
- **الجغرافيا:** تُخزَّن الرموز (`"06"`, `"0601"`) لا الأسماء. لا تستبدل `apps/clients/geo.py` ولا الهجرات `0003`/`0004` ولا `algeria-geo==1.1.0`.
- **المبالغ:** استخدم دائماً `|money_html` في القوالب حتى لا تنعكس الأرقام في صفحة `dir="rtl"`.
- **عند تطبيق تحديث جديد من المصدر:** راجع القسم 9 في `CHANGES.md` (قائمة الملفات الحساسة التي يجب إعادة تطبيقها بعد النسخ).
- **النسخ الاحتياطي:** احتفظ بنسخة من `db.sqlite3` و`media_private/` قبل أي تجربة على البيانات الحقيقية.

## 4. استكشاف الأخطاء الشائع
| الخطأ | الحل |
|---|---|
| `No module named algeria_geo` | `pip install -r requirements/base.txt` داخل `.venv` |
| `ValueError: الملفات الخاصة تُقدَّم عبر views محمية فقط.` | هذا سلوك مقصود عند استدعاء `PrivateStorage.url()` مباشرة؛ استخدم رابط الـ view المحمية |
| `DisallowedHost` | أضف اسم المضيف إلى `ALLOWED_HOSTS` في `.env` |
| `Static files not loading` | شغّل `manage.py collectstatic` عند `DEBUG=False` |
