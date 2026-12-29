# دليل المشروع — `anie_lawP4` (مكوناته ومميزاته)

> **منهج التوثيق:** كل رقم وكل ميزة في هذا الملف **قُرئت من الكود المصدري أو نُفّذت فعلياً** أثناء التدقيق بتاريخ 29/12/2026، لا نقلٍ عن الوثائق. الفروقات التي اكتُشفت بين الوثائق السابقة والواقع مثبتة في القسم (16).
>
> نظام إدارة مكتب محاماة جزائري: واجهة عربية بالكامل (RTL)، Django 6.1.4، صلاحيات RBAC، سجل تدقيق للإضافة فقط، نسخ احتياطي مشفَّر، تقارير بثلاث صيغ.

---

## 1. بطاقة الهوية وبيئة التشغيل (موثَّقة بالتنفيذ)

| العنصر | القيمة المثبَتة |
|---|---|
| مسار المشروع | `C:\Users\PC\PycharmProjects\anie_lawP4` |
| Python | **3.15.3** داخل `.venv\` (نُفّذ `python --version`) |
| Django | **6.1.4** (نُفّذ `django.get_version()`) |
| قاعدة بيانات التطوير | SQLite عبر `db.sqlite3` (`DATABASE_URL` من `.env`) — تحتوي بيانات تجريبية (الأعداد في القسم 11) |
| قاعدة البيانات المدعومة إنتاجياً | PostgreSQL عبر `psycopg[binary]==3.3.10` (مشغّلات حماية في `apps/security`) |
| إعدادات التطوير الافتراضية | `config.settings.dev` (يُضبط في `manage.py`) |
| مستودع Git | **لا يوجد** (تحقق: لا مجلد `.git`؛ يوجد `.gitignore` فقط) |
| اللغة / المنطقة الزمنية | `ar` / `Africa/Algiers` (`config/settings/base.py`) |
| نتيجة الاختبارات | **406 اختباراً — OK (skipped=9)** (نُفّذ `manage.py test` فعلياً) |
| `manage.py check` | «System check identified no issues (0 silenced)» (نُفّذ فعلياً) |
| `makemigrations --check --dry-run` | «No changes detected» (نُفّذ فعلياً) |

### الحزم (`requirements/`)
- `base.txt` (11 حزمة): `Django==6.1.4`، `psycopg[binary]==3.3.10`، `django-environ==0.14.0`، `whitenoise==6.12.0`، `Pillow==13.0.0`، `algeria-geo==1.1.0`، `weasyprint==70.0`، `openpyxl==3.1.5`، `python-docx==1.2.0`، `cryptography==51.0.1`، `segno==1.6.6`
- `dev.txt`: `-r base.txt` فقط
- `prod.txt`: `-r base.txt` + `gunicorn==27.0.1`
- **لا يوجد** celery أو redis أو djangorestframework أو channels أو haystack/elasticsearch (تحقق بالبحث في كل `apps/`).

---

## 2. هيكل المشروع (المجلدات والجذور)

```
anie_lawP4/
├── manage.py                  ← الإعداد الافتراضي config.settings.dev
├── .env                      ← محلي (SQLite، DEBUG=True) — لا يُستبدل
├── .env.example              ← قالب القيم (بما فيها متغيرات المرحلة 6)
├── .gitignore
├── db.sqlite3                ← بيانات تجريبية (موجودة، لا تُحذف)
├── CHANGES.md / PROJECT_STATUS.md / TRANSFER_GUIDE.md / CLAUDE.md
├── config/
│   ├── settings/{base,dev,prod}.py
│   ├── urls.py / wsgi.py / asgi.py
├── apps/                     ← 13 تطبيق Django (القسم 6)
├── templates/                ← 40 قالب HTML (موزعة على 16 مجلداً فرعياً + base/403 في الجذر)
├── static/                   ← 18 ملفاً: css(2) fonts(6) js(4) vendor(6)
├── docs/                     ← 4 وثائق عربية (القسم 14)
├── deploy/nginx.conf
├── Dockerfile / docker-compose.yml
├── media_private/            ← 116 ملفاً خاصاً (documents/judgments/office)
├── backups/                  ← نسخة .anbk واحدة مشفّرة (3,301,723 بايت)
├── backup_copy/              ← النسخة الثانية المطابقة
└── _phase6_backup_20261228_180612/  ← نسخة ملفات قبل دمج المرحلة 6
```

---

## 3. الإعدادات (`config/settings/`)

### `base.py` (المشترك) — قيم موثَّقة القراءة
- `INSTALLED_APPS`: تطبيقات Django الست + **13 تطبيقاً**: `core, accounts, audit, lawyers, clients, cases, hearings, documents, finance, tasks, reports, backups, security`
- ترتيب `MIDDLEWARE` (بالفعل): SecurityMiddleware → **CSPMiddleware** → WhiteNoise → Sessions → Locale → Common → CSRF → Auth → Messages → **AccountPolicyMiddleware** → XFrameOptions
- `ATOMIC_REQUESTS = True`، `DEFAULT_AUTO_FIELD = BigAutoField`
- مدقِّق كلمات المرور: الحد الأدنى **10** محارف + منع الشائعة + منع الرقمية + التشابه مع المستخدم
- الجلسة: عمرها 8 ساعات (`SESSION_COOKIE_AGE`)، تنتهي عند إغلاق المتصفح، `HTTPONLY`
- `PRIVATE_MEDIA_ROOT` = `media_private/` (يُقرأ عند الاستعمال فيحترم `override_settings`)
- متغيرات البيئة المتحكَّمة: `BACKUP_DIR, BACKUP_COPY_DIR, BACKUP_PASSPHRASE, BACKUP_KEEP_DAYS=30, BACKUP_MIN_KEEP=5, LOGIN_MAX_FAILURES=5, LOGIN_LOCK_MINUTES=15, IDLE_TIMEOUT_MINUTES=60, CSP_ENFORCE=False, ENABLE_ADMIN=True, TRUST_PROXY_HEADERS`
- `LOCALE_PATHS` يشير إلى `locale/` (**المجلد غير موجود فعلياً** — Django يتجاوزه بلا خطأ؛ انظر القسم 16)

### `dev.py`
`DEBUG=True`، يستبدل تخزين الملفات الثابتة بـ `StaticFilesStorage`، **يحذف WhiteNoise من الـ middleware**، `MD5PasswordHasher` لتسريع الاختبارات فقط.

### `prod.py`
`DEBUG=False`، `USE_HTTPS=True` افتراضياً → كوكيز آمنة + `SECURE_SSL_REDIRECT`، `SECURE_HSTS_SECONDS=0` افتراضياً (قابل للرفع)، `SECURE_CONTENT_TYPE_NOSNIFF`، `SECURE_REFERRER_POLICY=same-origin`، `X_FRAME_OPTIONS=DENY`، `SECURE_PROXY_SSL_HEADER`.

### `config/urls.py`
يضمّم مسارات التطبيقات الـ 13، ويُدخل `/admin/` **فقط إذا `ENABLE_ADMIN=True`**.

---

## 4. نظام الصلاحيات RBAC (`apps/core/rbac.py` + `apps/accounts/`)

- **12 وحدة** صلاحيات: `users, settings, clients, cases, hearings, documents, finance, expenses, tasks, reports, audit, backups`
- **6 إجراءات** لكل وحدة: `view, add, change, delete, print, export` → المجموع الكوداتي في النظام **74** (12×6) + **2 صلاحية خاصة**: `cases.confidential` (الاطلاع على الملفات السرية) و`finance.overpay` (السماح بدفعة تتجاوز المتبقي).
- النماذج: `Role` (بأعلام `is_system, is_full_access, scope_assigned_only, require_2fa`)، `RolePermission` (ربط فريد role+codename)، `User` (AbstractUser بمفتاح **UUID** + `role, phone, must_change_password, totp_secret, totp_enabled, totp_last_step, recovery_codes`)، `UserPermissionOverride` (استثناء فردي: منح/منع).
- **7 أدوار تُزرع بهجرة** `accounts/0002_seed_roles` من `role_defaults.py`: مدير المكتب (كل الصلاحيات)، المحامي الرئيسي، محامٍ متعاون (مقيّد بالمسند إليه)، مساعد محامٍ (مقيّد)، سكرتير المكتب، مسؤول المحاسبة والتسيير، مستخدم مخصص. (قاعدة البيانات الحالية فعلياً: **7 أدوار و103 سجلات دور-صلاحية و8 مستخدمين** — عُدّت بالتنفيذ.)
- الصلاحيات الفعلية = صلاحيات الدور + استثناءات المستخدم (`User.get_app_perms()` مع كاش)، ودور «كل الصلاحيات» يعيد `all_codenames()`.
- فحص الصلاحية في كل view عبر `AppPermissionRequiredMixin` (`apps/core/mixins.py`): غير المسجَّل → تحويل للدخول، المسجَّل بلا صلاحية → 403.
- حماية «آخر مدير فعّال»: `services.would_remove_last_admin` تمنع تعطيل/إزالة صلاحيات آخر مستخدم بكل الصلاحيات (تُستدعى في `UserUpdateView` و`UserToggleActiveView`).
- مصفوفة صلاحيات للوحة: `build_matrix()` تُعرض في `accounts/permissions.html` للمستخدمين والأدوار.

---

## 5. سجل التدقيق (`apps/audit/`)

- `AuditLog` **للاضافة فقط**: `AppendOnlyQuerySet` يرمي استثناء عند update/delete، والنموذج نفسه يرمي `AuditError` عند الحفظ غير الأولي أو الحذف.
- **19 قيمة عملية** في `Action`: create, update, archive, restore, login, logout, login_failed, permissions, password_reset, print, export, backup, backup_restore, lockout, password_change, twofa_enable, twofa_disable, twofa_failed, twofa_reset (عُدّت من الكود).
- `signals.py`: يسجّل login/logout/login_failed تلقائياً عبر إشارات Django.
- `services.py`: `record()` (يسجل المستخدم/الموديل/الكائن/التغييرات/IP)، `form_changes()` (يستخرج القديم→الجديد **متجاوزاً حقول كلمات المرور**)، `client_ip()` (تحترم `TRUST_PROXY_HEADERS` لقراءة `X-Real-IP` خلف Nginx).
- عرض: `/audit/` بصلاحية `audit.view`، ترقيم 50/صفحة، فلترة بالفعل وبحث باسم المستخدم/الكائن.
- **قاعدة PostgreSQL** (`security/0001_immutable_tables`): مشغّل `anie_block_mutation` يمنع UPDATE/DELETE عبر SQL مباشرة على: `audit_auditlog, finance_payment, finance_paymentreversal, cases_caseevent, documents_documentmovement` (لا يُفعَّل على SQLite).

---

## 6. المكونات: التطبيقات الـ13

### 6.1 `apps/core` — الأساسيات المشتركة
| المكوّن | الوظيفة الموثَّقة |
|---|---|
| `models.py` | `BaseModel` (مجرد: UUID pk، created_at/updated_at، created_by، is_archived)، `LookupBase` (اسم فريد + تفعيل + ترتيب)، `SequenceCounter` (عدّاد تسلسلي آمن بـ `select_for_update`، فريد على (name, year)) |
| `storage.py` | `PrivateStorage`: بلا `base_url`، و`url()` **يرمي `ValueError` عمداً**؛ المسار من الإعدادات عند كل استعمال |
| `forms.py` | `PrivateFileWidget` (يعرض اسم الملف + رابط التحميل المحمي دون استدعاء url())، `BootstrapFormMixin` (أصناف Bootstrap + `DateInput` بنوع date + استبدال widgets الملفات الخاصة تلقائياً)، `StyledModelForm` |
| `search.py` | بحث شامل: تطبيع عربي (أ/إ/آ→ا، ة→ه، ئ/ى→ي، ؤ→و، إزالة تشكيل وتطويل) + لاتيني (إزالة اللكنات) عبر `iregex`، يبحث في موكلين/ملفات/قضايا/أطراف/وثائق/وصلات/إيصالات/دفعات/مصاريف **بحسب صلاحيات المستخدم**، وكلمة رقمية تُطابق الهواتف المجردة |
| `uploads.py` | فحص المرفوعات: امتداد مسموح (PDF/JPG/PNG) + حجم ≤ 10MB + **توقيع فعلي للملف** (مطابقة بايتات البداية) |
| `arabic_numbers.py` | تفقيط المبالغ بالعربية (دينار جزائري/سنتيم) بصيغ المعدود (مفرد/مثنى/جمع/منصوب) |
| `templatetags/money.py` | `money` («1 234.50 د.ج» بفاصل **NBSP**)، `money_html` (`<span dir="ltr">` لعزل الأرقام في RTL)، `words` (تفقيط) |
| `context_processors.py` | `office()`: بيانات المكتب + **القائمة الجانبية تُبنى حسب الصلاحيات** (الرئيسية، الموكلون، الملفات والقضايا، الجلسات، الوثائق، المهام، الأرشيف، الأتعاب، المصاريف، التقارير، النسخ الاحتياطي، سجل النشاطات، الإعدادات) |
| `views.py` | لوحة تحكم `/` بإحصاءات محصورة بالصلاحيات + تنبيهات + رسوم، مركز إعدادات `/settings/`، **جداول مرجعية عامة** `/settings/lookups/<key>/` (قائمة/نموذج/تفعيل) |
| `views_extra.py` | `/search/` و`/archive/` (أرشيف موكلين/ملفات/قضايا/وثائق/مهام مع بحث) |
| `lookups.py` | 7 جداول مرجعية مسجَّلة: محاكم، أنواع قضايا، مراحل قضايا، أنواع وثائق، طرق دفع، أنواع مصاريف، أنواع جلسات |
| `admin.py` | `ViewOnlyAdmin` (للسجلات المضافة فقط)، `SingletonAdmin` (سجل وحيد)، `PrivateStorageFilesMixin` |
| `testing.py` | مصانع كائنات للاختبارات |
| الاختبارات | test_admin 13، test_arabic_numbers 9، test_search_archive 26، test_settings 4، test_smoke 6، test_private_storage 1 |

### 6.2 `apps/accounts` — الهوية والصلاحيات والدخول
- النماذج: انظر القسم 4.
- المسارات (من `urls.py`): `/accounts/login|logout|me|password|2fa|2fa/setup|2fa/disable|2fa/recovery` و`/settings/users/...` (قائمة، جديد، تعديل، تفعيل/تعطيل، كلمة مرور، صلاحيات، reset-2fa) و`/settings/roles/...` (قائمة، جديد، تعديل، صلاحيات).
- `LoginForm`: يفحص **قفل المحاولات** قبل التحقق (`throttle.is_locked`).
- `throttle.py`: قفل بعد `LOGIN_MAX_FAILURES=5` إخفاق لكل (مستخدم+عنوان) داخل نافذة `LOGIN_LOCK_MINUTES=15`، و`×4` لهذا المستخدم من عناوين شتّى، و`×8` لهذا العنوان — **يعتمد سجل التدقيق نفسه** (فيعمل عبر عمليات Gunicorn بلا حالة في الذاكرة)، مع تسجيل واقعة قفل مرة/دقيقة.
- `totp.py`: **تنفيذ TOTP من الصفر وفق RFC 6238** (HMAC-SHA1، خطوة 30 ثانية، 6 أرقام، نافذة ±1، **منع إعادة استعمال الرمز** عبر `totp_last_step`)، URI لمصادقة، QR عبر `segno`، 8 رموز استرداد تُخزَّن مجزّأة بـ HMAC-SHA256 (تُستهلك مرة واحدة).
- الدخول ثنائي الخطوة: لا يُسجَّل الدخول قبل نجاح TOTP/رمز الاسترداد (جلسة معلّقة بـ TTL 300 ثانية).
- `AccountPolicyMiddleware` (في `apps/security`): خروج عند الخمول (`IDLE_TIMEOUT_MINUTES=60`)، تحويل إلزامي لتغيير كلمة المرور (`must_change_password`)، وتحويل إلزام لإعداد 2FA للأدوار التي تتطلبه.
- `admin.py` (الملف المرفق — **مطابق تماماً لنسخة المشروع**): تسجيل User/Role/RolePermission/UserPermissionOverride بقوائم وفلاتر وبحث عربية + `site_header/title/index_title`.
- الاختبارات: test_auth 10، test_rbac 22، test_security (accounts) 31.

### 6.3 `apps/clients` — الموكلون
- `Client`: رقم فريد مولَّد `{client_prefix}-{seq:05d}`، نوع (ذكر/أنثى/مؤسسة)، بيانات شخص طبيعي (أسماء، ميلاد، أب/أم)، وثيقة هوية (بطاقة/رخصة/جواز)، **جغرافيا بالرموز**: `wilaya/daira/commune` بحقول choices من `algeria-geo`، عنوان، 4 حقول هاتف + بريد، بيانات مؤسسة (اسم، شكل قانوني، سجل تجاري، رقم جبائي، مقر، ممثل قانوني).
- `normalize_phone()` عند `save()` (يحذف مسافات/نقاط/شرطات/أقواس) + بحث بالأرقام المجردة في `search_clients`.
- `geo.py`: غلاف حول الحزمة (69 ولاية/538 دائرة/1541 بلدية — عُدّ بالتنفيذ؛ انظر القسم 16).
- `ClientForm`: ترتيب حقول منطقي، قوائم wilaya/daira/commune تتبع بعضها، **تحقق تقاطعي** (الدائرة تتبع الولاية، البلدية تتبع الدائرة)، `initGeoSelects` في JS يعبئ تابعياً عبر `/clients/geo/wilaya/` (JSON).
- عرض/بحث/أرشفة/استعادة + صفحة تفاصيل تربط الملفات والاتفاقات والوثائق.
- الاختبارات: test_clients 24.

### 6.4 `apps/cases` — الملفات والقضايا
- التسلسل: `CaseFile` (ملف: رقم `{file_prefix}-{year}-{seq:04d}`، حالة مفتوح/مغلق، موكلون M2M، محامي مسؤول + مساعد، `is_confidential`) ← `LegalCase` (قضية: جهة، رقم، نوع، مرحلة، موضوع، أول جلسة؛ فريد على (court, case_number) عندما يكون الرقم غير فارغ) ← `CaseParty` (طرف: طبيعة/صفة/موقوف/ربط بموكل/تاريخ توكيل؛ **الخصم لا يُربط بموكل ولا تاريخ توكيل**) ← `CaseEvent` (**سجل زمني للإضافة فقط**: يرمي `ImmutableError` عند تعديل/حذف) و`Judgment` (حكم: فهرس، تاريخ، تسليم، نسخة تنفيذية، منطوق، ملف خاص).
- الجداول المرجعية: `CaseType, CaseStage, Court` (6 أنواع جهات) — 9 أنواع قضايا و5 مراحل تُزرع بهجرة `cases/0002_seed_lookups`.
- `services.opponent_matches_client`: **تنبيه تضارب مصالح** عند إضافة خصم يطابق اسماً موكَّلاً.
- `register_judgment` يضيف تلقائياً حدث «صدور حكم» للسجل الزمني.
- `visible_case_files`: يحترم `cases.view` + «المسند إليه فقط» + إخفاء السري بلا `cases.confidential`.
- مسارات: قائمة/تفاصيل/جديد/تعديل/أرشفة للملف، وقضايا وأطراف وأحداث وأحكام (إنشاء/تعديل/أرشفة/تنزيل ملف حكم).
- الاختبارات: test_cases 34، test_events_judgments 10.

### 6.5 `apps/hearings` — الجلسات
- `Hearing`: قضية، جهة، تاريخ (+فهرس)، ساعة، قاعة، نوع (`HearingType`)، محامي مكلَّف، نتيجة، تأجيل + سبب + تاريخ القادم.
- `clean()`: التأجيل يلزمه تاريخ القادم، والقادم يجب أن يكون بعد الجلسة.
- `services.save_hearing`: عند التأجيل **ينشئ الجلسة القادمة تلقائياً** (مرة واحدة) ويضيف حدث «تأجيل» للسجل الزمني.
- `selectors.alerts`: تنبيهات محسوبة لحظياً من القاعدة (اليوم/غداً/أسبوع حسب `hearing_alert_days`/متأخرة/قضايا راكدة حسب `stale_case_days`).
- **تخصيص محلي**: مساران مستقلان للإنشاء `/hearings/new/` و`/hearings/new/<case_pk>/` بنفس الاسم `create` (حقل `legal_case` مقيَّد بالصلاحيات، ويُعبَّأ court/lawyer تلقائياً عند الاختيار من قضية).
- الاختبارات: test_hearings 19.

### 6.6 `apps/documents` — الوثائق وحركتها
- `CaseDocument`: ملف، موكل، اسم، نوع (`DocumentType`)، طبيعة (أصلية/نسخة)، **حالة تُحدَّث من خدمة الحركات فقط** (`editable=False`)، تاريخ استلام، مستلِم، إرجاع متوقع، ملف خاص.
- `DocumentMovement`: **سجل حركة للإضافة فقط** (يرمي عند تعديل/حذف)، أنواع: استلام من الموكل، تسليم للجهة، استرجاع من الجهة، إرجاع للموكل؛ أرقام وصلات فريدة `RD-{year}-{seq:04d}` / `RR-{year}-{seq:04d}`.
- `services.TRANSITIONS`: آلة حالات مغلقة (لدى المكتب → لدى الجهة → استرجاع → لدى المكتب → أُعيدت للموكل)، مع قفل `select_for_update` ومنع التواريخ المستقبلية والسابقة.
- `create_document` يسجل حركة استلام بوصل متسلسل في معاملة واحدة.
- الأرشفة ممنوعة إلا بعد الإرجاع للموكل. تنزيل الملف عبر `/documents/<pk>/file/` محمي بالصلاحية والنطاق.
- الوصل: `/documents/receipts/<pk>/` (طباعة متصفح) و`?pdf=1` (PDF مضمّن الشعار).
- الاختبارات: test_documents 33.

### 6.7 `apps/finance` — الأتعاب والدفعات والمصاريف
- `FeeAgreement`: ملف + موكل (فريد)، مبلغ متفق عليه (≥0 بقيد CHECK)، تاريخ اتفاق/توكيل/استحقاق، طريقة دفع. **المدفوع والمتبقي لا يُخزَّنان بل يُحسبان** (`with_totals` / `paid_total` / `remaining`).
- `Payment`: **لا تُعدَّل ولا تُحذف** (ترمي `FinanceImmutableError`)؛ الإلغاء عبر `PaymentReversal` (أيضاً إضافة فقط) بسبب إلزامي.
- `services.register_payment`: معاملة ذرية مع `select_for_update` على الاتفاق، منع تاريخ مستقبلي، **منع التجاوز للمتبقّي إلا بإذن** (`finance.overpay` + سبب إلزامي)، توليد وصل `{receipt_prefix}-{year}-{seq:04d}`.
- `update_agreement_amount_check`: لا يُخفَّض المتفق عليه تحت المحصَّل.
- `Expense`: مصروف بنوع (`ExpenseCategory`)، **الإلغاء بالتوسيم** (`voided_at/by/reason`) لا الحذف؛ `ExpenseAdmin` يمنع الحذف من اللوحة.
- `Receipt`: وصل فريد العدد + `printed_count` يزداد عند الطباعة.
- `selectors.summary`: محصَّل = دفعات غير ملغاة فقط؛ المتأخرات، حسب الشهر/الموكل/الملف.
- مسارات: اتفاقات (قائمة/تفاصيل/جديد مستقل `/finance/agreements/new/` وجديد من ملف `/finance/new/<file_pk>/` + JSON `/finance/files/<pk>/clients/`)، دفعات (تسجيل/عكس/وصل + `?pdf=1`)، مصاريف (قائمة/جديد/إلغاء)، تقرير مالي `/finance/report/`.
- الاختبارات: test_finance 52 (منها `ConcurrencyTests` بـ `serialized_rollback=True`).

### 6.8 `apps/tasks` — المهام
- `Task`: عنوان، وصف، ملف/موكل مرتبطان (اختياري)، مكلَّف، بداية/موعد نهائي (فهرس)، أولوية (4)، حالة (جديدة/قيد التنفيذ/مكتملة/ملغاة)، `completed_at`.
- آلة حالات في `views.ACTIONS`: start/done/cancel/reopen بمفاتيح مسموحة لكل إجراء؛ `is_overdue` **محسوبة لحظياً** لا مخزنة.
- `visible_tasks`: مهام المستخدم + مهام الملفات التي يراها + المكتب العام لغير المقيّد.
- الاختبارات: test_tasks 19.

### 6.9 `apps/lawyers` — إعدادات المكتب وملف المحامي
- `OfficeSettings` (SingletonModel): اسم، وصف، عنوان، هاتفان، بريد، **`tax_id`** (الرقم الجبائي — أضفته المرحلة 5)، شعار خاص، تذييل المستندات، بادئات الترقيم (موكل `M`، ملف `D`، إيصال `F`)، أيام تنبيه الجلسات (7)، أيام احتفاظ الوثائق (30)، أيام القضية الراكدة (30).
- `LawyerProfile` (SingletonModel): اسم ولقب، رقم وطني، جهة، مجلس قضاء، عنوان، هواتف، بريد، صورة خاصة، معلومات إضافية.
- فحص الصور: ≤ 2MB، JPEG/PNG/WEBP (`_check_image`).
- تقديم الصور بأمان: `/files/office-logo/` و`/files/lawyer-photo/` (لأي مستخدم مسجَّل، بـ `Cache-Control: private`).
- مسارات: `/settings/office/`، `/settings/lawyer/` (العرض قراءة فقط بلا `settings.change`).
- الاختبارات: test_office 8.

### 6.10 `apps/reports` — التقارير والمستندات (بلا نماذج، بلا هجرات)
- بنية موحدة: `Report/Section/fmt` (`data.py`)؛ `fmt` ينسّق `Decimal` بفاصل **NBSP**.
- **8 مواصفات في `registry.py`**: `client-card`، `case-file-card`، `case-tracking` (تتطلب pk)، `client-statement` (pk + `finance.view`)، `cases-list` (تصفية تاريخ/حالة/نوع/مرحلة/جهة)، `hearings-report` (تاريخ/محامي، يتطلب `hearings.view`)، `income-expense` (يتطلب `finance.view`)، `activity-report`.
- الصيغ: **PDF بصلاحية `<module>.print`، وXLSX/DOCX بـ `<module>.export`** (`allowed_formats`)؛ البيانات محصورة عبر selectors (404/403).
- `renderers.py`:
  - PDF عبر WeasyPrint مع **جالب موارد مقيّد** (`data:` + `http://local/static/` فقط، حجب الشبكة و`..`)، و`_ensure_pdf_native_libs()` على win32 يبحث عن `libgobject-2.0-0.dll` في GTK3-Runtime/Inkscape/GIMP.
  - XLSX عبر openpyxl (ورقة RTL، تنسيق Decimal/تواريخ، رأس أزرق).
  - DOCX عبر python-docx مع **تقسيم ثنائي الاتجاه**: `split_bidi` يفصل المقاطع العربية (runs بـ `<w:rtl/>`) عن الأرقام/اللاتينية (runs بـ **`<w:rtl w:val="0"/>` صريح**)، وكل فقرة `<w:bidi/>` وكل جدول `<w:bidiVisual/>`.
  - `pdf_response()` للوصلات (`?pdf=1`) بشعار data URI.
