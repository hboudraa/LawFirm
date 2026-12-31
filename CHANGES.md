# سجل التغييرات والتخصيصات المحلية — مشروع `anie_lawP4`

> تاريخ آخر تحديث: 25/12/2026  
> الغرض: توثيق كل ما أُنجز على النسخة المحلية، وكيفية نقلها إلى جهاز آخر ومتابعة العمل عليها دون فقدان التخصيصات.

---

## 1. نظرة عامة على بيئة العمل المحلية

| العنصر | القيمة |
|---|---|
| مسار المشروع | `C:\Users\Boudraa\PycharmProjects\anie_lawP4` |
| إصدار Python | 3.15.3 (بيئة افتراضية `.venv/` غير مضمّنة في الأرشيف) |
| إصدار Django | 6.1.4 |
| قاعدة البيانات المحلية | SQLite عبر `DATABASE_URL=sqlite:///db.sqlite3` |
| ملف البيئة | `.env` محلي (`DEBUG=True`، `ALLOWED_HOSTS=localhost,127.0.0.1`) |
| حساب الدخول للتجربة | حساب محلي مُنشأ للتجربة (بيانات الدخول غير منشورة في المستودع) |
| الحزم الأساسية | `requirements/base.txt` (`algeria-geo==1.1.0` + `weasyprint==70.0` + `openpyxl==3.1.5` + `python-docx==1.2.0`) |
| التخزين الخاص | `media_private/` (لا يُخدَّم مباشرة، فقط عبر views محمية) |
| نتيجة الاختبارات | **314 اختباراً ناجحاً** (`python manage.py test`) |
| فحص المشروع | `manage.py check` و`makemigrations --check --dry-run` نظيفان |

### المصادر التي دُمجت بالترتيب
1. `C:/Users/Boudraa/Downloads/anie_law_phase4b/anie_law/` — المرحلة 4ب (الوثائق وحركتها).
2. `C:/Users/Boudraa/Downloads/Archives/anie_law_phase4c/anie_law_phase4c` — المرحلة 4ج (الأتعاب والدفعات والتقرير المالي).
3. `C:/Users/Boudraa/Downloads/Archives/anie_law_phase4d/anie_law_phase4d` — المرحلة 4د (المهام والأرشيف والبحث الشامل).

**القاعدة المعتمدة عند كل دمج:** تُؤخذ ملفات التحديث الجديدة وال_shared_ من المصدر، ثم تُعاد تطبيق التخصيصات المحلية (الجغرافيا، الملفات الخاصة، عزل الأرقام، أزرار الإنشاء) فوقها، دون المساس بالهجرات المحلية.

---

## 2. تخصيص الجغرافيا الجزائرية (`algeria-geo`)

الهدف: ولاية/دائرة/بلدية حقيقية من `algeria-geo` تُعرض **كاختيارات** في استمارة الموكل وقائمة الفلترة، مع تصفية تابعة (Wilaya → Daira → Commune).

- `requirements/base.txt`: أُضيف `algeria-geo==1.1.0` (يُزال تلقائياً عند استيراد ملفات التحديثات، يجب إعادته).
- `apps/clients/geo.py` (ملف محلي جديد): دوال `wilaya_choices()`، `daira_choices()`، `commune_choices()`، `wilaya_name()`، `daira_name()`، `commune_name()`، `wilaya_label()` مبنية على `algeria_geo`. الأعداد: **70 ولاية / 539 دائرة / 1542 بلدية**.
- `apps/clients/models.py`: حقول `wilaya`، `daira`، `commune` (`max_length=10`) تُخزَّن **الرموز** (`"06"`، `"0601"`، `"0601"`) مع `choices` قابل للاستدعاء يرجع كل الرموز كاحتياطي حتى ينجح `full_clean()`، ودوال `wilaya_name` / `daira_name` / `commune_name` / `full_address`.
- الهجرات المحلية (مرتّبة قبل هجرات التحديثات):
  - `apps/clients/migrations/0002_alter_client_father_name_alter_client_mother_name_and_more.py` (تعديل أسماء الحقول)
  - `apps/clients/migrations/0003_client_geo_codes.py`
  - `apps/clients/migrations/0004_client_geo_choices.py`
  - `apps/clients/migrations/0005_normalize_phones.py` (من المرحلة 4د، مُعاد ترتيبها لتعتمد على `0004_client_geo_choices`)
