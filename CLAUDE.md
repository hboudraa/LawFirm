# CLAUDE.md — دليل السياق الكامل والتغييرات لمشروع `anie_lawP4`

> هذا الملف مخصّص لـ **Claude / Claude Code** ليكمل العمل على النسخة المحلية دون أن يمحو أو يفسد التخصيصات التي أُنجزت قبل المرحلة 5.
> تاريخ آخر تحديث: **28/12/2026** · اللغة: العربية (RTL) · الإطار: Django 6.1.4

---

## 1. نظرة عامة وبيئة التشغيل

| العنصر | القيمة |
|---|---|
| مسار المشروع | `C:\Users\PC\PycharmProjects\anie_lawP4` |
| نظام التشغيل | Windows (win32) — لا يوجد git repo، كل التغييرات مباشرة على الملفات |
| Python | 3.15.3 عبر `.venv\` (`py -3.15 -m venv .venv`) |
| الإعداد الافتراضي | `config.settings.dev` (يُقرأ من `manage.py`) |
| قاعدة بيانات التطوير | `db.sqlite3` عبر `.env` → `DATABASE_URL=sqlite:///db.sqlite3` (تحتوي بيانات تجريبية حقيقية **يجب عدم حذفها**) |
| `.env` المحلي | `DEBUG=True`، `ALLOWED_HOSTS=localhost,127.0.0.1,192.168.0.196`، `SECRET_KEY=...` + متغيرات المرحلة 6 (`BACKUP_PASSPHRASE` عشوائية محلية، `BACKUP_COPY_DIR=./backup_copy`، `CSP_ENFORCE=False`، `ENABLE_ADMIN=True`) — لا تُستبدل بنسخة المصدر |
| حساب التجربة | حساب محلي مُنشأ للتجربة (بيانات الدخول غير منشورة في المستودع العام) |
| الحزم (`requirements/base.txt`) | `Django==6.1.4`، `psycopg[binary]==3.3.10`، `django-environ==0.14.0`، `whitenoise==6.12.0`، `Pillow==13.0.0`، `algeria-geo==1.1.0`، `weasyprint==70.0`، `openpyxl==3.1.5`، `python-docx==1.2.0`، `cryptography==51.0.1`، `segno==1.6.6` |
| التخزين الخاص | `media_private/` (لا يُخدَّم مباشرة، فقط عبر views محمية) + `backups/` و`backup_copy/` للنسخ المشفّرة |
| خادم التطوير | `.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000` |

### أوامر التحقق المعتمدة
```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py test
```
النتيجة الحالية: **406 اختباراً ناجحاً** (9 skipped خاصة بـ PostgreSQL): 314 بعد المرحلة 5 + 79 اختباراً للمرحلة 6 (الأمان، 2FA، القفل، النسخ المشفّرة، التخزين الخاص) + 13 اختباراً لتوسيع لوحة Django (/admin/)، `check` و`makemigrations` نظيفان.

---

## 2. تاريخ التطوير والدمج