- `charts.py`: `dashboard_charts(user)` — قضايا شهرية/ حسب النوع/المرحلة، مداخيل شهرية، مصاريف شهرية، مدفوع مقابل متبقٍ (12 شهراً) — محصورة بالصلاحيات، تُعرض بـ Chart.js محلي (`static/vendor/chart.umd.js` + `static/js/dashboard.js` عبر `json_script`).
- كل تنزيل PDF يسجّل `Action.PRINT` وXLSX/DOCX يسجّل `Action.EXPORT`.
- الاختبارات: test_reports 31 (منها `test_docx_amounts_are_ltr`).

### 6.11 `apps/backups` — النسخ الاحتياطي المشفَّر
- `BackupRecord`: نوع (يدوية/مجدولة/قبل استعادة)، حالة (جارية/تمت/تم التحقق/فشلت/تالفة/محذوفة)، حالة النسخة الثانية، حجم، sha256، وقت تحقق، منشئ، ملاحظة، خطأ.
- `crypto.py`: **AES-256-GCM على دفعات (1MB)**، مفتاح scrypt (n=2¹⁵, r=8, p=1) من `BACKUP_PASSPHRASE`، رأس `ANIEBK01` + salt + prefix، كل دفعة موثَّقة بعدّادها وعلامة «الأخيرة» ضمن AAD → أي بتر/إعادة ترتيب/حذف يُكتشف؛ العبارة الخاطئة والعبث يعطيان نفس الخطأ عمداً.
- `service.py`:
  - `create_backup`: ملف `anie-YYYYMMDD-HHMMSS.anbk` = tar.gz مشفَّر يحوي `manifest.json` (بصمة sha256 لكل ملف + قائمة الهجرات المطبقة) + `db/` (pg_dump ‑Fc لـ PostgreSQL أو iterdump لـ SQLite) + `media/` (كل `media_private`)؛ كتابة ذرية (.partial → os.replace)؛ ثم **نسخة ثانية** إلى `BACKUP_COPY_DIR` مع تحقق بصمة.
  - `verify_backup/verify_record`: فك تشفير، فحص أسماء العناصر (`_safe_member` يمنع المطلق و`..`)، مطابقة البصمات، `PRAGMA integrity_check` لـ SQLite أو `pg_restore --list`.
  - `restore_backup`: يستبدل القاعدة (pg_restore ‑clean أو استنساخ ملف SQLite)، يتحقق من توافق vendor ومن أن هجرات النسخة معروفة، ينشئ **نسخة أمان قبل الاستعادة** (pre_restore)، يعيد المجلد القديم للمرفقات، يشغّل `migrate`، ثم `adopt_orphans`.
  - `prune_backups`: يحذف الأقدم من `BACKUP_KEEP_DAYS` مع حماية أحدث `BACKUP_MIN_KEEP` نسخة سليمة (من المجلدين).
  - `health()`: حالة للوحة (عبارة مضبوطة؟ نسخة ثانية؟ آخر نسخة ناجحة و عمرها؟ أدوات pg؟).