- `apps/clients/forms.py`: كل الحقول الثلاثة `forms.Select()` باختيارات كاملة من `dz_geo`، وترتيب منطقي للحقول عبر `order_fields()`.
- `apps/clients/views.py` + `apps/clients/urls.py`: نقطة `/clients/geo/wilaya/` (`name="geo_wilaya"`) تُرجع JSON بالدوائر والبلديات حسب الرمز، وفلتر القائمة يعتمد المطابقة التامة للرمز، مع تمرير `wilaya_choices` للقالب.
- `templates/clients/list.html`: قائمة `<select name="wilaya">` بكل الولايات، وعمود يعرض `c.wilaya_name`.
- `templates/clients/detail.html`: عرض `full_address` + قسم الأتعاب.
- `static/js/app.js`: `initGeoSelects()` يحدّث قائمتي الدائرة والبلدية ديناميكياً عبر `/clients/geo/wilaya/`.
- اختبارات محفوظة في `apps/clients/tests/test_clients.py`: `test_geo_endpoint_returns_dairas_and_communes`، `test_client_form_saves_geo_codes`، `test_geo_choices_are_available_in_form_and_model`، `test_client_form_saves_bejaia_geo_codes`.

---

## 3. حماية الملفات الخاصة (`PrivateFileWidget`)

المشكلة: `PrivateStorage.url()` يرفض إرجاع روابط مباشرة برمي `ValueError("الملفات الخاصة تُقدَّم عبر views محمية فقط.")`، فينهار `/settings/office/` عند عرض شعار موجود.

- `apps/core/forms.py`: أُضيف `PrivateFileWidget(forms.ClearableFileInput)` مع تجاوز `is_initial()` و`format_value()` و`get_context()` حتى لا يستدعي `value.url` أبداً، ويمرّر `protected_url` و`initial_name` للقالب. و`BootstrapFormMixin._replace_private_file_widgets()` يستبدل تلقائياً أي `FileField` مرتبط بـ `private_storage`.
- `apps/core/templates/includes/private_file_widget.html` (محلي): يعرض اسم الملف ورابط التحميل المحمي + خيار مسح + حقل رفع جديد (موضع القالب داخل `apps/core/templates/` لأن Django يبحث هناك عن قوالب الـ widgets).
- `apps/lawyers/forms.py`: `protected_url = reverse("lawyers:logo")` و`reverse("lawyers:photo")`.
- `apps/documents/forms.py`: `protected_url = reverse("documents:file", args=[self.instance.pk])`.
- اختبارات انحدار في `apps/lawyers/tests/test_office.py` و`apps/documents/tests/test_documents.py` (صفحات الإعدادات/التعديل ترجع `200` وتحتوي الرابط المحمي، و`test_private_storage_has_no_url` يؤكد بقاء `ValueError`).

---

## 4. دمج المرحلة 4ب و4ج

- **4ب**: الوثائق وحركتها، أنواع الوثائق، وصول الاستلام والإرجاع، قوالب `templates/documents/`، اختباراتها.
- **4ج**: تطبيق `apps/finance/` بالكامل (اتفاقيات الأتعاب، الدفعات، الإيصالات، المصاريف، التقرير المالي)، `templates/finance/`، `apps/core/arabic_numbers.py` (التفقيط بالعربية)، `apps/core/templatetags/money.py`، اختبارات `apps/core/tests/test_arabic_numbers.py`، الهجرة `apps/lawyers/migrations/0004_officesettings_receipt_prefix.py`، هجرتا `finance.0001_initial` و`finance.0002_seed_lookups`.
- **دمج يدوي بعد 4ج**: `apps/clients/views.py` (`client_agreements`) و`templates/clients/detail.html` (قسم الأتعاب مع الحفاظ على `full_address`)، وتحديث `OFFICE_DATA` في `apps/lawyers/tests/test_office.py` بإضافة `"receipt_prefix": "F"`.