1. **المراحل 1–3**: التحليل، إعداد المشروع، الصلاحيات (RBAC بـ 7 أدوار)، سجل التدقيق، المكتب والمحامي، الموكلون، الملفات والقضايا، المستخدمون.
2. **المرحلة 4أ**: الجلسات والأحكام والسجل الزمني والتنبيهات.
3. **المرحلة 4ب**: الوثائق وحركتها ووصلات الاستلام/الإرجاع.
4. **المرحلة 4ج**: الأتعاب والدفعات والإيصالات والمصاريف والتقرير المالي والتفقيط بالعربية.
5. **المرحلة 4د**: المهام، الأرشيف، البحث الشامل، توحيد الهواتف.
6. **بعد 4د (تخصيصات محلية)**: الجغرافيا الجزائرية `algeria-geo`، `PrivateFileWidget`، عزل الأرقام في RTL، أزرار الإنشاء المستقلة، توحيد الهواتف — موثّقة في `CHANGES.md` القسم 9.
7. **المرحلة 5**: مصدر التحديث `C:\Users\PC\Downloads\Archives\files\anie_law_phase5\anie_law\` + نموذجا PDF في `C:\Users\PC\Downloads\Archives\files\`؛ نُسخت `apps/reports/` ووصلات PDF والرسوم انتقائياً، 314 اختباراً ناجحاً.
8. **المرحلة 6 (آخر دمج، 28/12/2026)**: مصدر التحديث `C:\Users\PC\PycharmProjects\phase6_overlay\` (طبقة تراكب مع `apply_phase6.py` و`manifest.json`)؛ الأمان (قفل الدخول، 2FA/TOTP، الخمول، CSP، مشغّلات PostgreSQL) والنسخ الاحتياطي المشفّر `apps/backups`. طُبّق عبر السكربت الرسمي مع دمج يدوي لسطر واحد في `apps/finance/tests/test_finance.py`، 393 اختباراً ناجحاً.
   **القاعدة المتبعة في كل دمج:** نسخ الملفات الجديدة/المشتركة من المصدر، ثم **إعادة تطبيق التخصيصات المحلية فوقها**، وعدم استبدال `.env` أو `db.sqlite3` أو `media_private` أو الهجرات المحلية.

نسخ احتياطية كاملة قبل الدمج محفوظة في:
`C:\Users\PC\AppData\Local\Temp\opencode\backup_pre_phase5` و`C:\Users\PC\AppData\Local\Temp\opencode\backup_pre_phase6`
(وكذلك نسخة الملفات المتأثرة داخل المشروع: `_phase6_backup_20261228_180612`)

---

## 3. ⚠️ التخصيصات المحلية التي **يُمنع استبدالها** (أهم قاعدة في المشروع)

هذه هي النقاط الست من `CHANGES.md` القسم 9، وقد بقيت سليمة بعد دمجي المرحلتين 5 و6 (تحقّقنا بمقارنة MD5 مقابل `backup_pre_phase6`؛ التغيير الوحيد في `requirements/base.txt` هو إضافة `cryptography` و`segno` مع بقاء `algeria-geo==1.1.0`):

| # | التخصيص | الملفات المعنية | لماذا |
|---|---|---|---|
| 1 | **الجغرافية الجزائرية** | `requirements/base.txt` (`algeria-geo==1.1.0`)، `apps/clients/geo.py`، `apps/clients/{models,forms,views,urls,selectors}.py`، `templates/clients/{list,detail}.html`، `static/js/app.js` (`initGeoSelects`)، الهجرات `clients/0002_alter_client_father_name_...`، `0003_client_geo_codes`، `0004_client_geo_choices`، `0005_normalize_phones` | ولاية/دائرة/بلدية تُخزَّن **برموز** (`"06"`…) مع اختيارات كاملة (70 ولاية / 539 دائرة / 1542 بلدية) وتصفية تابعة عبر `/clients/geo/wilaya/`؛ المرحلة 5 تستبدلها بحقول نصية حرة |
| 2 | **حماية الملفات الخاصة** | `apps/core/forms.py` (`PrivateFileWidget` + `_replace_private_file_widgets`)، `apps/core/templates/includes/private_file_widget.html`، `protected_url` في `apps/lawyers/forms.py` و`apps/documents/forms.py` | `PrivateStorage.url()` يرمي `ValueError` عمداً؛ الـ widget يعرض اسم الملف ورابط التحميل المحمي دون استدعائه |
| 3 | **عزل الأرقام في RTL** | `apps/core/templatetags/money.py` (`_format_number` + `money` + `money_html`)، `\|money_html` في `templates/finance/*` و`templates/clients/detail.html`، `format_html` في `apps/finance/views.py` | يمنع انعكاس المبالغ في صفحات الويب العربية: `<span dir="ltr">...` + فاصل NBSP |
| 4 | **مسار وزر إنشاء جلسة مستقل** | `apps/hearings/{urls,views,forms}.py`، `templates/hearings/list.html`، `apps/hearings/tests/test_hearings.py` | `/hearings/new/` بجانب `/hearings/new/<case_pk>/` بنفس الاسم `create`، مع حقل `legal_case` مقيّد بالصلاحيات |
| 5 | **مسار وزر اتفاق أتعاب مستقل** | `apps/finance/{urls,views,forms}.py`، `templates/finance/agreement_list.html`، `static/js/app.js` (`initFeeAgreementClients`)، `apps/finance/tests/test_finance.py` | `/finance/agreements/new/` و`/finance/files/<file_pk>/clients/` مع اختيار الملف والموكل المرتبط به ديناميكياً |
| 6 | **توحيد الهواتف** | `PHONE_FIELDS`/`normalize_phone` في `apps/clients/models.py`، `search_clients` في `apps/clients/selectors.py`، `clients/0005_normalize_phones` (مرتّبة **بعد** هجرات الجغرافيا) | البحث بالأرقام المجردة من المسافات والشرطات |

> **تحذير خاص بالهجرات:** المرحلة 5 تحتوي `apps/clients/migrations/0002_normalize_phones.py` تتعارض مع سلسلة الهجرات المحلية. **لا تُنسخ أبداً**؛ الهجرة المحلية `0005_normalize_phones.py` هي المعتمدة.

---

## 4. مقارنة المرحلة 5 والنماذج PDF

| النموذج | الحجم | النتيجة |
|---|---|---|
| `C:\Users\PC\Downloads\Archives\files\كشف-القضايا-نموذج.pdf` | 17,767 بايت | مطابق لبنية تقرير «كشف القضايا» في المرحلة 5: رأس «مكتب الأستاذ أنيّ للمحاماة» + «الرقم الجبائي» + «كشف القضايا» + «عدد القضايا: 1» + أعمدة (الملف، الموكلون، رقم القضية، الجهة، النوع، المرحلة، الموضوع، المحامي) + «طُبع بتاريخ …» + «صفحة 1 من 1». اعتمدناه مرجعاً للتحقق؛ PDF المولّد محلياً يطابق البنية (مع بيانات `db.sqlite3` المحلية). |
| `C:\Users\PC\Downloads\Archives\files\وصل-أتعاب-نموذج.pdf` | **0 بايت (فارغ)** | لا يمكن قراءته بـ pypdf (`Cannot read an empty file`)؛ لم يُستخدم للمقارنة، وطُبّق قالب وصل الأتعاب القادم من المرحلة 5. إن زوّد المستخدم بنسخة غير فارغة لاحقاً، يلزم ضبط `templates/finance/receipt.html` و`static/css/print.css` عليها. |

---

## 5. ما أُضيف وعدّل من المرحلة 5 (دمج انتقائي)

### 5.1 ملفات جديدة نُسخت كما هي
- `apps/reports/` بالكامل:
  - `data.py` (`Report`, `Section`, `fmt` مع NBSP)، `builders.py` (8 builders)، `registry.py` (8 مواصفات + `allowed_formats`)، `renderers.py` (PDF/Excel/Word + `pdf_response` + `_ensure_pdf_native_libs`)، `charts.py` (`dashboard_charts`)، `views.py` (`ReportHubView`, `ReportDownloadView`)، `urls.py`، `apps.py`، `templatetags/reporting.py`، `tests/test_reports.py`، `__init__.py` + مجلدات `migrations/` و`tests/`.
- `apps/lawyers/migrations/0005_officesettings_tax_id.py`
- `docs/LEGAL_REFERENCES.md`
- `templates/print/base.html`، `templates/reports/{_buttons,hub,pdf}.html`
- `static/css/print.css`، `static/js/dashboard.js`، `static/vendor/chart.umd.js` (Chart.js محلي بلا CDN)

### 5.2 تعديلات انتقائية على ملفات موجودة
| الملف | التغيير المدمج | ما حُفظ |
|---|---|---|
| `config/settings/base.py` | إضافة `"apps.reports"` إلى `INSTALLED_APPS` | `ALLOWED_HOSTS` المحلي (`hakim.dev`…) |
| `config/urls.py` | `path("reports/", include("apps.reports.urls"))` | كل المسارات السابقة |
| `requirements/base.txt` | إضافة `weasyprint==70.0`، `openpyxl==3.1.5`، `python-docx==1.2.0` | `algeria-geo==1.1.0` |
| `apps/lawyers/models.py` | حقل `tax_id` («الرقم الجبائي (اختياري، يُطبع إن وُجد)»، `max_length=50`، `blank=True`) | `protected_url` في `forms.py`، كل الحقول الأخرى |
| `apps/lawyers/tests/test_office.py` | `"tax_id": ""` في `OFFICE_DATA` | اختبارات انحدار `PrivateFileWidget` |
| `apps/core/context_processors.py` | عنصر «التقارير» في القائمة الجانبية لمن يملك `*.print`/`*.export` | عناصر المهام والأرشيف وكل التخصيصات |
| `apps/core/views.py` | `ctx["charts"] = dashboard_charts(u) if len(...) > 1 else None` | الإحصاءات والتنبيهات والمهام والوثائق |
| `apps/core/templatetags/money.py` | فاصل `NBSP = "\u00a0"` في `_format_number` (إصلاح انعكاس RTL) | `_format_number` و`money_html` (تحتفظ بـ `<span dir="ltr">`) |
| `apps/core/tests/test_arabic_numbers.py` | توقّع NBSP في `money` و`money_html` | اختبار `test_money_html_isolates_digits_for_rtl` |
| `apps/finance/views.py` | في `ReceiptView`: `logo_src` + `render_to_response()` يستدعي `pdf_response()` عند `?pdf=1` | `FileClientsView`، `AgreementCreateView` المستقل، `format_html` في ملاحظة تسجيل الدفعة |
| `apps/documents/views.py` | في `ReceiptView`: `logo_src` + `render_to_response()` عند `?pdf=1` | `protected_url` في `forms.py` |
| `templates/finance/receipt.html` و`templates/documents/receipt.html` | استُبدلا بقالبَي المرحلة 5 الموروثين من `print/base.html` (لازم لـ `?pdf=1` ولـ `logo_src` كـ data URI) | لم يكن فيهما تخصيصات محلية |
| `templates/core/home.html` | قسم الرسوم (`charts-data` + `canvas`) و`{% block extra_js %}` بتحميل Chart.js و`dashboard.js` | بقية لوحة التحكم |
| `templates/cases/detail.html`، `templates/cases/legalcase_detail.html`، `templates/clients/detail.html` | إضافة `{% include "reports/_buttons.html" %}` لأزرار PDF/Excel/Word | `full_address`، `money_html`، «استرجاع»، `{% load money %}` في `clients/detail.html` |
| `CHANGES.md`، `PROJECT_STATUS.md`، `docs/LAN_PILOT_AR.md` | توثيق المرحلة 5 والإصلاحات | القسم 9 (قائمة التخصيصات) بقي كما هو |

### 5.3 ما استُبعد عمداً من المرحلة 5
- `apps/clients/migrations/0002_normalize_phones.py` (يتعارض مع سلسلة الهجرات المحلية).
- كل ملفات `media_private/` التجريبية في الأرشيف (عينات PDF/PNG 50–86 بايت) — بياناتك المحلية باقية.
- استبدال `apps/clients/*`، `templates/clients/list.html`، `templates/hearings/list.html`، `templates/finance/agreement_list.html`، `static/js/app.js`، `apps/core/forms.py`، `protected_url`، `money_html`، `|money_html` في قوالب المبالغ، `apps/lawyers/forms.py`، `apps/documents/forms.py`، `.env`، `db.sqlite3`.
- تخفيض `ALLOWED_HOSTS` الافتراضي في `config/settings/base.py`.

---

## 6. الأخطاء التي اكتُشفت وأُصلحت (تفصيل)

### 6.1 انعكاس المبالغ في ملفات Word (آخر إصلاح) — `70000` تظهر `00007`
- **الأعراض:** في مستندات Word المُولَّدة من `/reports/` تظهر الأرقام مقلوبة (`70000` → `00007`).
- **السبب الجذري:** `to_docx()` في `apps/reports/renderers.py` كان يضع النص كاملاً في `run` واحد مع `<w:rtl/>` (وكل فقرة `<w:bidi/>`). Word/LibreOffice تعامل تسلسل الأرقام اللاتينية داخل run باتجاه RTL كسلسلة RTL فتقلب ترتيبها، خصوصاً مع فاصل NBSP في `70 000.00`.
- **الإصلاح في `apps/reports/renderers.py`:**
  - `ARABIC = re.compile(r"([\u0600-\u06ff\u0750-\u077f\ufb50-\ufdff\ufe70-\ufeff]+)")` (تعبير **بقاطعة التقاط**؛ في محاولة أولى نُسيت الأقواس فحُذفت المقاطع العربية من النص، واكتُشف ذلك بفحص `p.text` قبل الاعتماد).
  - `split_bidi(text)`: يقسّم النص إلى مقاطع عربية (RTL) وأرقام/لاتيني (LTR)، ويلحق المسافات المنفردة بالمقطع المجاور لتقليل عدد الـ runs، ويصنّف المقطع عربياً بـ `ARABIC.search(part)` (لا `fullmatch`) حتى لا تُعامل الكلمة العربية + مسافتها كـ LTR.
  - `styled_run(..., ltr=False)`: يضبط `w:ascii`/`w:hAnsi`/`w:cs` على `Arial`، ويكتب `<w:rtl w:val="0"/>` للأرقام (اتجاه LTR صريح يتجاوز `<w:bidi/>` على الفقرة) و`<w:rtl/>` للعربية.
  - `add_bidi_text(p, ...)`: يستعمل `split_bidi` + `styled_run` في `para()` وخلايا الجداول (الرأس والصفوف).
  - **بقي محفوظاً:** `<w:bidi/>` على كل فقرة و`<w:bidiVisual/>` على كل جدول (اختبارات `test_docx_text_and_bidi` تتحقق منهما).
- **اختبار انحدار:** `RenderTests.test_docx_amounts_are_ltr` في `apps/reports/tests/test_reports.py` ينشئ اتفاق `70000` ويتحقق أن كل run يحوي `70` يحمل `<w:rtl w:val="0"/>` وأن النص `70\u00a0000.00` موجود دون قلب.
- **درس مستقبلي:** لا تضع نصاً عربياً وأرقاماً في `run` واحد داخل مستند Word باتجاه RTL استخدم دائماً تقسيم LTR/RTL على مستوى runs.

### 6.2 انعكاس المبالغ في الويب وPDF (NBSP + `money_html`)
- **السبب:** مسافة الأ thousands العادية (`' '`) محايدة في سياق RTL فتُعاد ترتيب مجموعات الأرقام بصرياً (`150 000.00` → `000.00 150`).
- **الإصلاح:** `NBSP = "\u00a0"` في `_format_number` (`apps/core/templatetags/money.py`) و`apps/reports/data.py:fmt()` للـ `Decimal` (`f"{value:,.2f}".replace(",", NBSP)`).
- **التوافق:** احتُفظ بـ `money_html` (`<span dir="ltr">{}</span> د.ج`) وكل `|money_html` في القوالب المحلية؛ حدّثنا `apps/core/tests/test_arabic_numbers.py` لتوقّع NBSP مع الإبقاء على اختبار `money_html`.

### 6.3 WeasyPrint على Windows (مكتبات GTK/Pango الأصلية)
- **الخطأ:** `OSError: cannot load library 'C:\Program Files\Inkscape\bin\libgobject-2.0-0.dll': error 0x7e` عند أول استيراد لـ WeasyPrint؛ المكتبة موجودة لكن مسارها ليس على `PATH`/`add_dll_directory` لعملية Python.
- **الإصلاح:** `_ensure_pdf_native_libs()` في `apps/reports/renderers.py` يُستدعى قبل استيراد `weasyprint` في `html_to_pdf()` و`make_fetcher()`. على `win32` فقط يبحث عن `libgobject-2.0-0.dll` في:
  1. `C:\Program Files\GTK3-Runtime Win64\bin`
  2. `C:\Program Files\Inkscape\bin` (الموجود فعلياً على هذا الجهاز)
  3. `C:\Program Files\GIMP 2\bin`
  ويستدعي `os.add_dll_directory(folder)` ويُضيف المسار إلى `PATH`. **لا أثر له على Linux/Docker** (يُرسل `sys.platform != "win32"` مباشرة).
- **التحقق:** استيراد WeasyPrint وتوليد PDF فعلي نجح (كشف القضايا ~396 KB، وصل الأتعاب ~397 KB، وصل الوثيقة ~396 KB، كلها تبدأ بـ `%PDF`).

### 6.4 `PrivateFileWidget` و`PrivateStorage.url()`
- **السبب:** `PrivateStorage.url()` يرمي `ValueError("الملفات الخاصة تُقدَّم عبر views محمية فقط.")`، فكانت صفحة `/settings/office/` تنهار عند وجود شعار.
- **الإصلاح:** `PrivateFileWidget` في `apps/core/forms.py` يتجاوز `is_initial()` و`format_value()` و`get_context()` دون استدعاء `value.url`، ويمرّر `protected_url` و`initial_name` إلى `apps/core/templates/includes/private_file_widget.html`؛ و`BootstrapFormMixin._replace_private_file_widgets()` يستبدل تلقائياً ملفات `private_storage`. اختبارات الانحدار في `apps/lawyers/tests/test_office.py` و`apps/documents/tests/test_documents.py`.

### 6.5 خطأ `instance.pk` مع مفاتيح UUID
- اكتُشف في المرحلة 4ج: مفاتيح UUID تُولَّد عند إنشاء الكائن، ففحص «جديد أم تعديل» عبر `instance.pk` كان خاطئاً في 3 نماذج (منها تعبئة المحكمة/Mحامي تلقائياً في نموذج الجلسة). صُحّح بفحص `instance._state.adding`.

### 6.6 توحيد أرقام الهواتف وترتيب الهجرات
- `normalize_phone()` في `apps/clients/models.py` يُطبَّق عند `save()`، و`search_clients()` يبحث بالرقم المجرد، والهجرة `clients/0005_normalize_phones` تنظّف القيم القديمة **بعد** `0003_client_geo_codes` و`0004_client_geo_choices`. لا تُعاد ترتيب الهجرات ولا تُستبدل بهجرة المرحلة 5.

---

## 7. الهجرات وقاعدة البيانات

الهجرات المطبّقة حالياً (لا توجد هجرات معلّقة):
```
accounts/0001_initial, 0002_seed_roles,
        0003_role_require_2fa_user_must_change_password_and_more             ← المرحلة 6
audit/0001_initial, 0002_alter_auditlog_action                               ← المرحلة 6
backups/0001_initial                                                        ← المرحلة 6
cases/0001_initial, 0002_seed_lookups, 0003_caseevent_judgment
clients/0001_initial, 0002_alter_client_father_name_alter_client_mother_name_and_more,
        0003_client_geo_codes, 0004_client_geo_choices, 0005_normalize_phones   ← محلية
core/0001_initial
documents/0001_initial
finance/0001_initial, 0002_seed_lookups
hearings/0001_initial
lawyers/0001_initial, 0002_..., 0003_..., 0004_officesettings_receipt_prefix,
        0005_officesettings_tax_id                                            ← المرحلة 5
security/0001_immutable_tables                                              ← المرحلة 6 (PostgreSQL فقط)
tasks/0001_initial
```
`apps/reports/` بلا نماذج (لا هجرة له). لم يُمسّ بأي بيانات تجريبية في `db.sqlite3`، بل طُبّقت الهجرات الأربع الجديدة فقط.

---

## 8. ما أُنجز في المرحلة 5 (مرجع الوظائف)

- **8 مستندات × 3 صيغ (PDF / XLSX / DOCX)** من `apps/reports/registry.py`:
  `client-card`، `case-file-card`، `case-tracking`، `client-statement` (بـ `pk`)،
  `cases-list`، `hearings-report`، `income-expense`، `activity-report`.
  مسارات: `/reports/` (المركز)، `/reports/<slug>/<fmt>/`، `/reports/<slug>/<uuid:pk>/<fmt>/`.
- **صلاحيات:** PDF يتطلب `<module>.print`، Excel/Word يتطلب `<module>.export`، مع `require` إضافي (مثل `finance.view`)، وحصر البيانات عبر selectors (404 لما لا يراه المستخدم). السكرتير لا يملك print/export افتراضياً.
- **رأس المستند:** الشعار كـ data URI (آمن مع جالب WeasyPrint المقيّد)، بيانات المكتب والمحامي، `tax_id` إن وُجد، تاريخ الطباعة، رقم الصفحة، التذييل، وتسجيل `Action.PRINT`/`Action.EXPORT` في سجل النشاطات.
- **جالب موارد WeasyPrint المقيّد (`make_fetcher`):** يسمح بـ `data:` و`http://local/static/...` (عبر `finders.find` أو `STATIC_ROOT`) ويحجب أي طلب شبكة أو `..` (اختبار `test_fetcher_blocks_network_and_path_traversal`).
- **الوصلات:** `?pdf=1` على `/finance/payments/<pk>/receipt/` و`/documents/receipts/<pk>/` يُرجع PDF عبر `pdf_response()` بلا شريط أدوات وبالشعار المضمّن.
- **الرسوم:** `dashboard_charts(user)` محصورة بالصلاحيات، Chart.js محلي في `static/vendor/chart.umd.js` + `static/js/dashboard.js` + `{{ charts|json_script:"charts-data" }}`.

### 8.2 ما أُنجز في المرحلة 6 (الأمان والنسخ الاحتياطي)
- **`apps/backups`:** تشفير `AES-256-GCM` على دفعات (`crypto.py`)، إنشاء/تحقق/استعادة/احتفاظ/فهرسة يتيمة (`service.py`)، نموذج `BackupRecord`، صفحة `/backups/`، وأوامر `backup_now` و`verify_backup` و`restore_backup` و`prune_backups` و`backup_scheduler`. النسخة الثانية تُكتب في `BACKUP_COPY_DIR` (محلياً `./backup_copy`).
- **`apps/security`:** `AccountPolicyMiddleware` (خمول `IDLE_TIMEOUT_MINUTES=60`، إلزام تغيير كلمة المرور، إلزام 2FA حسب الدور)، `ContentSecurityPolicyMiddleware` (تقرير فقط محلياً `CSP_ENFORCE=False`) + `/csp-report/`، وهجرة `security/0001_immutable_tables` (مشغّلات PostgreSQL تمنع تعديل/حذف سجلات التدقيق والحسابات المحمية؛ لا تُفعّل على SQLite).
- **`apps/accounts`:** قفل الدخول (`LOGIN_MAX_FAILURES=5`، `LOGIN_LOCK_MINUTES=15`)، TOTP RFC 6238 ورموز استرداد (`totp.py`، `throttle.py`)، صفحات `/accounts/me/` و`/accounts/password/` و`/accounts/2fa/setup/` و`/accounts/2fa/` وإعادة تعيين 2FA من المدير (`settings/users/<pk>/reset-2fa/`).
- **CSP بلا سكربتات مضمّنة:** `templates/base.html` يستدعي `static/js/theme-init.js`، و`templates/print/base.html` يستدعي `static/js/ui-actions.js` لزر الطباعة `data-print`؛ بقي `?pdf=1` و`logo_src` data URI سليمين.
- **`PrivateStorage` (`apps/core/storage.py`):** `base_location` تقرأ `settings.PRIVATE_MEDIA_ROOT` عند الاستعمال لا عند الاستيراد، فتحترم `override_settings` ولا تكتب اختبارات المرحلة 6 في `media_private/` الحقيقي (116 ملفاً بلا تغيير). `url()` لا يزال يرمي `ValueError` و`PrivateFileWidget` سليم.
- **RBAC/Nشر:** وحدة `backups` أصبحت فعّالة في `MODULES` مع رابط في القائمة الجانبية بصلاحية `backups.view`؛ `ENABLE_ADMIN=True` محلياً (تُضبط `False` في الإنتاج)، `docker-compose.yml` يحوي حاوية `backup_scheduler` و`BACKUP_HOST_COPY_DIR`، ووثائقا `docs/BACKUP_RESTORE_AR.md` و`docs/SECURITY_REVIEW_AR.md`.
- **الدمج الانتقائي:** نُفّذ `apply_phase6.py` الرسمي (70 ملفاً، 0 تعارض)؛ التعارض الوحيد `apps/finance/tests/test_finance.py` دُمج يدوياً بإضافة `serialized_rollback = True` فقط مع الإبقاء على اختبارات `/finance/agreements/new/` و`/finance/files/<pk>/clients/`.

### 8.3 توسيع لوحة Django (/admin/) — 28/12/2026
- **تسجيل كل نماذج العمل:** `apps/{clients,cases,hearings,documents,finance,tasks,audit,backups,lawyers}/admin.py` جديدة + توسيع `apps/accounts/admin.py` (User/Role/RolePermission/UserPermissionOverride). قوائم وفلاتر وبحث عربية؛ `makemigrations` لم يتأثر (لا نماذج جديدة).
- **`apps/core/admin.py` (أساسات مشتركة):**
  - `ViewOnlyAdmin`: للسجلات المضافة فقط (`Payment`، `PaymentReversal`، `CaseEvent`، `DocumentMovement`، `AuditLog`) — يمنع الإضافة/التعديل/الحذف ويعرض كل الحقول قراءة فقط، فلا تكسر اللوحة استثناءات «لا يُعدَّل/لا يُحذف» في النماذج.
  - `SingletonAdmin`: لإعدادات المكتب وملف المحامي (كائن واحد، لا حذف).
  - `PrivateStorageFilesMixin`: يستبدل widget حقول `private_storage` بـ `PrivateFileWidget` — بدونه ينهار نموذج التغيير في اللوحة عند وجود ملف لأن `ClearableFileInput` يقرأ `PrivateStorage.url()` الممنوع.
- **حذف `Expense` ممنوع من اللوحة** (التصحيح بالإلغاء الموثق من التطبيق)؛ وقائمة اتفاقات الأتعاب تعرض «المدفوع/المتبقي» عبر دالتي النموذج.
- الوصول للوحة بقي superuser/staff فقط وتحت `ENABLE_ADMIN`. الاختبارات الجديدة في `apps/core/tests/test_admin.py` (13 اختباراً).

---

## 9. التحقق الفعلي بعد كل التعديلات

```powershell
.\.venv\Scripts\python.exe manage.py check                            # System check identified no issues (0 silenced).
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run # No changes detected
.\.venv\Scripts\python.exe manage.py migrate                          # 4 هجرات جديدة للمرحلة 6
.\.venv\Scripts\python.exe manage.py test                             # Ran 406 tests ... OK (skipped=9)
.\.venv\Scripts\python.exe manage.py test apps.reports                # Ran 31 tests ... OK
.\.venv\Scripts\python.exe manage.py backup_now                       # نسخة مشفّرة + نسخة ثانية + تحقق
```
مسارات فُحصت بطلب HTTP فعلي بعد تسجيل الدخول (الصفحات `200`، `/csp-report/` و`/accounts/2fa/recovery/` `405` لأنها POST-only):
```
/  /accounts/me/  /accounts/password/  /accounts/2fa/setup/  /accounts/2fa/  /backups/
/reports/  /reports/cases-list/pdf/  /reports/cases-list/xlsx/  /reports/cases-list/docx/
/clients/  /clients/new/  /clients/geo/wilaya/?wilaya=06
/hearings/  /hearings/new/
/finance/  /finance/agreements/new/  /finance/expenses/  /finance/report/
/settings/office/  /settings/lawyer/
/tasks/  /search/?q=test  /archive/  /audit/  /admin/
/finance/payments/<pk>/receipt/  و +?pdf=1
/documents/receipts/<pk>/        و +?pdf=1
```
مقارنة نص PDF المولّد لكشف القضايا مع `كشف-القضايا-نموذج.pdf` عبر `pypdf`: البنية والترتيب متطابقان (الاختلاف فقط في بيانات المكتب/الفترة من `db.sqlite3`).

---

## 10. ملاحظات ومخاطر معروفة (مهم لـ Claude)

1. **لا يوجد git**: لا يمكن `git diff`/`git checkout`؛ عند أي تعديل حساس اعمل نسخة احتياطية أولاً (`backup_pre_phase5`، `backup_pre_phase6`، و`_phase6_backup_20261228_180612`).
2. **ترميز PowerShell مع العربية**: تمرير نصوص عربية عبر stdin (`@'...'@ | python -`) يحوّلها إلى `?` بسبب ترميز Console؛ استخدم ملفات `.py` مكتوبة بـ UTF-8 أو `[Console]::OutputEncoding=[System.Text.Encoding]::UTF8` عند طباعة العربية.
3. **اختبار تزامن SQLite متذبذب أحياناً**: `apps/finance/tests/test_finance.py` (`ConcurrencyTests`) قد يفشل عشوائياً على SQLite؛ أُضيف `serialized_rollback = True` في المرحلة 6 لاستعادة بيانات الأدوار بعد `TransactionTestCase`، وأُعيد التشغيل ونجح. لا تظنه مرتبطاً بتعديلات التقارير.
4. **Docker/PostgreSQL لم يُجرَّبا في هذه النسخة**: `Dockerfile` يثبّت `libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz0b fonts-noto-core`، لكن لم تُبنَ صورة الحاوية ولا اختُبر توليد PDF أو مشغّلات `security/0001_immutable_tables` داخلها. **اختبرهما داخل Docker قبل النشر.**
5. **`BACKUP_PASSPHRASE` سرّية جداً**: مخزّنة في `.env` المحلي فقط ولا تُنسخ للمصدر؛ **فقدانها = فقدان كل النسخ المشفّرة**. احفظها خارج الخادم، واضبط `BACKUP_HOST_COPY_DIR` على قرص/مجلد خارجي قبل الإنتاج.
6. **`وصل-أتعاب-نموذج.pdf` فارغ (0 بايت)**: إن أرسل المستخدم نسخة صالحة، عدّل `templates/finance/receipt.html` و`static/css/print.css` لمطابقتها دون كسر `?pdf=1` أو `pdf_response` (الشعار يجب أن يبقى `logo_src` data URI).
7. **البحث الشامل** يستعمل `iregex`؛ التحقق من العربية على PostgreSQL لازم قبل الإنتاج.
8. **الخطوط في PDF**: فُصلت إلى عائلتين `CairoLat` و`CairoAr` في `templates/reports/pdf.html` و`static/css/print.css` (ملفات woff2 موجودة في `static/fonts/`) لأن WeasyPrint لا يتعامل جيداً مع تقسيم خط عربي/لاتيني لنفس العائلة بـ `unicode-range`.
9. **المرحلة القادمة** (من `PROJECT_STATUS.md`): المرحلة 7 (النشر على VPS: Gunicorn/Nginx/HTTPS/systemd) مع `ENABLE_ADMIN=False` و`CSP_ENFORCE=True` و`BACKUP_HOST_COPY_DIR` خارجي.

---

## 11. خلاصة قاعدة العمل مع Claude

- **اقرأ القسم 3 قبل أي تعديل**؛ إذا وصلت تحديثات جديدة من المصدر، لا تنسخ فوق الملفات المحلية، بل قارن ثم أعد تطبيق التخصيصات الست.
- **لا تحذف `money_html`** ولا تستبدل `|money_html` بـ `|money` في قوالب المبالغ المحلية.
- **لا تستبدل سلسلة هجرات `apps/clients/migrations/`**.
- **في Word: دائماً runs منفصلة باتجاه صريح للأرقام** (`<w:rtl w:val="0"/>`).
- **لا تستبدل `.env` المحلي** (يحوي `BACKUP_PASSPHRASE` والقيم المحلية) ولا `db.sqlite3` ولا `media_private/`.
- **بعد أي تغيير:** شغّل `manage.py check`، `makemigrations --check --dry-run`، `manage.py test`، ثم اختبر `/reports/<slug>/docx/` و`/reports/<slug>/pdf/` و`?pdf=1` و`/backups/` فعلياً.