- أوامر الإدارة (5): `backup_now` (تنشئ+تتحقق+تقلم)، `verify_backup`، `restore_backup` (يتطلب `--yes` صريحاً)، `prune_backups`، `backup_scheduler` (حلقة يومية `--at HH:MM`، مع `--once`).
- صفحات الويب: `/backups/` (قائمة + صحة)، إنشاء (بصلاحيات backups.add)، تحقق (backups.change)، تنزيل **الملف المشفَّر كما هو فقط** (backups.export) — لا تُقدَّم نسخة مفكوكة التشفير عبر الويب أبداً.
- الاختبارات: test_crypto 9، test_service 28.

### 6.12 `apps/security` — الأمان (بلا نماذج عمل)
- `AccountPolicyMiddleware`: خمول 60 دقيقة (قابل للضبط؛ 0 = بلا حد)، إلزام تغيير كلمة المرور، إلزام إعداد 2FA حسب الدور؛ مسارات معفاة (`/accounts/`, `/static/`, `/csp-report/`).
- `ContentSecurityPolicyMiddleware`: سياسة CSP ثابتة (`default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; ... frame-ancestors 'none'`)؛ **`CSP_ENFORCE=False` محلياً = وضع «التقرير فقط»** مع `report-uri /csp-report/`؛ دائماً `Permissions-Policy` يحجب camera/microphone/geolocation/payment.
- `/csp-report/`: POST فقط، csrf_exempt، يسجل الانتهاكات (مقتطعة 2000 بايت) في سجل الخادم ويرد 204.
- `migrations/0001_immutable_tables`: مشغّلات PostgreSQL (القسم 5) — لا تُفعَّل على SQLite.
- الاختبارات: test_security (apps) 10.