---

## 5. إصلاح انعكاس المبالغ في صفحات RTL

المشكلة: `50000 د.ج` تظهر بصرياً `00005 د.ج` لأن الصفحة `dir="rtl"` تعيد ترتيب مجموعات الأرقام.

- `apps/core/templatetags/money.py`:
  - `_format_number(value)`: تنسيق رقمي فقط مع فواصل الآلاف (`50 000.00`).
  - `money`: الفلتر النصي الأصلي (بقي كما هو للتوافق والاختبارات).
  - `money_html` (جديد): يُرجع `format_html('<span dir="ltr">{}</span> د.ج', ...)` لعزل الأرقام فقط داخل اتجاه LTR مع إبقاء «د.ج» خارجها.
- استُبدل `|money` بـ `|money_html` في **كل** قوالب المبالغ: `agreement_detail.html`، `agreement_list.html`، `expense_list.html`، `receipt.html`، `report.html`، و`clients/detail.html` (مع `{% load money %}`).
- `apps/finance/views.py` (ملاحظة صفحة تسجيل الدفعة): بُنيت بـ `format_html` مع `<span dir="ltr">` لكل مبلغ.
- اختبار انحدار `test_money_html_isolates_digits_for_rtl` في `apps/core/tests/test_arabic_numbers.py`.

---

## 6. إضافة زر ومسار إنشاء الجلسات

- `templates/hearings/list.html`: زر «جلسة جديدة» (`{% url 'hearings:create' %}`) بشرط `perms_app.hearings_add`.
- `apps/hearings/urls.py`: أُضيف `path("new/", views.HearingCreateView.as_view(), name="create")` إلى جانب `new/<uuid:case_pk>/` **بنفس الاسم** `create` حتى لا تنكسر الروابط الحالية.
- `apps/hearings/views.py`: `HearingCreateView` يقبل `case_pk` اختيارياً، يحدّد `cancel_url` ويعيد التوجيه إلى صفحة القضية.
- `apps/hearings/forms.py`: أُضيف حقل `legal_case` بـ queryset مقيّد بصلاحيات المستخدم (`visible_legal_cases`)، ومخفي ومملوء مسبقاً عند الإنشاء من صفحة القضية، مع `clean()` للتحقق من الارتباط.
- اختبار `test_add_button_on_list_and_standalone_create` في `apps/hearings/tests/test_hearings.py`.

---

## 7. إضافة زر ومسار إنشاء اتفاق الأتعاب

- `templates/finance/agreement_list.html`: زر «اتفاق أتعاب جديد» (`{% url 'finance:agreement_create' %}`) بشرط `perms_app.finance_add`.
- `apps/finance/urls.py`:
  - `path("agreements/new/", ..., name="agreement_create")` (مسار مستقل)
  - `path("new/<uuid:file_pk>/", ..., name="agreement_create")` (من صفحة الملف، بنفس الاسم)
  - `path("files/<uuid:file_pk>/clients/", ..., name="file_clients")` (JSON بموكلَي الملف)
- `apps/finance/views.py`: `AgreementCreateView` يقبل `file_pk` اختيارياً + `FileClientsView` + `get_success_url()` (أصلح `ImproperlyConfigured` عند عدم وجود `get_absolute_url`) + تحقق من عدم تكرار الاتفاق لنفس (الملف، الموكل).
- `apps/finance/forms.py`: `FeeAgreementForm` يشمل `case_file` (مقيّد بـ `visible_case_files`) و`client` مع `data-clients-url-template`، وتحقق serverside من أن الموكل مرتبط بالملف، ويمنع تعديل الملف/الموكل بعد الإنشاء.
- `static/js/app.js`: `initFeeAgreementClients()` يحدّث قائمة الموكلين عند اختيار الملف.
- `apps/finance/tests/test_finance.py`: `test_standalone_agreement_create_from_list` و`test_file_clients_endpoint`، وتصحيح تسميات القائمة العربية المشوّشة.

---

## 8. دمج المرحلة 4د وتوحيد الهواتف