### 6.13 `apps/audit` — سجل النشاطات
موثَّق تفصيلياً في **القسم 5** (نموذج للإضافة فقط + مشغّلات PostgreSQL + صفحة `/audit/`). الاختبارات: test_audit 7.

---

## 7. خريطة المسارات الكاملة (موثَّقة من كل `urls.py`)

| التطبيق | المسارات |
|---|---|
| core | `/` (لوحة)، `/search/`، `/archive/`، `/settings/`، `/settings/lookups/<key>/` (+new/edit/toggle) |
| accounts | `/accounts/login|logout|me|password|2fa|2fa/setup|2fa/disable|2fa/recovery`، `/settings/users/...` (7 مسارات)، `/settings/roles/...` (4 مسارات) |
| clients | `/clients/`، `/clients/new/`، `/clients/geo/wilaya/`، `/clients/<pk>/` (+edit/archive) |
| cases | `/cases/`، `/cases/new/`، `/cases/<pk>/` (+edit/archive)، قضايا/أطراف/أحداث/أحكام داخلها (16 مساراً) |
| hearings | `/hearings/`، **`/hearings/new/` و`/hearings/new/<case_pk>/`** (تخصيص محلي)، `<pk>/edit|archive` |
| documents | `/documents/`، `/documents/new/<file_pk>/`، `<pk>/|edit|movement|file|archive`، `/documents/receipts/<pk>/` |
| finance | `/finance/`، **`/finance/agreements/new/` و`/finance/new/<file_pk>/`** (تخصيص محلي)، `/finance/files/<pk>/clients/`، اتفاقات/دفعات/عكس/وصل/مصاريف/تقرير (13 مساراً) |
| tasks | `/tasks/`، `/tasks/new/`، `<pk>/edit|archive|<action>/` |
| lawyers | `/settings/office/`، `/settings/lawyer/`، `/files/office-logo/`، `/files/lawyer-photo/` |
| reports | `/reports/`، `/reports/<slug>/<fmt>/`، `/reports/<slug>/<uuid:pk>/<fmt>/` |
| backups | `/backups/`، `create/`، `<pk>/verify/`، `<pk>/download/` |
| audit | `/audit/` |
| security | `/csp-report/` |
| admin | `/admin/` فقط إذا `ENABLE_ADMIN=True` |

---

## 8. الواجهة الأمامية (قوالب وسكون)

- **40 قالب HTML** في `templates/`: base، 403 (في الجذر)، registration/login، accounts (8)، audit (1)، backups (1)، cases (3)، clients (2)، core (3)، crud/form (1)، documents (3)، finance (5)، hearings (1)، includes (2)، print/base (1)، reports (3: hub, pdf, _buttons)، settings (2)، tasks (1).
- `templates/base.html`: عربي RTL، `data-bs-theme`، قائمة جانبية مبنية بالصلاحيات، شريط بحث عام، مبدّل داكن/فاتح، خروج POST.
- `templates/print/base.html`: بلا شريط أدوات عند `pdf_mode`، زر طباعة `data-print`، رابط «تحميل PDF» `?pdf=1`.
- **المكتبات المحلية (بلا CDN)**: `bootstrap.rtl.min.css` (226.7KB)، `bootstrap.bundle.min.js` (78.6KB)، `bootstrap-icons` (css+woff/woff2)، `chart.umd.js` (217.1KB).
- **الخطوط**: Cairo — `cairo-arabic-{400,600,700}` و`cairo-latin-{400,600,700}` بصيغة woff2 (عائلتان منفصلتان لأن WeasyPrint لا يتعامل جيداً مع `unicode-range` عربي/لاتيني لنفس العائلة).
- `static/js/app.js`: مبدّل السمة (localStorage)، طيّ القائمة الجانبية (مع وضع mobile)، `initGeoSelects()` (تعبئة تابعة wilaya→daira→commune عبر `/clients/geo/wilaya/`)، `initFeeAgreementClients()` (تعبئة موكلي الملف ديناميكياً عبر `/finance/files/<id>/clients/`).
- `static/js/dashboard.js`: رسوم Chart.js (line/doughnut/bar) بتسميات RTL ومحاذاة عربية.
- `static/js/theme-init.js`: تطبيق السمة قبل الرسم (بلا سكربت مضمّن احتراماً لـ CSP)؛ `ui-actions.js`: أزرار الطباعة والتأكيدات.