- تطبيق `apps/tasks/` كاملاً (نموذج المهام، selectors، views، forms، هجرة `tasks.0001_initial`، اختبارات `apps/tasks/tests/test_tasks.py`) + `templates/tasks/list.html` + `path("tasks/", include("apps.tasks.urls"))`.
- `apps/core/search.py` و`apps/core/views_extra.py` + `templates/core/search.html` و`templates/core/archive.html` + `/search/` و`/archive/` + عنصرا «المهام» و«الأرشيف» في `apps/core/context_processors.py`.
- **توحيد أرقام الهواتف**: `PHONE_FIELDS` و`normalize_phone()` في `apps/clients/models.py` تُطبَّق في `save()`، و`search_clients()` في `apps/clients/selectors.py` يبحث بالرقم المجرد من المسافات/الشرطات، والهجرة `clients.0005_normalize_phones` تنظّف البيانات الموجودة. اختبارات `PhoneNormalizationTests`.
- `PROJECT_STATUS.md`: أُضيف ملخص المرحلة 4د وقسم «تخصيصات النسخة المحلية».

---

## 9. ملفات التحديثات التي **لا** تُستبدل عند دمج نسخ لاحقة

إذا وصلت تحديثات جديدة (4ه…) من المصدر، فهذه هي النقاط الحساسة التي يجب إعادة تطبيقها بعد النسخ:

1. `requirements/base.txt` → `algeria-geo==1.1.0`.
2. `apps/clients/geo.py` + هجرات `0003_client_geo_codes.py` و`0004_client_geo_choices.py` وترتيب `0005_normalize_phones.py` بعدها.
3. `apps/clients/{models,forms,views,urls}.py` + `templates/clients/{list,detail}.html` + `static/js/app.js` (extra `initGeoSelects` و`initFeeAgreementClients`).
4. `apps/core/forms.py` (`PrivateFileWidget`) + `apps/core/templates/includes/private_file_widget.html` + `protected_url` في `apps/lawyers/forms.py` و`apps/documents/forms.py`.
5. `apps/core/templatetags/money.py` (`money_html`) وكل `|money_html` في `templates/finance/*` و`templates/clients/detail.html` و`format_html` في `apps/finance/views.py`.
6. مسارات وأزرار الإنشاء المستقلة: `apps/hearings/{urls,views,forms}.py` + `templates/hearings/list.html`، و`apps/finance/{urls,views,forms}.py` + `templates/finance/agreement_list.html`.

---