---

## 9. الأمان (طبقات مُتحقَّق منها في الكود)

1. **قفل الدخول** (throttle عبر سجل التدقيق) — القسم 6.2.
2. **2FA/TOTP** من الصفر + رموز استرداد مهشَّبة + منع replay + إلزام حسب الدور (`require_2fa`) + إعادة تعيين من المدير.
3. **إلزام تغيير كلمة المرور** بعد الإنشاء/إعادة التعيين (`must_change_password`) و`AccountPolicyMiddleware`.
4. **الخمول** 60 دقيقة + انتهاء عند إغلاق المتصفح + كوكيز HttpOnly.
5. **سجلات للإضافة فقط** على مستوى النموذج: AuditLog، Payment، PaymentReversal، CaseEvent، DocumentMovement (+`ViewOnlyAdmin` في اللوحة) **+ مشغّلات PostgreSQL** تمنع حتى SQL المباشر.
6. **تخزين خاص** `PrivateStorage` (لا رابط مباشر؛ `url()` يرمي) + `PrivateFileWidget` + views محمية للتنزيل.
7. **فحص المرفوعات** بالامتداد والحجم والتوقيع الفعلي.
8. **CSP** (تقرير فقط محلياً) + Permissions-Policy + `/csp-report/`.
9. **إنتاج**: HTTPS افتراضي، كوكيز آمنة، HSTS (0 افتراضياً)، nosniff، XFrame DENY، referrer same-origin.
10. **صلاحيات دقيقة**: 74 كوداً + خاصتان، نطاق «المسند إليه فقط»، إخفاء السري، IDOR ممنوع عبر selectors، «آخر مدير فعّال» محمي.
11. `ATOMIC_REQUESTS=True` + `select_for_update` في العمليات المالية/الحركية الحساسة.
12. تدقيق IP (مع `TRUST_PROXY_HEADERS` خلف Nginx).

---

## 10. الاختبارات (نتيجة تنفيذ فعلية: 406 — OK، skipped=9)

| التطبيق/الملف | عدد `def test_` |
|---|---|
| finance | 52 |
| cases (34) + events_judgments (10) | 44 |
| documents | 33 |
| reports | 31 |
| accounts/security (31) + apps/security (10) | 41 |
| accounts/rbac (22) + accounts/auth (10) | 32 |
| core (search_archive 26 + admin 13 + arabic_numbers 9 + smoke 6 + settings 4 + private_storage 1) | 59 |
| clients | 24 |
| hearings | 19 |
| tasks | 19 |
| backups (service 28 + crypto 9) | 37 |
| lawyers (office) | 8 |
| audit | 7 |
| **المجموع** | **406** |

(التعداد بالعدّ الآلي لسطور `def test_` في كل ملفات الاختبار = 406، مطابقاً لناتج تشغيل `manage.py test`. التخطيات التسع مؤكدة المصدر: 5 في `PostgresRestoreTests` (backups) + 4 في `ImmutableTriggerTests` (security)، وكلتاهما محميّتان بـ `@skipUnless(connection.vendor == "postgresql")` — أي تُختصران على SQLite وتُختبران على PostgreSQL فقط.)

---

## 11. البيانات التجريبية الحالية في `db.sqlite3` (عُدَّت بالتنفيذ)

7 أدوار · 103 سجلات دور-صلاحية · 8 مستخدمين · 232 سجل تدقيق · 1 سجل نسخة احتياطية · 9 موكلين · 9 ملفات قضايا · 2 قضية · 2 طرف · 3 أحداث · حكمان · جلستان · 6 وثائق · 14 حركة وثيقة · 3 اتفاقات أتعاب · 5 دفعات · 5 إيصالات · 3 مصاريف · مهمة واحدة · إعدادات مكتب 1 · ملف محامي 1 · 9 أنواع قضايا · 5 مراحل · محكمة واحدة · 4 طرق دفع · 10 أنواع مصاريف · 5 عدادات تسلسل · 62 جلسة.
(حساب التجربة الموثَّق في CLAUDE.md: `admin` / `admin12345` — لم يُتحقق من كلمة المرور في هذا التدقيق.)

---

## 12. النشر (Docker/Nginx — ملفات موجودة، **لم تُبنَ صورة الحاوية في هذه النسخة**)