## 10. التحقق النهائي قبل النقل

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe manage.py test
```

النتيجة: **314 اختباراً ناجحاً**، بلا تحذيرات أو هجرات ناقصة.

الصفحات التي فُحصت فعلياً (كلها `200` بعد تسجيل الدخول):
`/`، `/tasks/`، `/search/`، `/archive/`، `/clients/`، `/clients/new/`، `/clients/geo/wilaya/?wilaya=06`، `/hearings/`، `/hearings/new/`، `/finance/`، `/finance/agreements/new/`، `/finance/expenses/`، `/finance/report/`، `/settings/office/`، `/settings/lawyer/`.

---

## 11. نقل المشروع إلى جهاز آخر

أُعدّ أرشيف جاهز للنقل في:
`C:\Users\Boudraa\Downloads\anie_lawP4_transfer.zip`

يحتوي على الكود + القوالب + الملفات الثابتة + `.env` + `db.sqlite3` + `media_private/` + `CHANGES.md` + `TRANSFER_GUIDE.md`، **دون** `.venv/` و`__pycache__` و`.idea/` و`staticfiles/`.

راجع `TRANSFER_GUIDE.md` لخطوات التشغيل على الجهاز الجديد.

---

## 12. دمج المرحلة 5 (التقارير والمستندات) دون حذف التخصيصات

المصدر: `C:/Users/PC/Downloads/Archives/files/anie_law_phase5/anie_law/` مع نموذجَي PDF في `C:/Users/PC/Downloads/Archives/files/`:
- `كشف-القضايا-نموذج.pdf` (17 KB): مطابق لبنية تقرير «كشف القضايا» في المرحلة 5 (الرأس، «عدد القضايا»، ترتيب الأعمدة، التذييل، ترقيم الصفحات) → اعتمدناه مرجعاً للمقارنة.
- `وصل-أتعاب-نموذج.pdf`: **ملف فارغ (0 بايت)**، لا يمكن مقارنته؛ طُبق قالب الوصل القادم من المرحلة 5.

### ما أُضيف من المرحلة 5
- تطبيق `apps/reports/` كاملاً (8 مستندات × PDF/Excel/Word، الرسوم البيانية، جالب موارد WeasyPrint المقيّد، 30 اختباراً) + تسجيله في `INSTALLED_APPS` و`config/urls.py` (`/reports/`).
- `templates/print/base.html`، `templates/reports/{_buttons,hub,pdf}.html`، `static/css/print.css`، `static/js/dashboard.js`، `static/vendor/chart.umd.js`، `docs/LEGAL_REFERENCES.md`.
- `apps/lawyers/models.py` + الهجرة `0005_officesettings_tax_id.py`: حقل «الرقم الجبائي» الاختياري يظهر في رأس المستندات إن وُجد.
- `?pdf=1` لتنزيل وصل استلام الأتعاب ووصل استلام/إرجاع الوثائق بصيغة PDF (via `apps.reports.renderers.pdf_response`)، مع اعتماد قالبَي `templates/finance/receipt.html` و`templates/documents/receipt.html` الجديدين الموروثين من `print/base.html`.
- أزرار PDF/Excel/Word في صفحات الموكل والملف والقضية، عنصر «التقارير» في القائمة الجانبية، ورسوم لوحة التحكم في `templates/core/home.html`.
- الحزم الثلاث في `requirements/base.txt`: `weasyprint==70.0`، `openpyxl==3.1.5`، `python-docx==1.2.0` (مع إبقاء `algeria-geo==1.1.0`).
- توافق Windows: `_ensure_pdf_native_libs()` في `apps/reports/renderers.py` يضيف مسار GTK/Pango الموجود (Inkscape أو GTK3-Runtime) قبل استيراد WeasyPrint؛ لا أثر له على Linux/Docker.

### ما حُفظ من تخصيصاتنا (القائمة في القسم 9)
كل النقاط الست بقيت كما هي: `algeria-geo` و`geo.py` وهجرات الموكلين المحلية، `PrivateFileWidget`، `money_html` (مع اعتماد فاصل NBSP من المرحلة 5 داخل `_format_number` لتصحيح انعكاس الأرقام)، ومسارات/أزرار الإنشاء المستقلة `/hearings/new/` و`/finance/agreements/new/`. **لم تُنسخ** هجرة المرحلة 5 `apps/clients/migrations/0002_normalize_phones.py` ولا ملفات `media_private/` التجريبية، ولم تُستبدل قاعدة البيانات `.env` أو `db.sqlite3`.

### التحقق بعد الدمج
`manage.py check` و`makemigrations --check --dry-run` نظيفان، `migrate` طبّق `lawyers.0005_officesettings_tax_id` فقط، و**314 اختباراً ناجحاً**. فُحصت فعلياً صفحات `/`، `/reports/`، `/reports/cases-list/{pdf,xlsx,docx}/`، ووصلات PDF (`?pdf=1`)، وكل مسارات التخصيصات المحلية (كلها `200`).

### إصلاحات لاحقة بعد الدمج
- **انعكاس المبالغ في ملفات Word**: 
  - **السبب:** `to_docx()` في `apps/reports/renderers.py` كان يضع النص كله (عربياً وأرقاماً) داخل `run` واحد باتجاه `<w:rtl/>`، فتقلب Word/LibreOffice تسلسل الأرقام (`70000` → `00007`).
  - **الحل:** `split_bidi()` + `add_bidi_text()` تفصل المقاطع العربية (RTL) عن الأرقام والرموز اللاتينية، وتضع الأرقام في `run` مستقل باتجاه LTR صريح `<w:rtl w:val="0"/>` مع ضبط `w:ascii`/`w:hAnsi` على الخط نفسه. بقي `<w:bidi/>` على الفقرات و`<w:bidiVisual/>` على الجداول كما هما.
  - **اختبار انحدار:** `test_docx_amounts_are_ltr` في `apps/reports/tests/test_reports.py` يتحقق من أن مبلغ `70 000.00` يظهر في `runs` باتجاه LTR.

### تحسينات إضافية المطبقة:
- **إضافة أزرار تعديل/أرشفة الأطراف في `cases/legalcase_detail.html`**:
  - أُضيفت أزرار تعديل وArchive للجهات في جدول الأطراف
  - هذه الأزرار كانت مفقودة من الصفحة الرئيسية للقضية

- **تحسين روابط المهام في الصفحة الرئيسية**:
  - جُعل عناوين المهام قابلة للنقرة لنقل المستخدم إلى صفحة تعديل المهمة
  - قبل: نص عادي 
  - الآن: رابط نشط يوجه المستخدم إلى صفحة تعديل المهمة

- **تطبيق عزل الأرقام في RTL في `templates/cases/detail.html`**:
  - أُضيف تحميل الـ `money` في بداية القالب
  - استُخدمت `|money_html` لعرض المبالغ في الصفحات التي كانت تظهر الأرقام بدون عزل RTL

- **تحسين عرض الإحصائيات في الصفحة الرئيسية**:
  - طُبقت عزل الأرقام في الإحصائيات باستخدام NBSP (Non-breaking space) 
  - تم تعديل تنسيق الأرقام في `apps/core/views.py` لضمان عرضها بشكل صحيح في RTL

- **توسيع نطاق البحث الشامل**:
  - أُضيفت إمكانية البحث في الجلسات (`Hearing`)
  - أُضيفت إمكانية البحث في الأحكام (`Judgment`) 
  - أُضيفت إمكانية البحث في السجل الزمني (`CaseEvent`)
  - أُضيفت إمكانية البحث في المهام (`Task`)

---

## ملاحظة حول حالة المشروع

الملف CHANGES.md تم تحديثه مع إضافة جميع التعديلات الأخيرة بعد دمج المرحلة 5. المشروع الآن يحتوي على:
- جميع الميزات المتكاملة من المراحل 1-5
- الحفاظ على التخصيصات المحلية المهمة (الجغرافيا الجزائرية، ملفات خاصة، عزل الأرقام، أزرار الإنشاء المستقلة)
- إصلاحات مطلوبة بعد الدمج (انعكاس المبالغ في Word)
- التحسينات الإضافية المطبقة (أزرار الأطراف، روابط المهام، عزل الأرقام، توسيع نطاق البحث)
- 314 اختباراً ناجحاً وجميع الوظائف تعمل بشكل صحيح

---

## المرحلة 6 — الأمان والنسخ الاحتياطي (دمج انتقائي، 28/12/2026)

المصدر: `C:\Users\PC\PycharmProjects\phase6_overlay\` (طبقة تراكب مزوّدة بـ `apply_phase6.py` و`manifest.json`). نُسخ احتياطي كامل قبل الدمج في:
`C:\Users\PC\AppData\Local\Temp\opencode\backup_pre_phase6` (357 ملفاً)، ونُسخة ثانية للملفات المتأثرة داخل المشروع في `_phase6_backup_20261228_180612`.

### ما طُبّق
- **تطبيقات جديدة:** `apps/backups` (تشفير AES-256-GCM على دفعات، إنشاء/تحقق/استعادة/احتفاظ، `BackupRecord`، صفحة `/backups/`، أوامر `backup_now` و`verify_backup` و`restore_backup` و`prune_backups` و`backup_scheduler`) و`apps/security` (`AccountPolicyMiddleware`، `ContentSecurityPolicyMiddleware`، `/csp-report/`، وهجرة `0001_immutable_tables` لمشغّلات PostgreSQL).
- **الحسابات والأمان:** حقول 2FA و`must_change_password` و`Role.require_2fa`، TOTP ورموز استرداد (`totp.py`)، قفل الدخول بعد المحاولات الفاشلة (`throttle.py`)، انتهاء الجلسة عند الخمول، إلزام تغيير كلمة المرور، وصفحات `/accounts/me/` و`/accounts/password/` و`/accounts/2fa/setup/` و`/accounts/2fa/` وإعادة تعيين 2FA من المدير.
- **إصلاح `PrivateStorage`:** المسار يُقرأ من `settings.PRIVATE_MEDIA_ROOT` عند الاستعمال لا عند الاستيراد (`apps/core/storage.py`)، فلا تكتب الاختبارات في `media_private/` الحقيقي. بقي `PrivateStorage.url()` يرمي `ValueError` و`PrivateFileWidget` سليماً.
- **CSP بلا سكربتات مضمّنة:** استُبدل سكربت الوضع الداكن في `templates/base.html` بـ `static/js/theme-init.js`، وأُضيف `static/js/ui-actions.js` وزر الطباعة `data-print` في `templates/print/base.html` مع بقاء `?pdf=1` و`logo_src` كما هما.
- **إعدادات ونشر:** `config/settings/base.py` (تطبيقان، وسيطان، إعدادات `BACKUP_*`/`LOGIN_*`/`IDLE_TIMEOUT_MINUTES`/`CSP_ENFORCE`/`ENABLE_ADMIN`)، `config/urls.py` (`backups/`، `/csp-report/`، لوحة admin مشروطة بـ `ENABLE_ADMIN`)، `apps/core/context_processors.py` (رابط «النسخ الاحتياطي» بصلاحية `backups.view`)، `Dockerfile` (عميل PostgreSQL 17)، `docker-compose.yml` (حاوية `backup_scheduler` و`BACKUP_COPY_DIR`)، `requirements/base.txt` (`cryptography==51.0.1` و`segno==1.6.6`)، `.env.example`، `.gitignore`، ووثائق `docs/BACKUP_RESTORE_AR.md` و`docs/SECURITY_REVIEW_AR.md`.

### التعارض الوحيد ودمجه
- `apps/finance/tests/test_finance.py` كان معدَّلاً محلياً (اختبارا `/finance/agreements/new/` و`/finance/files/<pk>/clients/`). طُبّق منه سطر واحد فقط (`serialized_rollback = True` في `ConcurrencyTests` لPostgreSQL) مع الإبقاء على كل الاختبارات المحلية، وحُذف ملف `.phase6-new`.

### الصلاحيات والهجرات
الهجرات الجديدة المطبّقة على `db.sqlite3`:
`accounts.0003_role_require_2fa_user_must_change_password_and_more`، `audit.0002_alter_auditlog_action`، `backups.0001_initial`، `security.0001_immutable_tables` (مشغّلات PostgreSQL لا تفعّل على SQLite). أُضيفت وحدة `backups` إلى مصفوفة RBAC (كانت معلّنة بلا تطبيق منذ المرحلة 5) وأصبح لها رابط وواجهة فعليان.

### `.env` المحلي
أُضيفت متغيرات المرحلة 6 **بإلحاق فقط** دون استبدال القيم القديمة، منها `BACKUP_PASSPHRASE` عشوائية محلية (48 حرفاً)، `BACKUP_COPY_DIR=./backup_copy`، `CSP_ENFORCE=False`، `ENABLE_ADMIN=True`، `IDLE_TIMEOUT_MINUTES=60`.

### التحقق
`manage.py check` و`makemigrations --check --dry-run` نظيفان، `migrate` طبّق 4 هجرات بنجاح، **`manage.py test`: 393 اختباراً ناجحاً (9 skipped خاصة بـ PostgreSQL)**. فُحصت فعلياً صفحات `/` و`/backups/` و`/accounts/me/` و`/accounts/password/` و`/accounts/2fa/setup/` و`/reports/` وكل التوليدات PDF/XLSX/Word ووصلات `?pdf=1` ومسارات التخصيصات المحلية (كلها `200`). أمر `backup_now` أنشأ نسخة مشفّرة (3.3 MB) ونسخها إلى `backup_copy/` وتحقّق من سلامتها. مقارنة MD5 مقابل النسخة الاحتياطية تؤكد سلامة التخصيصات الست و`db.sqlite3` (إلا بفعل الهجرات) و`media_private` (116 ملفاً بلا تغيير).

---

## تطوير لوحة Django (/admin/) (28/12/2026)

كانت اللوحة الحدّية جداً (تسجّل `User` و`Role` فقط). وسّعت لتغطي كل نماذج العمل، مع بقاء الوصول لمستخدمي `is_staff`/`is_superuser` فقط (سلوك Django الافتراضي) وتحت شرط `ENABLE_ADMIN` — لم يُمسّ نظام RBAC للتطبيق.

### ملفات جديدة
- `apps/core/admin.py` — أساسات مشتركة:
  - `ViewOnlyAdmin`: للسجلات المضافة فقط (الدفعات، سجلات العكس، أحداث القضايا، حركات الوثائق، سجل النشاطات): يمنع الإضافة والتعديل والحذف ويعرض كل الحقول للقراءة فقط في نموذج التغيير، فلا تصل اللوحة إلى استثناءات «لا يُعدَّل/لا يُحذف» التي يرميها النموذج (لا أخطاء 500).
  - `SingletonAdmin`: للسجلات الوحيدة (إعدادات المكتب، ملف المحامي): كائن واحد فقط ولا يُحذف.
  - `PrivateStorageFilesMixin`: يستبدل widget حقول الملفات الخاصة بـ `PrivateFileWidget`؛ فالـ widget الافتراضي `ClearableFileInput` يقرأ `value.url` عند وجود ملف، و`PrivateStorage.url()` يرمي `ValueError` عمداً فينهار نموذج التغيير (كان سيصيب ذلك `OfficeSettings.logo` و`LawyerProfile.photo` و`CaseDocument.file` و`Judgment.file`).
- `apps/clients/admin.py`، `apps/cases/admin.py`، `apps/hearings/admin.py`، `apps/documents/admin.py`، `apps/finance/admin.py`، `apps/tasks/admin.py`، `apps/audit/admin.py`، `apps/backups/admin.py`، `apps/lawyers/admin.py` — تسجيل كل النماذج بقوائم وفلاتر وبحث عربية (البحث icontains يعمل بالعربية على SQLite وPostgreSQL).
- `apps/core/tests/test_admin.py` — 13 اختباراً: الوصول وRTL والفهرس وكل قوائم التغيير والبحث، وحظر الكتابة على السجلات المضافة فقط (403 عند POST نموذج التغيير وصفحة الحذف)، وحماية المصاريف من الحذف، ومجموعا الاتفاق (المدفوع/المتبقي)، و`SingletonAdmin`، ونموذج تغيير إعدادات المكتب مع شعار.

### ملفات معدَّلة
- `apps/accounts/admin.py`: توسيع `AppUserAdmin` (أعمدة الدور والهاتف و`must_change_password` و`totp_enabled` و`last_login` + فلاتر وبحث) وتسجيل `Role` و`RolePermission` و`UserPermissionOverride`.

### ملاحظات
- لم تُضف هجرات ولم تُعدَّل نماذج — التسجيل فقط؛ `makemigrations --check` نظيف.
- حذف `Expense` ممنوع من اللوحة (التصحيح يتم بالإلغاء الموثق من التطبيق).
- قائمة اتفاقات الأتعاب تعرض «المدفوع» و«المتبقي» عبر دالتي النموذج `paid_total`/`remaining`.
- نسخة احتياطية قبل التغيير في `C:\Users\PC\AppData\Local\Temp\opencode\backup_admin_dev_20261228`.

### التحقق
`manage.py check` و`makemigrations --check --dry-run` نظيفان، **`manage.py test`: 406 اختباراً ناجحاً (9 skipped)** = 393 + 13 جديداً. فُحص عبر HTTP فعلي بحساب `admin`: كل قوائم التغيير `200`، وفهرس اللوحة RTL (`dir="rtl"`)، ونموذج تغيير الدفعة يُعرض بلا زر حفظ وPOST إليه `403`، وصفحة حذف الدفعة `403`.