- `Dockerfile`: أساس `python:3.12-slim` (**ملاحظة**: بيئة التطوير المحلية Python 3.15.3)، يثبّت `libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz0b fonts-noto-core` (لـ WeasyPrint) + `postgresql-client-17` (يتوافق مع `postgres:17`)، المستخدم `app` (uid 1000)، CMD: migrate → collectstatic → gunicorn (3 عمال، timeout 180).
- `docker-compose.yml`: خدمات `db` (postgres:17 مع healthcheck) و`web` و`backup_scheduler` (يشغّل `backup_scheduler --at 02:30`) و`nginx` (1.27-alpine)؛ مجلدات: pgdata, private_media, static_files, backups + `${BACKUP_HOST_COPY_DIR:-./backup_copy}:/mnt/backup_copy`.
- `deploy/nginx.conf`: تحويل 80→443، TLS 1.2/1.3، `client_max_body_size 50m`، تقديم `/static/` من volume، proxy مع X-Real-IP/X-Forwarded-* إلى `web:8000`. **`deploy/certs/` غير موجود بعد** (يلزم لملفاتي SSL).

---

## 13. المتغيرات التي يقرأها `.env` المحلي (الأسماء تحققت؛ القيم سرية ولا تُنسخ)

`SECRET_KEY, DEBUG, ALLOWED_HOSTS, CSRF_TRUSTED_ORIGINS, DATABASE_URL, USE_HTTPS, SECURE_HSTS_SECONDS, TRUST_PROXY_HEADERS, BACKUP_PASSPHRASE, BACKUP_COPY_DIR, BACKUP_KEEP_DAYS, BACKUP_MIN_KEEP, LOGIN_MAX_FAILURES, LOGIN_LOCK_MINUTES, IDLE_TIMEOUT_MINUTES, CSP_ENFORCE, ENABLE_ADMIN` — `.env.example` يحوي القالب نفسه بشرح.

---

## 14. الوثائق الموجودة في المستودع

| الملف | المحتوى (تحقق العناوين) |
|---|---|
| `CLAUDE.md` | سياق كامل للمراحل 1–6 + التخصيصات الست الممنوعة استبدالها |
| `CHANGES.md` | سجل تغييرات تفصيلي (جغرافيا، PrivateFileWidget، RTL، هجرات، مراحل) |
| `PROJECT_STATUS.md` | ملخص المراحل وحالة كل مرحلة |
| `TRANSFER_GUIDE.md` | دليل نقل المشروع لجهاز/بيئة أخرى |
| `docs/BACKUP_RESTORE_AR.md` | ما تحويه النسخة، الإعداد، الاستعادة، سياسة الاحتفاظ |
| `docs/SECURITY_REVIEW_AR.md` | جدول مخاطر/ضوابط/اختبارات (المرحلة 6) |
| `docs/LAN_PILOT_AR.md` | تشغيل على شبكة محلية (Windows+Docker) ببيانات تجريبية فقط |
| `docs/LEGAL_REFERENCES.md` | توثيق امتثال: ما تحقق قانونياً وما لم يتحقق (لا تُنسب التزامات غير موثقة للبرنامج) |

---

## 15. التخصيصات المحلية الست التي يحذر CLAUDE.md من استبدالها (وجودها في الكود مؤكد)

1. الجغرافيا الجزائرية بالرموز (clients + هجرات 0002–0005) — موجودة ومقروءة.
2. `PrivateFileWidget` + `protected_url` — موجودة.
3. عزل الأرقام في RTL (`money_html` + NBSP) — موجودة.
4. `/hearings/new/` المستقل — موجود (مسارَان بنفس الاسم).
5. `/finance/agreements/new/` و`/finance/files/<pk>/clients/` — موجودة.
6. توحيد الهواتف (`normalize_phone` + هجرة 0005 + بحث هاتفي مجرد) — موجودة.

---

## 16. ملاحظات التدقيق (فروقات اكتُشفت — تُذكر بشفافية)

1. **أعداد algeria-geo**: الوثائق (CLAUDE.md/CHANGES.md) تقول «70 ولاية / 539 دائرة / 1542 بلدية»، بينما الحزمة المثبَتة `algeria-geo==1.1.0` تعيد فعلياً **69 ولاية / 538 دائرة / 1541 بلدية** (عُدّ بالتنفيذ). الفرق +1 في كل فئة يرجَّح أنه يعدّ خيار «---------» الفارغ المضاف في قوائم النماذج. **الأرقام الفعلية لبيانات الحزمة هي 69/538/1541.**
2. **مجلد `locale/` غير موجود** رغم أن `LOCALE_PATHS` يشير إليه (لا خطأ؛ Django يتجاهله).
3. **`staticfiles/` غير موجود** (لم يُنفَّذ collectstatic في هذه النسخة؛ compose يولّده داخل الحاوية).
4. **`deploy/certs/` غير موجود** (يلزم لتشغيل nginx TLS محلياً/على VPS).
5. **Dockerfile أساسه python:3.12-slim** بينما بيئة التطوير 3.15.3 — التوافق متوقع (Django 6.1 يعمل على 3.12+) لكن لم يُبنَ ولم يُختبر في هذه النسخة (موثَّق أيضاً في CLAUDE.md بند المخاطر 4).
6. الملف المرفق `admin.py` من المستخدم **مطابق تماماً** لـ `apps/accounts/admin.py` (لا اختلاف).
7. اختبارات المرحلة 6 لا تكتب في `media_private/` الحقيقي ولا في `backups/` (استُخدمت `override_settings`؛ تحقّق: مجلد `backups/` بقي فيه ملف نسخة 28/12 فقط بعد تشغيل الاختبارات).

---

## 17. أوامر التحقق المعتمدة (شُغّلت بنجاح في هذا التدقيق)

```powershell
.\.venv\Scripts\python.exe manage.py check                            # 0 مشكلات
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run   # لا تغييرات
.\.venv\Scripts\python.exe manage.py migrate                            # مطبَّق كلها (لا معلّقة)
.\.venv\Scripts\python.exe manage.py test                                 # 406 OK (skipped=9)
.\.venv\Scripts\python.exe manage.py backup_now                           # نسخة مشفّرة + نسخة ثانية + تحقق
```
