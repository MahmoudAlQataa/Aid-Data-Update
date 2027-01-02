# سجل التقدم (Progress Log)

يتتبع هذا الملف حالة المراحل والمهام المنجزة في مشروع **Aid Data Update**.

---

## الحالة الحالية

- **المرحلة الحالية:** اكتملت مهام المرحلة الأولى (`TASK-01` إلى `TASK-06`) ومهام المرحلة الثانية بكامل محاورها الثلاثة: المحور الأول (`TASK-07` إلى `TASK-10`)، والمحور الثاني (`TASK-11` إلى `TASK-14`)، والمحور الثالث (`TASK-15` إلى `TASK-17`) بنجاح.
- **التعديلات ما قبل المرحلة الثالثة (`TASK-18` إلى `TASK-21`):** منجزة (Ran 104 tests — OK).
- **نطاق التركيز الحالي:** **المرحلة الثالثة (Phase 3)** — تم توثيق متطلباتها في `docs/PRD.md` (القسم 7) و`database/schema.md` (القسم 10) و`docs/TEST_CASES.md` (القسم 7)، وتقسيمها إلى المهام `TASK-22` إلى `TASK-28` في `docs/TASKS.md`.
- **تعديلات ما بعد المرحلة الثالثة (تعديل 4):** `TASK-29` و`TASK-30` منجزتان (2026-12-28): حقل `تاريخ ميلاد رب الأسرة` يعمل على الإنتاج.
- **تعديل 5 — تقوية الحماية (2026-12-28):** فحص أمني شامل للكود وللموقع المنشور، والقرارات والمواصفة في `docs/PRD.md` (تعديل 5)، والمهام `TASK-31` إلى `TASK-37` في `docs/TASKS.md`، وحالات الاختبار في `docs/TEST_CASES.md` (القسم 9). `TASK-31` إلى `TASK-34` منجزة ومنشورة على الإنتاج (2026-12-29). **المهمة التالية:** `TASK-35` (الحد اليومي لقفل الدخول). **قرار معلّق:** سياسة كلمات مرور الطاقم (تعديل 5 — 5.7).
- **حالة الإنتاج:** اكتملت مهام المرحلة الثالثة (`TASK-22` إلى `TASK-28`): النظام منشور على `https://mushahara-aid.vercel.app` متصلاً بفرع Neon `production` بالبيانات الحقيقية (958 أسرة)، وإجراءات التشغيل في `docs/DEPLOYMENT.md`.
- **أول نسخة احتياطية للإنتاج (2026-12-28):** `backups/aid_20261228_1407.dump` (محلي، غير متتبَّع)، أُخذت قبل `TASK-30`. التفاصيل في قسم نقاط التوقف أدناه.

### ملخص التسليم للمحادثة الجديدة (Phase 3 Handoff — محدّث 2026-12-27 لبدء `TASK-28`)

- **القرارات المعتمدة (2026-12-22):** Vercel + Neon Postgres (النطاق المجاني `*.vercel.app`)، SQLite للتطوير والاختبارات، قفل الدخول المزدوج (المعرّف + IP) محفوظ في قاعدة البيانات، ترتيب التنفيذ: الأمان ← Postgres/Vercel ← الاستيراد ← النشر، المستودع يبقى عاماً دون بيانات حقيقية أو أسرار.
- **المكتبات:** كلها مثبتة ومضافة إلى `requirements.txt`: `psycopg[binary]` و`dj-database-url` و`whitenoise` (`TASK-25`)، و`openpyxl` (`TASK-27`).
- **ملف الإكسل:** نسخته النهائية جاهزة (2026-12-27) وأعطى المستخدم إذن القراءة. الملف **للقراءة فقط** ولا يُعدَّل أبداً، وشيت `الاعدادات` لا يُقرأ. أمر الاستيراد: `manage.py import_excel DB-in-Excel/DBinExcel.xlsx [--dry-run]`، ونتيجته المتوقعة على قاعدة فارغة: 958 أسرة و125 فرداً و4 أسر مرفوضة. وتقرير الصفوف المرفوضة محلي في `DB-in-Excel/` (غير متتبَّع).
- **الأدوات:** Vercel CLI مثبت عند المستخدم ويُشغَّل من طرفيته، والمشروع `mushahara-aid` مربوط (دون GitHub). `neonctl` غير مثبت، والفروع تُنشأ من لوحة Neon.
- **حالة `.env` المحلي:** سطر `DATABASE_URL` معلَّق (SQLite). القاعدة المحلية فيها 958 أسرة حقيقية مستوردة + 5 أسر تجريبية.
- **بداية `TASK-28`:** ينشئ المستخدم فرع `production` في Neon ويضع رابطه المجمّع في `.env` مؤقتاً، ثم بموافقته: `migrate` و`create_initial_admin` و`import_excel --dry-run` ثم الاستيراد الفعلي على Neon (دون `seed_demo_data`).
- **خطوات المستخدم:** إنشاء حسابات Vercel وNeon، وتسجيل الدخول، وإدخال الأسرار في `.env` وVercel؛ وكل خطوة استضافة أو `git push` تحتاج موافقته الصريحة.

### حالة تخطيط المرحلة الثانية (Phase 2 — لوحة تحكم الأدمن)

1. **المحور الأول (منجز — `TASK-07` إلى `TASK-10`):** الواجهة الرئيسية للأدمن (`/dashboard/`)
   - دخول/خروج مستقل للمسؤولين (`/dashboard/login/`، `/dashboard/logout/`).
   - جدول البيانات الأساسية (`رقم الهوية`، `الاسم`، `الجوال`، `الجوال 2`، `الجنس`، `الحالة الاجتماعية`، `عدد الأفراد`، `هوية الزوج`، `اسم الزوج`، `وضع السكن`، `حالة الطلب`) بواقع 50 سجلاً لكل صفحة.
   - فلاتر بسيطة + بحث لحظي فوري (Live Search) على مستوى قاعدة البيانات كاملة في حقل واحد ذكي يبحث في بيانات رب الأسرة والزوج معاً.
   - زر **"معاينة"** واحد لكل صف يفتح نافذة قراءة فقط (شاملة الأفراد الفرعيين `FamilyMember`)، ومن داخلها أزرار: **"تعديل البيانات الأساسية"** (يحدث `Family` مباشرة مع حفظ `last_updated_by`)، و**"حذف الأسرة"** (مع تأكيد)، و**"مراجعة طلب التعديل"** (عند حالة `قيد المراجعة` ينقل للمحور الثاني)، بالإضافة لزر **"إضافة أسرة"** فوق الجدول.

2. **المحور الثاني (منجز — `TASK-11` إلى `TASK-14`):** واجهة مراجعة ومعالجة طلبات التعديل (`/dashboard/requests/`)
   - تحديث النماذج وإضافة حالة `rejected` وحقول `rejection_note` و `reviewed_by` و `reviewed_at` و `last_updated_by`.
   - جدول طلبات التعديل مع التبويبات الثلاثة والعدادات: `قيد المراجعة (X)` (الأقدم أولاً)، `المقبولة (Y)` (الأحدث أولاً)، `المرفوضة (Z)` (الأحدث أولاً)، والبحث اللحظي والترقيم.
   - نافذة معاينة ومقارنة الفروقات (Diff) مع زر قبول (يرحل البيانات لـ `Family` و `FamilyMember` داخل `@transaction.atomic`) وزر رفض (يحفظ الملاحظة ويرجعها للمستفيد).
   - عرض شارة `مرفوض — يرجى التعديل` وتنبيه الملاحظة في صفحة المستفيد وتصفير الملاحظة عند إعادة الإرسال.

3. **المحور الثالث (منجز — `TASK-15` إلى `TASK-17`):** صفحة الإعدادات (`/dashboard/settings/`)
   - 3 تبويبات بسيطة: `القوائم المنسدلة` (`وضع السكن`، `نوع الحالة الخاصة`، `نوع الإصابة` — الاسم فقط مع حذف/تعطيل)، `كلمة المرور` (لكل موظف بحد أدنى 8 أحرف)، و`إدارة الحسابات` (لحساب الأدمن الرئيسي `ADMIN_USERNAME` في `.env` فقط — إضافة/حذف حسابات المراجعين دون تعديل).

---

## سجل المراحل

| المرحلة | الوصف | الحالة | ملاحظات |
| --- | --- | --- | --- |
| تهيئة المشروع | إنشاء مشروع Django والبيئة الافتراضية وملف `README.md` | منجز | مبدئي |
| إعداد بيئة العمل | إنشاء `AGENTS.md` وملفات التتبع (`PROGRESS.md`, `LESSONS.md`) | منجز | معتمد |
| مناقشة قصص المستخدمين و PRD | حسم المتطلبات وإنشاء `docs/PRD.md` | منجز | شمل القوائم الديناميكية وبطاقة الفرد الموحدة |
| تصميم قاعدة البيانات | إعداد `database/schema.md` | منجز | فصل البيانات الأصلية عن طلبات التعديل |
| تخطيط المهام | إعداد `docs/TASKS.md` (5 مهام صغيرة للـ MVP) | منجز | جاهز للتنفيذ بدءاً من `TASK-01` |
| تخطيط المرحلة الثالثة | توثيق متطلبات النشر والاستيراد (`PRD` القسم 7، `schema` القسم 10، `TEST_CASES` القسم 7) وتقسيمها إلى `TASK-22` إلى `TASK-28` | منجز | 2026-12-22 — جاهز للتنفيذ بدءاً من `TASK-22` |

---

## سجل المهام المنجزة (Task Log)

> **قاعدة التحديث:** بعد إتمام أي مهمة في `docs/TASKS.md`، يجب على الوكيل إضافة سطر/بند هنا يوثق ما تم إنجازه، ونتيجة الاختبارات، ومعرف الـ Commit.

```markdown
### [TASK-XX] — عنوان المهمة
- **التاريخ:** YYYY-MM-DD
- **ما تم إنجازه:** وصف مختصر للتغييرات والملفات المعدلة.
- **التحقق:** نتيجة `manage.py check` و `manage.py test`.
- **Commit:** `<hash>` — رسالة الـ commit.
```

### [TASK-01] — إنشاء تطبيق `beneficiaries` والنماذج والجداول المرجعية

- **التاريخ:** 2026-12-11
- **ما تم إنجازه:** إنشاء تطبيق `beneficiaries` وتسجيله في `config/settings.py`، وبناء النماذج (`Gender`, `MaritalStatus`, `HousingStatus`, `SpecialCaseType`, `Family`, `FamilyMember`, `UpdateRequest`, `UpdateRequestMember`) مع Data Migration (`0002_seed_lookups.py`) لتعبئة القيم الابتدائية للجداول المرجعية، وكتابة 9 اختبارات وحدة تغطي حالات الفشل والنجاح.
- **التحقق:** `manage.py check` (0 issues)، و `manage.py test` (Ran 9 tests — OK).
- **Commit:** `feat(beneficiaries): implement models, lookup seed migration, and tests (TASK-01)`

### [TASK-02] — أمر تهيئة بيانات تجريبية (`seed_demo_data`)

- **التاريخ:** 2026-12-11
- **ما تم إنجازه:** إنشاء أمر الإدارة `seed_demo_data` في `beneficiaries/management/commands/seed_demo_data.py` لإضافة 5 أسر تجريبية بحالات متنوعة (متزوج مع أطفال وأيتام وجريح، أرملة بزوج شهيد، عازب جريح/حالة خاصة، مطلقة بطلب `قيد المراجعة`، متزوج بطلب `تم قبوله`) بشكل idempotent، مع إضافة اختباري فشل ونجاح في `beneficiaries/tests.py`.
- **التحقق:** `manage.py check` (0 issues)، و `manage.py test` (Ran 11 tests — OK)، وتشغيل `manage.py seed_demo_data` مرتين بنجاح.
- **Commit:** `feat(beneficiaries): add idempotent seed_demo_data command and tests (TASK-02)`

### [TASK-03] — قواعد التحقق ومنطق الجلسة والدخول

- **التاريخ:** 2026-12-11
- **ما تم إنجازه:** إنشاء `beneficiaries/validators.py` (التحقق من الهوية 9 أرقام، الجوال `05xxxxxxxx`، آخر 4 أرقام، عدم قبول تواريخ مستقبلية، عمر الطفل ≤ 15 سنة)، وتنفيذ واجهة الدخول (`/` و `/login/`) ومنطق الجلسة وكشف رقم هوية الزوج ومسار `/logout/` ومسار `/review/` المحمي مؤقتاً، مع ربط المسارات في `config/urls.py` وإضافة 13 اختبار وحدة وتكامل.
- **التحقق:** `manage.py check` (0 issues)، و `manage.py test` (Ran 24 tests — OK).
- **Commit:** `feat(beneficiaries): add validators, login/logout views, and auth tests (TASK-03)`

### [TASK-04] — واجهة مراجعة وتعديل البيانات (RTL) والحقول الشرطية

- **التاريخ:** 2026-12-11
- **ما تم إنجازه:** إنشاء قالب الأساس العربي `base.html` وتحديث `login.html` ليمتد منه، وتنفيذ `review.html` و `review_view` في `beneficiaries/views.py` لعرض شارة الحالة (`لم يقدم بعد` / `قيد المراجعة` / `تم قبوله`)، وتعبئة الحقول من `UpdateRequest` أو `Family` مع إبقاء رقم هوية رب الأسرة للقراءة فقط، وتطبيق المنطق الشرطي في Vanilla JS (إخفاء الزوج، تحديد الشهيد للأرمل/ة، تعطيل الخيارات المتعارضة مع الشهيد، الحقول الفرعية، إضافة/حذف الأفراد ديناميكياً، ووضع القراءة فقط عند القبول)، وإضافة 4 اختبارات تغطي العرض والحالات.
- **التحقق:** `manage.py check` (0 issues)، و `manage.py test` (Ran 28 tests — OK).
- **Commit:** `feat(beneficiaries): add RTL review page, conditional JS, and display tests (TASK-04)`

### [TASK-05] — معالجة الحفظ والتحقق الخلفي (Backend Submit & Staging Save)

- **التاريخ:** 2026-12-11
- **ما تم إنجازه:** إنشاء `beneficiaries/services.py` للتحقق الخلفي الكامل من بيانات رب الأسرة والزوج والأفراد والحقول الشرطية وحفظ/تحديث `UpdateRequest` و `UpdateRequestMember` داخل `@transaction.atomic` دون المساس بـ `Family` و `FamilyMember`، وربط معالجة `POST` ورسائل النجاح في `beneficiaries/views.py` و `review.html` مع منع التعديل عند حالة `approved` (`403`)، وإضافة 8 اختبارات شاملة لحالات الفشل والنجاح.
- **التحقق:** `manage.py check` (0 issues)، و `manage.py test` (Ran 36 tests — OK).
- **Commit:** `feat(beneficiaries): add server-side validation, staging save, and submit tests (TASK-05)`

### [TASK-06] — إضافة حقل وقائمة مرجعية لـ "نوع الإصابة" وملاحظاتها (TASK-06)

- **التاريخ:** 2026-12-13
- **ما تم إنجازه:** إضافة جدول القائمة المرجعية `InjuryType` مع ترحيل البيانات الابتدائية (`بتر`، `شلل`، `حروق`، `كسور / شظايا`، `إعاقة حركية`، `أخرى`)، وإضافة حقول `head_injury_type`/`head_injury_notes` و `spouse_injury_type`/`spouse_injury_notes` و `injury_type`/`injury_notes` إلى `Family` و `UpdateRequest` و `FamilyMember` و `UpdateRequestMember` عبر الترحيلات `0003` و `0004`، وتحديث أمر `seed_demo_data` والتحقق الخلفي في `services.py` وقالب `review.html` وقوائم الأفراد الموحدة مع إضافة اختبارات الوحدة والتكامل.
- **التحقق:** `manage.py check` (0 issues)، و `manage.py test` (Ran 37 tests — OK).
- **Commit:** `feat(beneficiaries): add InjuryType lookup, notes, staging support, and tests (TASK-06)`

### [TASK-07] — مصادقة الأدمن (`/dashboard/login/`، `/dashboard/logout/`) وتهيئة الحساب المبدئي

- **التاريخ:** 2026-12-14
- **ما تم إنجازه:** إنشاء `beneficiaries/dashboard_views.py` لمسارات `/dashboard/` و `/dashboard/login/` و `/dashboard/logout/` مع حماية `staff_required` (`is_staff=True`) وفصل جلسة المسؤول عن جلسة المستفيدين، وإنشاء قوالب `beneficiaries/templates/beneficiaries/dashboard/login.html` و `index.html` باللغة العربية (`dir="rtl"`), وربط المسارات في `beneficiaries/urls.py`، وإنشاء أمر الإدارة `create_initial_admin` في `beneficiaries/management/commands/create_initial_admin.py` لقراءة `ADMIN_USERNAME` و `ADMIN_PASSWORD` من متغيرات البيئة بشكل idempotent، مع إضافة 6 اختبارات في `beneficiaries/tests.py` تغطي حالات الفشل (`TC-F26`, `TC-F27`) والنجاح (`TC-S11`).
- **التحقق:** `manage.py check` (0 issues)، و `manage.py test` (Ran 43 tests — OK).
- **Commit:** `feat(dashboard): add admin auth views, templates, create_initial_admin, and tests (TASK-07)`

### [TASK-08] — واجهة جدول الأدمن (`/dashboard/`)، الترقيم (50 سجل)، الفلاتر، والبحث اللحظي

- **التاريخ:** 2026-12-14
- **ما تم إنجازه:** تحديث `beneficiaries/dashboard_views.py` لتصفية الأسر والبحث الذكي (`startswith` للأرقام و`icontains` للأسماء في بيانات رب الأسرة والزوج) وترقيم النتائج بواقع 50 سجلاً لكل صفحة مع دعم استجابات AJAX الجزئية، وتحديث `beneficiaries/templates/beneficiaries/dashboard/index.html` وإنشاء القالب الجزئي `beneficiaries/templates/beneficiaries/dashboard/_table_section.html` لعرض الأعمدة الـ 11 المعتمدة وزر **"معاينة"** والفلاتر الأربعة والبحث اللحظي عبر `fetch`، مع إضافة 4 اختبارات تغطي `TC-F26` و`TC-S12` و`TC-S13` و`TC-S14` في `beneficiaries/tests.py`.
- **التحقق:** `manage.py check` (0 issues)، و `manage.py test` (Ran 47 tests — OK).
- **Commit:** `feat(dashboard): add admin table, 50-row pagination, filters, live search, and tests (TASK-08)`

### [TASK-09] — نافذة المعاينة الشاملة وتعديل البيانات الأساسية وحذف الأسرة

- **التاريخ:** 2026-12-14
- **ما تم إنجازه:** استخراج منطق التحقق المشترك في `beneficiaries/services.py` (`_parse_and_validate_family_base`, `parse_and_validate_admin_family`, `save_admin_family`)، وإضافة مسارات وعروض المعاينة والتعديل والحذف (`/dashboard/families/<id>/`, `/update/`, `/delete/`) في `beneficiaries/dashboard_views.py` و`beneficiaries/urls.py`، وبناء نافذة المعاينة المنبثقة (`beneficiaries/templates/beneficiaries/dashboard/_family_modal.html`) وربطها في `index.html` لعرض بيانات الأسرة وأفرادها الفرعيين (`FamilyMember`) للقراءة فقط وتعديل `Family` دون المساس بحالة الطلب وحذف الأسرة مع التأكيد (`CASCADE`)، مع إضافة 7 اختبارات تغطي `TC-F26`, `TC-F28`, `TC-F29`, `TC-F30`, `TC-S15`, `TC-S16`, `TC-S18`.
- **التحقق:** `manage.py check` (0 issues)، و `manage.py test` (Ran 54 tests — OK).
- **Commit:** `feat(dashboard): add family preview modal, basic edit, cascade delete, and tests (TASK-09)`

### [TASK-10] — إضافة أسرة جديدة من واجهة الأدمن واستكمال الاختبارات الشاملة

- **التاريخ:** 2026-12-14
- **ما تم إنجازه:** إضافة مسار وعرض إنشاء أسرة جديدة (`dashboard_family_create_view` على `/dashboard/families/create/`) في `beneficiaries/dashboard_views.py` و`beneficiaries/urls.py`، وإضافة زر **"إضافة أسرة"** فوق الجدول ودعم وضع الإضافة في المودال داخل `beneficiaries/templates/beneficiaries/dashboard/index.html` مع المنطق الشرطي للزوج وقواعد التحقق الكاملة، وإضافة 4 اختبارات (`DashboardFamilyCreateTests`) تغطي `TC-F26` و`TC-F28` و`TC-F29` و`TC-F30` و`TC-S17` في `beneficiaries/tests.py`.
- **التحقق:** `manage.py check` (0 issues)، و `manage.py test` (Ran 58 tests — OK).
- **Commit:** `feat(dashboard): add create family modal flow and complete Axis 1 tests (TASK-10)`

### [TASK-11] — تحديث نماذج قاعدة البيانات والترحيلات وتتبع المسؤول

- **التاريخ:** 2026-12-16
- **ما تم إنجازه:** تحديث `beneficiaries/models.py` لإضافة حالة `REJECTED = "rejected", "مرفوض — يرجى التعديل"` وحقول `rejection_note` و`reviewed_by` و`reviewed_at` إلى `UpdateRequest`، وإضافة حقل `last_updated_by` إلى `Family`، وإنشاء وتطبيق الترحيل `beneficiaries/migrations/0005_family_last_updated_by_updaterequest_rejection_note_and_more.py`، وإضافة 3 اختبارات وحدة (`UpdateRequestTrackingAndStatusModelTests`) في `beneficiaries/tests.py` لتأكيد حالات الطلب وحقول التتبع وسلوك `SET_NULL`.
- **التحقق:** `manage.py check` (0 issues)، و `manage.py test` (Ran 61 tests — OK).
- **Commit:** `feat(models): add rejected status and admin tracking fields (TASK-11)`

### [TASK-12] — خدمات معالجة الطلبات والقبول والرفض والفرق وعرض التنبيه للمستفيد

- **التاريخ:** 2026-12-16
- **ما تم إنجازه:** بناء دالة حساب الفروقات `build_request_diff`، ودالة قبول الطلب `approve_update_request` (ترحيل كامل البيانات إلى `Family` واستبدال `FamilyMember` بـ `UpdateRequestMember` وتحديث `last_updated_by` و`reviewed_by` داخل `@transaction.atomic`)، ودالة رفض الطلب `reject_update_request` (حفظ الملاحظة والمراجع دون المساس بـ `Family`) في `beneficiaries/services.py`. وتحديث `save_update_request` لتصفير الملاحظة والمراجع وإعادة الحالة لـ `pending`. وتحديث `review_view` و`review.html` لعرض شارة `مرفوض — يرجى التعديل` وتنبيه الملاحظة وإتاحة إعادة الإرسال. وإضافة 5 اختبارات وحدة وتكامل (`RequestProcessingServicesAndReviewRejectionTests`) تغطي `TC-F33` و`TC-S21` و`TC-S22` و`TC-S23` و`TC-S24`.
- **التحقق:** `manage.py check` (0 issues)، و `manage.py test` (Ran 66 tests — OK).
- **Commit:** `feat(services): implement diff, approve, reject, and rejection banner (TASK-12)`

### [TASK-13] — واجهة جدول طلبات التعديل والتنقل والتبويبات والبحث اللحظي

- **التاريخ:** 2026-12-16
- **ما تم إنجازه:** إنشاء المسار والعرض المخصص لجدول طلبات التعديل `dashboard_requests_view` على `/dashboard/requests/` المحمي بـ `staff_required` في `beneficiaries/dashboard_views.py` و `beneficiaries/urls.py`. وإضافة شريط التنقل العلوي الموحد في لوحة الأدمن للتبديل بين "جدول الأسر الكلي" و"طلبات التعديل" في `index.html` و`requests.html`. وتطبيق التبويبات الثلاثة والعدادات (`pending`, `approved`, `rejected`)، والترتيب التلقائي (الأقدم أولاً لقيد المراجعة، والأحدث مراجعة للمقبولة والمرفوضة)، والترقيم (50 سجلاً)، والبحث اللحظي واستجابات AJAX الجزئية عبر `_requests_table_section.html`. وإضافة 4 اختبارات وحد تكامل (`DashboardRequestsListViewTests`) تغطي `TC-F31` و`TC-S19` و`TC-S20`.
- **التحقق:** `manage.py check` (0 issues)، و `manage.py test` (Ran 70 tests — OK).
- **Commit:** `feat(dashboard): add requests list view, nav bar, tabs, live search, and tests (TASK-13)`

### [TASK-14] — نافذة معاينة ومراجعة الطلبات والربط بين الواجهتين والاختبارات الشاملة

- **التاريخ:** 2026-12-16
- **ما تم إنجازه:** إنشاء مسارات وعروض تفاصيل الطلب وقبوله ورفضه (`dashboard_request_detail_view`, `dashboard_request_approve_view`, `dashboard_request_reject_view`) في `beneficiaries/dashboard_views.py` و`beneficiaries/urls.py`، وبناء نافذة المعاينة المنبثقة `_request_modal.html` وربطها في `requests.html` لعرض الفروقات البصرية (Diff) مع القيمة القديمة مشطوبة وشارات الأفراد (`جديد`، `معدل`) والمحذوفين، وإتاحة أزرار القبول والرفض (مع ملاحظة الرفض) لطلبات `قيد المراجعة` وجعل النافذة للقراءة فقط لطلبات `المقبولة` و`المرفوضة` مع اسم المراجع وتاريخ المراجعة. وربط زر **"مراجعة طلب التعديل"** في `index.html` لفتح مراجعة الطلب مباشرة في `/dashboard/requests/?open=<id>`، وتحديث `save_admin_family` في `services.py` لتسجيل `last_updated_by` عند تعديل أو إضافة الأسرة من الواجهة الرئيسية. وإضافة 8 اختبارات تكامل شاملة (`DashboardRequestReviewModalEndpointsTests`) تغطي `TC-F31` و`TC-F32` و`TC-F33` و`TC-S21` و`TC-S22` و`TC-S23` و`TC-S25`.
- **التحقق:** `manage.py check` (0 issues)، و `manage.py test` (Ran 78 tests — OK).
- **Commit:** `feat(dashboard): add request review diff modal, approve/reject endpoints, linking, and tests (TASK-14)`

### [TASK-15] — هيكل صفحة الإعدادات (`/dashboard/settings/`) وتبويب القوائم المنسدلة (CRUD + تعطيل/تفعيل)

- **التاريخ:** 2026-12-18
- **ما تم إنجازه:** إضافة دوال إدارة القوائم المنسدلة الديناميكية الثلاث (`housing_status`, `special_case_type`, `injury_type`) في `beneficiaries/services.py` (`EDITABLE_LOOKUPS`, `count_lookup_usage`, `create_lookup_item`, `update_lookup_item`, `delete_lookup_item`, `toggle_lookup_item_active`) مع توليد `code` و`sort_order` تلقائياً ومنع التكرار وحظر الحذف للقيم المستخدمة. وإضافة دالة `is_primary_admin` وعروض ومسارات `/dashboard/settings/` ونقاط الإضافة/التعديل/الحذف/التعطيل في `beneficiaries/dashboard_views.py` و`beneficiaries/urls.py`. وتحديث شريط التنقل العلوي في `index.html` و`requests.html` لإضافة رابط **"الإعدادات"**، وإنشاء قالب `beneficiaries/templates/beneficiaries/dashboard/settings.html` بـ 3 تبويبات (`القوائم المنسدلة` | `كلمة المرور` | `إدارة الحسابات` للأدمن الرئيسي فقط). وإضافة 6 اختبارات (`DashboardSettingsLookupsTests`) في `beneficiaries/tests.py` تغطي `TC-F34` و`TC-F36` و`TC-F37` و`TC-S26` و`TC-S27` وظهور تبويب إدارة الحسابات للأدمن الرئيسي فقط.
- **التحقق:** `manage.py check` (0 issues)، و `manage.py test` (Ran 84 tests — OK).
- **Commit:** `feat(dashboard): add settings page shell and dynamic lookup CRUD/toggle (TASK-15)`

### [TASK-16] — تبويب تغيير كلمة المرور الشخصية

- **التاريخ:** 2026-12-18
- **ما تم إنجازه:** إضافة دالة `change_staff_password` في `beneficiaries/services.py` للتحقق من كلمة المرور الحالية وشرط الطول (8 أحرف على الأقل فقط — يقبل أرقاماً فقط) وتطابق التأكيد، وإضافة عرض ومسار `dashboard_password_change_view` على `/dashboard/settings/password/` في `beneficiaries/dashboard_views.py` و`beneficiaries/urls.py` مع إبقاء الجلسة مفتوحة عبر `update_session_auth_hash`. وتنفيذ نموذج تغيير كلمة المرور في تبويب `كلمة المرور` داخل `beneficiaries/templates/beneficiaries/dashboard/settings.html` مع عرض اسم المستخدم للقراءة فقط وربطه عبر `fetch` وCSRF. وإضافة 4 اختبارات (`DashboardSettingsPasswordChangeTests`) في `beneficiaries/tests.py` تغطي `TC-F38` و`TC-S28`.
- **التحقق:** `manage.py check` (0 issues)، و `manage.py test` (Ran 88 tests — OK).
- **Commit:** `feat(dashboard): add personal password change tab and session preservation (TASK-16)`

### [TASK-17] — تبويب إدارة حسابات المراجعين (صلاحية `.env` فقط) والاختبارات الشاملة

- **التاريخ:** 2026-12-18
- **ما تم إنجازه:** إضافة دالتي `create_reviewer_account` و`delete_reviewer_account` في `beneficiaries/services.py` (اسم المستخدم حرفان على الأقل وغير مكرر، كلمة المرور 8 أحرف على الأقل، صلاحية `is_staff=True` و`is_superuser=False`، ومنع حذف حساب `ADMIN_USERNAME`). وإضافة ديكوريتور `primary_admin_required` وعروض ومسارات `/dashboard/settings/accounts/create/` و`/dashboard/settings/accounts/<id>/delete/` في `beneficiaries/dashboard_views.py` و`beneficiaries/urls.py` مع إرجاع `403 Forbidden` لأي موظف غير الأدمن الرئيسي، وتحديث `dashboard_settings_view` لعرض حسابات المراجعين الأخرى فقط (باستبعاد `ADMIN_USERNAME`). وبناء واجهة تبويب `إدارة الحسابات` وربطها عبر `fetch` وCSRF في `beneficiaries/templates/beneficiaries/dashboard/settings.html`. وإضافة 4 اختبارات (`DashboardSettingsAccountsTests`) في `beneficiaries/tests.py` تغطي `TC-F35` و`TC-F39` و`TC-S29` و`TC-S30`.
- **التحقق:** `manage.py check` (0 issues)، و `manage.py test` (Ran 92 tests — OK).
- **Commit:** `feat(dashboard): add primary-admin reviewer account management and tests (TASK-17)`

### [TASK-18] — [تعديل] تحديث النماذج والترحيلات (الأبناء، جنس الفرد، ومرونة البيانات الأصلية)

- **التاريخ:** 2026-12-22
- **ما تم إنجازه:** إضافة `male_children_count` و`female_children_count` (`PositiveSmallIntegerField(null=True, blank=True)`) إلى `BaseFamilyData` (`Family`, `UpdateRequest`)، وإضافة `gender` (FK إلى `Gender` بـ `PROTECT` و`null=True, blank=True`) إلى `BaseMemberData` (`FamilyMember`, `UpdateRequestMember`)، وجعل `head_full_name` و`head_gender` و`marital_status` و`family_size` و`housing_status` قابلة للـ `null/blank` (مع بقاء `head_national_id` و`mobile_1` إلزاميين)، وتحديث `Family.__str__` لعرض `-` عند غياب الاسم. وإنشاء وتطبيق الترحيل `beneficiaries/migrations/0006_family_female_children_count_and_more.py`، وتحديث `seed_demo_data` بقيم الأبناء وجنس الأفراد، وإعادة بناء `db.sqlite3` التجريبية. وإضافة 3 اختبارات (`SchemaAmendmentModelTests`) في `beneficiaries/tests.py` للإضافة الدنيا بالهوية والجوال فقط، وحفظ الحقول الجديدة وحماية `Gender` بـ `PROTECT`، وتكرار `seed_demo_data` (idempotent). *(بدأ التنفيذ وكيل سابق وتوقف قبل التوثيق والـ commit، وتم التحقق منه واستكماله في هذه الجلسة.)*
- **التحقق:** `makemigrations --check` (No changes detected)، و`migrate` (0006 مطبق)، و`seed_demo_data` (ناجح ومتكرر)، و`manage.py check` (0 issues)، و`manage.py test` (Ran 95 tests — OK).
- **Commit:** `feat(models): add children counts, member gender, and relax Family fields (TASK-18)`

### [TASK-19] — [تعديل] تحديث واجهة المستفيد (`/review/`) والتحقق الخلفي (`services.py`)

- **التاريخ:** 2026-12-22
- **ما تم إنجازه:** إضافة `_parse_children_count` وتحقق `عدد الأبناء الذكور` و`عدد الأبناء الإناث` (إجباريان، أرقام صحيحة `>= 0`، ومجموعهما `<= عدد الأفراد`) داخل `parse_and_validate_review_submission` فقط في `beneficiaries/services.py` (دون المساس بمسار الأدمن المشترك `_parse_and_validate_family_base`)، وإضافة `الجنس` كحقل إجباري لكل فرد في `_parse_member_card` (من قيم `Gender` الفعالة). وتحديث `review.html` بإضافة حقلي الأبناء بجانب `عدد الأفراد`، وحقل `الجنس` في بطاقة الفرد الموجودة وفي قالب الإضافة الديناميكية، وإضافة خيار فارغ (`-- اختر ... --`) لقوائم `الجنس` و`الحالة الاجتماعية` و`وضع السكن` لرب الأسرة، واستخدام `default_if_none` لعدم ظهور `None` عند دخول أسرة مضافة ببيانات ناقصة. وتحديث بيانات الاختبارات القديمة بالحقول الإجبارية الجديدة، وإضافة 5 اختبارات (`ReviewAmendmentsTests`) تغطي `TC-F40` و`TC-F41` و`TC-F43` و`TC-S31` و`TC-S32` (الجزء الخاص بـ `/review/`؛ ظهور الجنس في نافذتي الأدمن ضمن TASK-20).
- **التحقق:** `manage.py check` (0 issues)، و `manage.py test` (Ran 100 tests — OK).
- **Commit:** `feat(review): add children counts and member gender with strict validation (TASK-19)`

### [TASK-20] — [تعديل] تحديث لوحة الأدمن (نافذتا المعاينة والمراجعة، وتخفيف إلزام الإضافة والتعديل)

- **التاريخ:** 2026-12-22
- **ما تم إنجازه:** إضافة معامل `strict` إلى `_parse_and_validate_family_base` و`required` إلى `_parse_date` في `beneficiaries/services.py`، وتمرير `strict=False` من `parse_and_validate_admin_family` بحيث يقتصر الإلزام في الأدمن على `رقم هوية رب الأسرة` (9 أرقام وفريد) و`رقم الجوال 1` (`05xxxxxxxx`)، مع بقاء التحقق من صحة أي قيمة مُدخلة (الجوال 2، عدد الأفراد، هوية الزوج، القوائم الفعالة، ومنع الجمع مع شهيد)، وبقاء واجهة المستفيد صارمة (`strict=True`). وإضافة `male_children_count` و`female_children_count` إلى `FAMILY_DIFF_FIELDS` و`gender` إلى `MEMBER_DIFF_FIELDS` لتظهر في الفروقات وتُرحَّل تلقائياً عبر `approve_update_request`. وفي `beneficiaries/dashboard_views.py`: دالتا `_name_or_empty` و`_code_or_empty` لمعالجة القيم الفارغة، وإضافة حقلي الأبناء وجنس الفرد إلى `_serialize_family_detail` و`_serialize_request_detail`. وتحديث `_table_section.html` لعرض `-` للقيم الفارغة، و`_family_modal.html` لإزالة الإلزام عن الحقول الاختيارية وإضافة خيار `-- غير محدد --`، و`index.html` و`requests.html` لعرض الأبناء وعمود `الجنس` للأفراد ومعالجة القيم الفارغة (مع إظهار `0` بدل `-`). وتحديث اختباري `TC-F29` للأدمن ونص `TC-F29` في `docs/TEST_CASES.md` بما يتوافق مع التعديل 3، وإضافة 3 اختبارات (`AdminAmendmentsTests`) تغطي `TC-F42` و`TC-S33` و`TC-S34`.
- **التحقق:** `manage.py check` (0 issues)، و `manage.py test` (Ran 103 tests — OK).
- **Commit:** `feat(dashboard): relax admin family validation and show new fields in modals (TASK-20)`

### [TASK-21] — [تعديل] اختبارات التعديلات الشاملة وتحديث التوثيق

- **التاريخ:** 2026-12-22
- **ما تم إنجازه:** مراجعة تغطية حالات اختبار التعديلات كاملة في `beneficiaries/tests.py`: `TC-F40` و`TC-F41` و`TC-F43` و`TC-S31` و`TC-S32` (`ReviewAmendmentsTests` — TASK-19)، و`TC-F42` و`TC-S33` و`TC-S34` (`AdminAmendmentsTests` — TASK-20)، و`SchemaAmendmentModelTests` للنماذج (TASK-18). وإضافة اختبار تكامل شامل (`AmendmentsEndToEndTests`) يمر بالمسار كاملاً: إضافة أسرة من الأدمن بالهوية والجوال فقط، ثم رفض حفظ المستفيد قبل استكمال الحقول، ثم حفظه بعدد أبناء `0` وفرد محدد الجنس، ثم ظهور الحقول الجديدة في فروقات الطلب وقبوله، وانتقال القيم إلى `Family` و`FamilyMember` ونافذة المعاينة.
- **التحقق:** `manage.py check` (0 issues)، و`makemigrations --check` (No changes detected)، و `manage.py test` (Ran 104 tests — OK) دون أي تراجع في اختبارات المراحل السابقة. التعديلات (TASK-18 إلى TASK-21) مكتملة والمشروع جاهز للانتقال للمرحلة الثالثة.
- **Commit:** `test(amendments): add end-to-end amendments flow and close TASK-21`

### [TASK-22] — إعدادات الإنتاج من متغيرات البيئة و`requirements.txt`

- **التاريخ:** 2026-12-22
- **ما تم إنجازه:** في `config/settings.py`: دالتا `_env_bool` و`_env_list`، وقراءة `DJANGO_DEBUG` (الافتراضي `False`) و`DJANGO_SECRET_KEY` و`DJANGO_ALLOWED_HOSTS` و`DJANGO_CSRF_TRUSTED_ORIGINS` (مفصولة بفواصل) من البيئة بعد `_load_dotenv`. المفتاح القديم أصبح `_DEV_SECRET_KEY` احتياطياً للتطوير فقط عند `DEBUG=True`، ويُرفع `ImproperlyConfigured` عند `DEBUG=False` وغياب المفتاح أو فراغه. عند `DEBUG=False` تُفعَّل `SESSION_COOKIE_SECURE` و`CSRF_COOKIE_SECURE` و`SECURE_SSL_REDIRECT` و`SECURE_PROXY_SSL_HEADER` و`SECURE_HSTS_SECONDS = 3600` و`SECURE_HSTS_INCLUDE_SUBDOMAINS`. وضبط `TIME_ZONE = "Asia/Gaza"` و`LANGUAGE_CODE = "ar"`. وأصبح `MAILERS` (الـ console backend) معرّفاً عند `DEBUG=True` فقط، لأن `check --deploy` في Django 6.1 يعطي خطأ `mail.E001` مع الـ console backend والمشروع لا يرسل بريداً. وتحديث `.env.example` بالمتغيرات الجديدة (بدون قيم سرية، مع `DJANGO_DEBUG=True`)، وإنشاء `requirements.txt` (`asgiref==3.13.0`, `Django==6.1.4`, `sqlparse==0.6.1`, `tzdata==2026.6`)، وتحديث قسم التشغيل المحلي في `README.md`. وإضافة 3 اختبارات (`ProductionSettingsTests`) تحمّل `settings.py` عبر `runpy` مع بيئة وهمية: `TC-F44` (غياب المفتاح في الإنتاج)، و`TC-S35` (الخيارات الآمنة والقوائم والمنطقة الزمنية واللغة)، واحتياطي مفتاح التطوير.
- **التحقق:** `manage.py check` (0 issues)، و`manage.py test` (Ran 107 tests — OK)، و`manage.py check --deploy` بمتغيرات إنتاج وهمية (`DJANGO_DEBUG=False`، مفتاح عشوائي مؤقت، نطاق `example-project.vercel.app`) بتحذير واحد متبقٍ: `security.W021` (`SECURE_HSTS_PRELOAD` غير مفعّل) — مقصود، لأن الإدراج في قائمة HSTS preload يخص النطاقات المملوكة ولا ينطبق على نطاق `*.vercel.app` المجاني، وقيمة HSTS المبدئية قصيرة عمداً.
- **ملاحظة للمستخدم:** يجب إضافة `DJANGO_DEBUG=True` إلى `.env` المحلي، وإلا سيعمل المشروع محلياً بوضع الإنتاج ويرفض التشغيل لغياب `DJANGO_SECRET_KEY`.
- **Commit:** `feat(settings): read production settings from env and add requirements.txt (TASK-22)`

### [TASK-23] — حماية تسجيل الدخول من التخمين (Login Lockout)

- **التاريخ:** 2026-12-22
- **ما تم إنجازه:** إضافة نموذج `LoginAttempt` (`key`, `failures`, `first_failure_at`, `locked_until`, `updated_at`) وفق `database/schema.md` (القسم 10) والترحيل `beneficiaries/migrations/0007_loginattempt.py`. إضافة `LOGIN_LOCKOUT_MAX_FAILURES = 5` و`LOGIN_LOCKOUT_IP_MAX_FAILURES = 20` و`LOGIN_LOCKOUT_MINUTES = 15` إلى `config/settings.py`. وفي `beneficiaries/services.py`: `get_client_ip`، ومفاتيح العداد (`ben-id:` و`staff-user:` بأحرف صغيرة و`ip:`)، و`is_login_locked` و`record_login_failure` و`reset_login_failures` و`get_login_locked_message` (رسالة PRD بعدد الدقائق من الإعدادات). عداد المعرّف للمحاولات المتتالية، وعداد الـ IP خلال نافذة 15 دقيقة، والتحديث داخل `transaction.atomic` مع `select_for_update`، وبعد انتهاء القفل يبدأ العد من جديد. تطبيق القفل في `login_view` و`dashboard_login_view` قبل التحقق من البيانات. تُحسب كمحاولة فاشلة: الجوال الخاطئ، والهوية غير الموجودة، ومحاولة الزوج/الزوجة، وكلمة المرور الخاطئة أو حساب غير موظف. أخطاء الصيغة (هوية ليست 9 أرقام أو حقول فارغة) لا تُحسب لأنها لا تختبر بيانات دخول. الدخول الناجح يصفّر عداد المعرّف فقط (وفق `docs/PRD.md` القسم 7.3)، ويبقى عداد الـ IP في نافذته حتى لا يصفّره المهاجم بحساب صحيح واحد. وإضافة 10 اختبارات (`LoginLockoutTests`) تغطي `TC-F45` (ومحاولات الزوج) و`TC-F46` (ومعها انتهاء النافذة وعدم تأثر IP آخر) و`TC-F47` و`TC-S36` (للواجهتين) وقابلية ضبط الحدود بـ `override_settings` واستخراج الـ IP، مع تقديم الوقت عبر `patch` على `timezone.now` دون `sleep`.
- **سلوك Vercel مع `X-Forwarded-For`:** حسب توثيق Vercel الرسمي (`https://vercel.com/docs/headers/request-headers`، آخر تحديث 2026-11-20)، يحمل `X-Forwarded-For` عنوان IP العام للعميل، ويكتب Vercel فوق هذه الترويسة ولا يمرر عناوين خارجية لمنع انتحال الـ IP. لذلك أخذ أول قيمة منها آمن على Vercel، وعند غيابها (محلياً) يُستخدم `REMOTE_ADDR`.
- **التحقق:** `makemigrations --check` (No changes detected)، و`migrate` (0007 مطبق محلياً)، و`manage.py check` (0 issues)، و`manage.py test` (Ran 117 tests — OK) دون تراجع في اختبارات الدخول السابقة (`TC-F01` إلى `TC-F04`، `TC-S11`).
- **Commit:** `feat(auth): add login lockout by identifier and IP (TASK-23)`

### [TASK-24] — حماية أوامر التطوير في الإنتاج

- **التاريخ:** 2026-12-22
- **ما تم إنجازه:** في `beneficiaries/management/commands/seed_demo_data.py` يفحص `handle` قيمة `settings.DEBUG` أولاً، ويرفع `CommandError` برسالة عربية واضحة عند `DEBUG=False` قبل أي قراءة أو كتابة. ونُقلت الكتابة إلى دالة `_seed` داخل `transaction.atomic`. أما `create_initial_admin` فلم يتغير، ويعمل عند `DEBUG=False`. وأُضيف اختباران إلى `SeedDemoDataCommandTests`: `TC-F48` (رفض الأمر وعدم كتابة أي أسرة أو فرد أو طلب) و`TC-S37` (إنشاء الأدمن عند `DEBUG=False`). ولأن مشغّل اختبارات Django يفرض `DEBUG=False` دائماً، أُضيف `@override_settings(DEBUG=True)` إلى اختبارات `seed_demo_data` القائمة (`SeedDemoDataCommandTests` و`test_seed_demo_data_populates_new_fields_idempotently`).
- **التحقق:** `manage.py check` (0 issues)، و`manage.py test` (Ran 119 tests — OK)، وتشغيل `seed_demo_data` يدوياً مع `DJANGO_DEBUG=False` ومفتاح مؤقت رُفض برسالة الخطأ.
- **Commit:** `feat(commands): block seed_demo_data when DEBUG is False (TASK-24)`

### [TASK-25] — دعم Postgres (Neon) والملفات الثابتة

- **التاريخ:** 2026-12-23
- **ما تم إنجازه:** تثبيت `psycopg[binary]==3.3.10` و`dj-database-url==3.2.0` و`whitenoise==6.12.0` داخل `venv` وإضافتها إلى `requirements.txt`. في `config/settings.py`: عند وجود `DATABASE_URL` تُستخدم Postgres عبر `dj_database_url.parse(..., conn_max_age=0, ssl_require=True)`، وإلا SQLite المحلية. وإضافة `WhiteNoiseMiddleware` بعد `SecurityMiddleware` مباشرة، و`STATIC_ROOT = BASE_DIR / "staticfiles"`، و`STORAGES` بتخزين `CompressedManifestStaticFilesStorage`. وإضافة `DATABASE_URL=` (فارغ) إلى `.env.example`. وإضافة 3 اختبارات `TC-S38` إلى `ProductionSettingsTests` (SQLite بدون الرابط، وPostgres مع رابط وهمي و`sslmode=require` و`CONN_MAX_AGE=0`، وترتيب الـ middleware والتخزين).
- **التوافق:** Django 6.1.4 يتطلب `psycopg >= 3.1.12` (المثبّت 3.3.10). `dj-database-url` 3.2.0 يعلن دعم Django 6.1. `whitenoise` 6.12.0 يعلن دعم Django حتى 6.0 فقط، لكن `collectstatic` (130 ملفاً، 390 بعد المعالجة) والاختبارات نجحت على 6.1.4 دون مشاكل.
- **التحقق:** `collectstatic --noinput` ناجح محلياً (`staticfiles/` مستثنى في `.gitignore`)، و`manage.py check` (0 issues)، و`manage.py test` على SQLite دون `DATABASE_URL` (Ran 122 tests — OK)، و`check --deploy` بمتغيرات وهمية (يبقى `security.W021` فقط كما في TASK-22).
- **Commit (الجزء البرمجي):** `feat(settings): add Postgres via DATABASE_URL and whitenoise static files (TASK-25)`
- **التجربة على Neon (2026-12-23):** أنشأ المستخدم مشروع Neon (منطقة AWS Frankfurt) وفرع `dev` (مع تعطيل الحذف التلقائي)، ووضع الرابط المجمّع في `.env` المحلي. وبموافقته: الاتصال يعمل عبر مضيف `-pooler` (PostgreSQL 18)، و`migrate` طبّق كل الترحيلات حتى `0007_loginattempt`، و`create_initial_admin` أنشأ حساب الأدمن الرئيسي، و`seed_demo_data` أنشأ 5 أسر تجريبية. وبسكربت تحقق عبر `django.test.Client` على فرع `dev`: دخول المستفيد وصفحة `/review/` (200)، وحفظ طلب بحالة `قيد المراجعة`، ودخول الأدمن ولوحته (200)، وتفعيل قفل الدخول بعد 5 محاولات (مسار `select_for_update` على Postgres)، وتقديم ملف ثابت عبر `whitenoise` (200). ثم حُذف الطلب التجريبي وسجلات `LoginAttempt` الناتجة عن التحقق (`TC-S38`).
- **التحقق النهائي:** `manage.py test` على SQLite مع `DATABASE_URL` فارغ (Ran 122 tests — OK)، فالاختبارات لا تحتاج إنترنت.
- **ملاحظة للمستخدم:** إعادة `.env` إلى SQLite بتعليق سطر `DATABASE_URL` (إضافة `#` في بدايته) بعد انتهاء التجربة، أو إبقاؤه عند الحاجة للعمل على فرع `dev`.
- **Commit:** `docs(progress): record Neon dev verification and close TASK-25`

### [TASK-26] — إعداد Vercel ونشر تجريبي على فرع `dev`

- **التاريخ:** 2026-12-23
- **قراءة التوثيق الرسمي (2026-12-23):** Django يُكتشف تلقائياً على Vercel من `manage.py` (ثم `WSGI_APPLICATION`)، ويُشغَّل `collectstatic` تلقائياً وقت البناء عند وجود `STATIC_ROOT`، فلا حاجة إلى `vercel.json` أو أمر بناء. Python 3.13 مدعوم (الافتراضي 3.12). الـ CLI يرفع مجلد المشروع كاملاً عدا قائمة افتراضية لا تشمل `.env`، و`.vercelignore` هو آلية الاستثناء الموثقة. وأول نشر لمشروع جديد يكون Production دائماً.
- **ما تم إنجازه (الكود، commit `bf412c8`):** `.python-version` (`3.13`)، و`.vercelignore` بأسلوب allowlist (يرفع `beneficiaries/` و`config/` و`manage.py` و`requirements.txt` و`.python-version` فقط، فلا تُرفع `.env` و`.env.local` و`db.sqlite3` و`DB-in-Excel/`)، وإضافة `VERCEL_URL` و`VERCEL_BRANCH_URL` و`VERCEL_PROJECT_PRODUCTION_URL` تلقائياً إلى `ALLOWED_HOSTS` و`CSRF_TRUSTED_ORIGINS` (لأن كل نشر Preview يأخذ رابطاً جديداً) مع اختبار لها.
- **خطوات المستخدم:** تثبيت Vercel CLI (`69.8.0`)، وإنشاء حساب Hobby، و`vercel login` و`vercel link` (المشروع `mushahara-aid`، دون ربط GitHub)، وإرجاع تعديل `vercel link` على `.gitignore`. وإضافة المتغيرات لبيئتي Production وPreview: `DJANGO_SECRET_KEY` (جديد، Sensitive) و`DATABASE_URL` (فرع Neon `dev`، Sensitive) و`DJANGO_DEBUG=False` و`ADMIN_USERNAME`، مع إبقاء خيار System Environment Variables مفعّلاً. ولم تُضف `ADMIN_PASSWORD` و`ADMIN_EMAIL` (يُستخدمان فقط في `create_initial_admin` محلياً).
- **النشر:** بموافقة المستخدم، `vercel deploy` من جهازه بعد مراجعة قائمة الملفات المرفوعة (41 ملفاً). ولأنه أول نشر صار Production على `https://mushahara-aid.vercel.app`، متصلاً بفرع Neon `dev` (بيانات تجريبية فقط). ستُستبدل متغيرات Production بفرع `production` في `TASK-28`.
- **التحقق على الرابط الحي (عبر HTTPS):** تحويل `http` إلى `https` (308)، وصفحة دخول المستفيد (200، RTL) مع HSTS (`max-age=3600`) وكوكي CSRF آمن، وملف ثابت (200)، وصفحة 404 دون صفحة Debug، ودخول المستفيد وفتح `/review/` وحفظ طلب بحالة `قيد المراجعة`، وقفل الدخول بعد 5 محاولات خاطئة، ودخول الأدمن ولوحته مع ظهور الأسر التجريبية. وبقي على فرع `dev` طلب تجريبي واحد بحالة `قيد المراجعة` للأسرة `100000001`.
- **التحقق المحلي:** `manage.py test` على SQLite (Ran 123 tests — OK).
- **Commit:** `docs(progress): record Vercel deployment and close TASK-26`

### [TASK-27] — أمر استيراد ملف الإكسل (`import_excel`)

- **التاريخ:** 2026-12-27
- **ما تم إنجازه:** قراءة بنية `DB-in-Excel/DBinExcel.xlsx` بوضع القراءة فقط (`read_only=True, data_only=True`) دون شيت `الاعدادات`، واعتماد خريطة الأعمدة وقرارات المستخدم (موثقة في `docs/PRD.md` القسم 7.6). تثبيت `openpyxl==3.1.5` (مع `et-xmlfile==2.0.0`) وإضافتهما إلى `requirements.txt`، وإضافة `logs/` إلى `.gitignore`. إنشاء `beneficiaries/management/commands/import_excel.py` بخيارات `--dry-run` و`--log-dir`، داخل `transaction.atomic` (وضع التجربة يتراجع عن كل شيء في النهاية). وإضافة `ImportExcelCommandTests` (9 اختبارات) تولّد ملف إكسل وهمياً في مجلد مؤقت (`TC-F49` إلى `TC-F53` و`TC-S39` إلى `TC-S42`).
- **`--dry-run` على الملف الحقيقي (SQLite محلياً):** 959 أسرة، و128 فرداً، و28 تحديثاً على سجل رب الأسرة/الزوج (شهداء هم أزواج/زوجات رب الأسرة)، و3 صفوف مرفوضة، و3 متخطاة، و6 تحذيرات. لم يُحفظ شيء. الـ log في `logs/` (محلي، غير متتبَّع).
- **التحقق:** `manage.py check` (0 issues)، و`manage.py test` على SQLite (Ran 132 tests — OK).
- **ملاحظة بيئة:** عُلِّق سطر `DATABASE_URL` في `.env` قبل الاختبارات والتجربة، فتعمل محلياً على SQLite.
- **مراجعة المستخدم للـ log (2026-12-27):** اعتمد رفض الصفوف الثلاثة، واستيراد اسم الزوج/ة مع تخطي هويته غير الصالحة، وتخطي الجوال 2 غير الصالح، وتخطي اليتيم المكرر، واستيراد الشهيد بدون تاريخ غير مفهوم. وقرر استبعاد الأسرة **كاملة** إذا كان رب الأسرة نفسه مسجلاً في شيت الشهداء، فأُضيفت هذه القاعدة إلى الأمر مع اختبار لها (Ran 133 tests — OK).
- **الاستيراد الفعلي المحلي (SQLite):** 958 أسرة، و125 فرداً، و28 تحديثاً على سجل الزوج/ة، و4 أسر مرفوضة، و6 صفوف فرعية متخطاة (منها 3 أيتام من الأسرة المستبعدة)، و6 تحذيرات. وكتب الوكيل (بطلب المستخدم) تقريراً محلياً بالصفوف المرفوضة والمتخطاة وبياناتها الكاملة في `DB-in-Excel/` (مستثنى من Git). ولاحظ الوكيل أن صفي الأيتام المتخطيين يحملان هوية طفل آخر مستورد باسم مختلف، فقد تكون الهوية مكتوبة خطأً.
- **الاعتماد (2026-12-27):** فحص المستخدم النتائج في لوحة الأدمن المحلية واعتمدها، فأُغلقت المهمة. وصفّا الأيتام المتخطيان (هوية مكررة باسم مختلف) يبقيان للمستخدم لتصحيحهما أو إضافتهما يدوياً.
- **Commits:** `feat(import): add import_excel command with dry-run and log file (TASK-27)`، و`feat(import): skip the whole family when the head is listed as a martyr (TASK-27)`، و`docs(progress): close TASK-27 after the local import was approved`

### [TASK-28] — النشر الفعلي على الإنتاج وتوثيق التشغيل والنسخ الاحتياطي

- **التاريخ:** 2026-12-27
- **التوثيق الرسمي (2026-12-27):** Neon (`backup-pg-dump`، و`migrate-from-postgres`، و`history-window`) وVercel CLI (`deploy`، و`redeploy`، و`promote`). أهم النقاط: `pg_dump`/`pg_restore` بالرابط المباشر لا المجمّع، وإصدارهما مساوٍ لإصدار الخادم أو أحدث، ونافذة الاسترجاع الفوري في الخطة المجانية 6 ساعات فقط.
- **قاعدة الإنتاج (بموافقة المستخدم):** أنشأ المستخدم فرع `production` في Neon ووضع رابطه المجمّع في `.env` مؤقتاً. الفحص قبل التشغيل: PostgreSQL 18.7، والفرع فارغ (0 جداول). ثم `migrate` (كل الترحيلات حتى `0007_loginattempt`)، و`create_initial_admin` (حساب الأدمن الرئيسي)، و`import_excel --dry-run` بنفس أرقام الاستيراد المحلي المعتمد، ثم الاستيراد الفعلي: 958 أسرة، و125 فرداً، و28 تحديثاً على سجل الزوج/ة، و4 أسر مرفوضة، و6 صفوف متخطاة، و6 تحذيرات. والتحقق بعده: 958 أسرة و125 فرداً و0 طلبات وحساب موظف واحد. ولم يُشغَّل `seed_demo_data`.
- **Vercel (المستخدم):** غيّر متغيرات Production فقط: `DJANGO_SECRET_KEY` جديد مختلف عن Preview، و`DATABASE_URL` لفرع `production`. وبقيت Preview على فرع `dev`.
- **النشر (بموافقة المستخدم):** راجع الوكيل قائمة الملفات المرفوعة (42 ملفاً، دون `.env` أو قواعد بيانات أو إكسل أو logs أو روابط حقيقية). وشغّل المستخدم `vercel deploy --prod` من طرفيته. فشلت المحاولة الأولى بـ `fetch failed` (انقطاع شبكة متقطع)، ونجحت بعد ضبط `NODE_OPTIONS=--dns-result-order=ipv4first`، فصار النشر على `https://mushahara-aid.vercel.app`.
- **`TC-S43`:** فحص الوكيل: تحويل `http` إلى `https` (308)، وصفحة دخول المستفيد (200، RTL) مع HSTS وكوكي CSRF آمن، وملف ثابت (200 `text/css`)، وصفحة 404 دون Debug، وصفحة دخول الأدمن (200)، وتحويل `/dashboard/` بدون دخول إلى صفحة الدخول. وفحص المستخدم: ظهور البيانات الحقيقية في لوحة الأدمن، وإضافة أسرة تجريبية، وتقديم طلب وقبوله من لوحة الأدمن.
- **التوثيق:** إنشاء `docs/DEPLOYMENT.md` (المتغيرات بدون قيم، وتشغيل الأوامر على Neon، والنشر وإعادة النشر والتراجع، وقائمة `TC-S43`، والنسخ الاحتياطي بـ `pg_dump` إلى `backups/`، والاسترجاع).
- **ملاحظات للمستخدم:**
  - الأسرة التجريبية التي أُضيفت على الإنتاج تبقى حتى يحذفها المستخدم من لوحة الأدمن.
  - `pg_dump` المثبّت على جهاز المستخدم إصداره 17 وخادم Neon 18.7، فتلزم أدوات العميل للإصدار 18 قبل أول نسخة احتياطية. *(حُلَّت في 2026-12-28، انظر نقاط التوقف.)*
- **إعادة البيئة المحلية:** عُلِّق سطر `DATABASE_URL` في `.env` (SQLite).
- **التحقق المحلي:** `manage.py check` (0 issues)، و`manage.py test` على SQLite (Ran 133 tests — OK).
- **Commit:** `docs(deploy): add DEPLOYMENT.md and close TASK-28 after the production deploy`

### [TASK-29] — [تعديل 4] حقل `تاريخ ميلاد رب الأسرة` (محلياً)

- **التاريخ:** 2026-12-27
- **النموذج والترحيل:** إضافة `head_birth_date` (`DateField(null=True, blank=True)`) إلى `BaseFamilyData`، والترحيل `0008_head_birth_date` (يضيف العمود إلى `Family` و`UpdateRequest` فقط، وحُوِّل إلى `LF`)، وطُبِّق على SQLite المحلية.
- **واجهة المستفيد:** الحقل بعد `الجنس` في `review.html` (`type="date"`، إجباري). والتحقق الخلفي في `_parse_and_validate_family_base` عبر `_parse_date` (إجباري في `/review/`، تاريخ صالح، `<= اليوم`)، ويُحفظ في `UpdateRequest` ويُسترجع عند إعادة فتح الصفحة.
- **لوحة الأدمن:** يظهر في نافذة المعاينة (أو `-`)، وحقل اختياري في نموذج الإضافة/التعديل (لا يُقبل تاريخ في المستقبل)، ويظهر في نافذة مراجعة الطلب. وأُضيف إلى `FAMILY_DIFF_FIELDS` فيظهر في الـ Diff ويُنسخ إلى `Family` عند القبول. ولم يُضف إلى جدول الأسر الرئيسي.
- **البيانات التجريبية:** تواريخ ميلاد وهمية للأسر التجريبية في `seed_demo_data` (وتاريخ مختلف في أحد الطلبات لإظهار الفرق في الـ Diff).
- **الاختبارات:** فئة `HeadBirthDateAmendmentTests` (9 اختبارات، حالات الفشل أولاً: `TC-F54` إلى `TC-F56` ثم `TC-S44` إلى `TC-S46`). وأُضيف `head_birth_date` إلى طلبات `/review/` في الاختبارات السابقة لأن الحقل صار إجبارياً.
- **لم يتغير:** `import_excel`.
- **التحقق:** `manage.py check` (0 issues)، و`manage.py test` على SQLite (Ran 142 tests — OK).
- **Commit:** `feat(amendment-4): add the head-of-family birth date field (TASK-29)`

### [TASK-30] — [تعديل 4] تطبيق الترحيل على Neon ونشر التعديل على الإنتاج

- **التاريخ:** 2026-12-28
- **النسخة الاحتياطية قبل الترحيل:** `backups/aid_20261228_1407.dump` (من محادثة مستقلة، انظر نقاط التوقف). تحقق الوكيل منها: `pg_restore --list` (`Dumped from` و`Dumped by` الإصدار 18.7، و20 جدولاً ببياناتها)، ولا أخطاء في سجلها، و`git check-ignore` يؤكد استثناءها.
- **فرع `dev` (بموافقة المستخدم):** وضع المستخدم الرابط المجمّع في `.env`. الفحص قبل التشغيل: PostgreSQL 18.7، و12 أسرة، والترحيل الوحيد المعلّق `0008_head_birth_date`. بعد `migrate`: 12 أسرة و5 طلبات، و`head_birth_date` فارغ للجميع.
- **فرع `production` (بموافقة المستخدم):** بعد تبديل الرابط، الفحص قبل التشغيل: 958 أسرة و125 فرداً و0 طلبات (مطابق للنسخة الاحتياطية)، والترحيل الوحيد المعلّق `0008`. بعد `migrate`: نفس الأعداد دون تغيير، و`head_birth_date` فارغ للجميع.
- **إعادة البيئة المحلية:** علّق المستخدم سطر `DATABASE_URL`، وتحقق الوكيل أن الاتصال `sqlite`.
- **`git push` (بموافقة المستخدم):** بعد عرض قائمة الملفات (18 ملفاً، دون أسرار أو بيانات حقيقية): `ef578c3..0ea93bf` على `origin/main`.
- **النشر:** راجع الوكيل `.vercelignore` (43 ملفاً متتبَّعاً = 42 السابقة + `0008_head_birth_date.py`). وشغّل المستخدم `vercel deploy --prod` من طرفيته: جاهز في 22 ثانية ومربوط على `https://mushahara-aid.vercel.app`.
- **`TC-S47`:** فحص الوكيل عبر HTTPS: تحويل `http` إلى `https` (308)، وصفحة دخول المستفيد (200، RTL)، وصفحة دخول الأدمن (200)، وتحويل `/dashboard/` و`/review/` بدون دخول، وصفحة 404 دون Debug. وعدد الأسر لم يتغير بعد الترحيل (958). والفحص اليدوي للحقل في `/review/` وفي نافذتي المعاينة ومراجعة الطلب أكّده المستخدم.
- **Commit:** `docs(progress): close TASK-30 after the production migration and deploy`

### [TASK-38] — [تعديل 6] تعليمات المستفيد والهيدر والفوتر ورقم المسؤول

- **التاريخ:** 2026-12-28
- **الدافع:** قبل مهام الحماية، طلب المستخدم أن تكون واجهة المستفيد واضحة لأي شخص مهما كانت خبرته (عدم إضافة الأبناء الأصحاء كأفراد، والانتباه لصحة البيانات، وحالة تعدد الزوجات)، دون ازدحام الصفحة.
- **قرارات المستخدم:** الرقم من متغير البيئة `ADMIN_CONTACT_PHONE` (المستودع عام) ويُعرض كنص فقط، والهيدر "إغاثية المشاهرة"، وصفحتا المستفيد فقط. وفي تعدد الزوجات كل زوجة أسرة مستقلة هي ربّتها والزوج في خانة الزوج عند كل واحدة (يدعمه `spouse_national_id` غير الفريد دون تغيير القاعدة).
- **الإعداد:** `ADMIN_CONTACT_PHONE` في `settings.py` و`.env.example`، ويُمرَّر لسياق `login_view` و`review_view` فقط.
- **القوالب:** بلوكا `site_header` و`site_footer` فارغان في `base.html` مع أنماط الهيدر والفوتر والتلميحات، وقالبان جزئيان `_public_header.html` و`_public_footer.html` (الفوتر لا يظهر إذا كان الرقم فارغاً). صفحة الدخول: بطاقة تعليمات من 4 أسطر فوق النموذج. صفحة المراجعة: ملخص قابل للطي (مفتوح عند `لم يُرسل` و`مرفوض`، مطوي عند `قيد المراجعة`، ولا يظهر عند `تم قبوله`)، وتلميحات تحت قسم الزوج/الزوجة وقسم الأفراد وحقل الجوال 1، والرقم داخل رسالة القبول.
- **تعديل أثناء التنفيذ:** الملخص كان يظهر في الحالات الأربع، فكسر اختباراً سابقاً يتحقق من غياب نص "حفظ وإرسال للمراجعة" في الحالة المقبولة. أُخفي الملخص عند القبول لأن الصفحة للقراءة فقط، وحُدّث `PRD` و`TC-S56`.
- **الاختبارات:** فئة `BeneficiaryUiAmendmentTests` (5 اختبارات، حالات الفشل أولاً: `TC-F71` و`TC-F72` ثم `TC-S55` و`TC-S56`).
- **المعاينة:** صفحتا الدخول والمراجعة محلياً على عرض الجوال (375px) وسطح المكتب ببيانات تجريبية ورقم وهمي.
- **التحقق:** `manage.py check` (0 issues)، و`manage.py test` على SQLite (Ran 147 tests — OK).
- **توثيق لاحق:** المتغير في جدولي `docs/DEPLOYMENT.md` (القسم 2) و`docs/PRD.md` (7.2) وفي `README.md`، وبند فحص الهيدر والفوتر في قائمة فحص ما بعد النشر، وملاحظة "لا تغيير في القاعدة" في `database/schema.md` (القسم 11)، وملخص تعديل 5 المخطط في `README.md`.
- **النشر (2026-12-28):** أضاف المستخدم `ADMIN_CONTACT_PHONE` إلى Vercel (Production وPreview)، وشغّل `vercel deploy --prod` من طرفيته (لا ترحيلات). وأكّد أن الهيدر والتعليمات ورقم الجوال تظهر على الإنتاج. ثم `git push` بموافقته.
- **Commit:** `feat(amendment-6): add beneficiary instructions, header, footer and admin contact (TASK-38)`

### [TASK-31] — [تعديل 5] مدة الجلسات ومنع عرض الصفحات بعد الخروج

- **التاريخ:** 2026-12-28
- **الإعدادات (`config/settings.py`):** `SESSION_EXPIRE_AT_BROWSER_CLOSE = True` (كوكي جلسة دون `Expires`/`Max-Age`)، و`BENEFICIARY_SESSION_IDLE_SECONDS = 30 * 60`، و`STAFF_SESSION_IDLE_SECONDS = 8 * 60 * 60`.
- **Middleware جديد (`beneficiaries/middleware.py` — `SessionIdleTimeoutMiddleware`، بعد `MessageMiddleware`):** يحفظ وقت آخر طلب في الجلسة (`last_activity`) بعد كل طلب لصاحب جلسة (مستفيد أو طاقم). إذا تجاوز الفارق المهلة ينهي الجلسة كلها (`logout`) ويضيف رسالة *"انتهت الجلسة بسبب عدم النشاط، يرجى تسجيل الدخول مرة أخرى"*، ثم يتولى فحص الدخول في الـ view الإعادة إلى `/` أو `/dashboard/login/`. وجلسة فيها مفتاح المستفيد تأخذ مهلة المستفيد (الأقصر).
- **ذاكرة المتصفح:** كل استجابات `/review/` و`/dashboard/` (HTML وJSON والتحويلات) تحمل `Cache-Control: max-age=0, no-cache, no-store, must-revalidate, private` عبر `add_never_cache_headers`.
- **القوالب:** صفحتا الدخول (المستفيد والأدمن) تعرضان رسائل `messages` لتظهر رسالة انتهاء الجلسة.
- **الاختبارات:** فئة `SessionIdleTimeoutTests` (7 اختبارات، حالات الفشل أولاً: `TC-F57` إلى `TC-F60` ثم `TC-S48`، مع حالتين مساندتين: طاقم خامل أقل من 8 ساعات يبقى داخلاً، وصفحة الدخول لا تحمل `no-store`). الوقت يُحاكى بـ `patch` على `time.time` في الـ middleware.
- **التحقق:** `manage.py check` (0 issues)، و`manage.py test` على SQLite (Ran 154 tests — OK).
- **ملاحظة:** الجلسات المفتوحة قبل النشر لا تحمل `last_activity`، فتُعامل كنشطة عند أول طلب ثم تخضع للمهلة. النشر مع بقية مهام تعديل 5 في `TASK-37`.
- **Commit:** `feat(amendment-5): end idle sessions and stop caching private pages (TASK-31)`

### [TASK-32] — [تعديل 5] تجديد مفتاح الجلسة وفصل الجلسات وتسجيل الخروج بـ POST

- **التاريخ:** 2026-12-28
- **دخول المستفيد (`login_view`):** عند النجاح يُستدعى `logout(request)` قبل حفظ `beneficiary_family_id`، فيُنهي أي جلسة طاقم ويُنشئ مفتاح جلسة جديداً (منع تثبيت الجلسة).
- **دخول الطاقم (`dashboard_login_view`):** `request.session.flush()` قبل `login()` بدل حذف مفتاح المستفيد فقط، وأُزيل استيراد `SESSION_FAMILY_KEY` غير المستخدم.
- **الخروج:** `logout_view` و`dashboard_logout_view` بـ `@require_POST` (طلب `GET` يرجع `405` دون إنهاء الجلسة). القوالب كانت ترسل `POST` أصلاً، وعُدّل اختبار `TC-F60` الذي كان يطلب `/dashboard/logout/` بـ `GET`.
- **الاختبارات:** فئة `SessionSeparationAndLogoutTests` (5 اختبارات، حالات الفشل أولاً: `TC-F61` و`TC-F62` (اتجاهان) و`TC-F63` ثم `TC-S49`). تحقق الوكيل أن `TC-F61` و`TC-F62` (دخول المستفيد فوق جلسة طاقم) و`TC-F63` تفشل على الكود القديم قبل الإصلاح.
- **التحقق:** `manage.py check` (0 issues)، و`manage.py test` على SQLite (Ran 159 tests — OK).
- **Commit:** `feat(amendment-5): rotate session on login, separate sessions and POST-only logout (TASK-32)`

### [TASK-33] — [تعديل 5] حدود المدخلات (عدد بطاقات الأفراد وأطوال الحقول)

- **التاريخ:** 2026-12-29
- **`services.py`:** ثوابت `MAX_MEMBER_CARDS = 30` و`MAX_NAME_LENGTH = 150` و`MAX_NOTES_LENGTH = 1000`، ودالة `_check_max_length` تضيف خطأ تحقق بصيغة *"<الحقل>: يجب ألا يزيد عن N حرفاً."*.
  - `member_count` أكبر من 30 يُرفض برسالة *"لا يمكن إضافة أكثر من 30 فرداً في الطلب."* **قبل** حلقة البطاقات (لا تُحلَّل أي بطاقة).
  - أطوال الأسماء (رب الأسرة، الزوج/الزوجة، الفرد) والأوصاف (إصابة وحالة خاصة لرب الأسرة والزوج/الزوجة والأفراد) تُفحص في الدالة المشتركة، فتشمل واجهة المستفيد ونماذج إضافة/تعديل الأسرة في لوحة الأدمن (خطأ `400` برسالة بدل `500` على Postgres).
  - `reject_update_request` ترفض ملاحظة رفض أطول من 1000 حرف (`ValidationError` تعيدها الـ view كـ `400`) قبل قفل الطلب.
- **القوالب:** `maxlength="150"` لحقول الأسماء و`maxlength="1000"` للأوصاف في `review.html` (بما فيها قالب بطاقة الفرد الجديدة) و`_family_modal.html` وملاحظة الرفض في `_request_modal.html`. وزر "إضافة فرد" يمنع تجاوز 30 بطاقة برسالة (`max_member_cards` من السياق).
- **الاختبارات:** فئة `InputLimitsTests` (5 اختبارات، حالات الفشل أولاً: `TC-F64` (31 و20000 مع التحقق أن تحليل البطاقات لم يُستدعَ) و`TC-F65` و`TC-F66` ثم `TC-S50` (30 بطاقة وأسماء 150 حرفاً)، وفحص وجود `maxlength`).
- **التحقق:** `manage.py check` (0 issues)، و`manage.py test` على SQLite (Ran 164 tests — OK). تحقق الوكيل أن اختبارات الفشل تفشل على الكود القديم قبل الإصلاح.
- **Commit:** `feat(amendment-5): limit member cards and field lengths (TASK-33)`

### [TASK-34] — [تعديل 5] تعطيل لوحة Django الافتراضية (`/admin/`)

- **التاريخ:** 2026-12-29
- **`config/urls.py`:** إزالة مسار `admin/` واستيراد `django.contrib.admin`، فيرجع `/admin/` و`/admin/login/` الخطأ `404`. بقي التطبيق `django.contrib.admin` في `INSTALLED_APPS` دون تغيير (لا تغيير في هيكل قاعدة البيانات أو الترحيلات).
- **`docs/DEPLOYMENT.md`:** قسم *"إعادة تعيين كلمة مرور مراجع نسيها"*: حذف الحساب وإنشاؤه من جديد في `/dashboard/settings/`، أو أمر `changepassword` من جهاز المستخدم ثم إعادة `.env` إلى SQLite.
- **الاختبارات:** فئة `DjangoAdminDisabledTests` (3 اختبارات، حالات الفشل أولاً: `TC-F67` لطلبات `GET` على `/admin/` و`/admin/login/` ولطلب `POST` بدخول صحيح لا يُنشئ جلسة، ثم `TC-S51`: دخول الطاقم إلى `/dashboard/` وصفحة الإعدادات يعمل).
- **التحقق:** `manage.py check` (0 issues)، و`manage.py test` على SQLite (Ran 167 tests — OK). وتحقق الوكيل أن الاختبارات الثلاثة تفشل على الكود القديم (مع مسار `admin/`).
- **Commit:** `feat(amendment-5): disable the default Django admin (TASK-34)`

### [TASK-35] — [تعديل 5] الحد اليومي لقفل تسجيل الدخول

- **التاريخ:** 2026-12-29
- **`config/settings.py`:** `LOGIN_DAILY_MAX_FAILURES = 10` و`LOGIN_DAILY_LOCKOUT_HOURS = 24`.
- **`beneficiaries/services.py`:** مفتاح يومي مستقل `daily:<مفتاح المعرّف>` في `LoginAttempt` (لا تغيير في هيكل قاعدة البيانات): تُعدّ الفشلات خلال 24 ساعة من أول فشل، وعند بلوغ 10 يُقفل المعرّف حتى انقضاء 24 ساعة من أول فشل. رسالة القفل اليومي (`get_login_daily_locked_message`)، والدالة `get_login_lock_error` تفحص القفل اليومي أولاً ثم قفل الـ15 دقيقة وقفل الـ IP. `reset_login_failures` يحذف العدادين (المتتالي واليومي). قواعد 7.3 الحالية لم تتغير.
- **`views.py` و`dashboard_views.py`:** واجهتا الدخول تستخدمان `get_login_lock_error`.
- **الاختبارات:** 7 اختبارات جديدة في `LoginLockoutTests` (حالات الفشل أولاً: `TC-F68` للمستفيد مع نفس الرسالة للهوية غير الموجودة، و`TC-F69` للطاقم، وقابلية ضبط القيم، ثم `TC-S52`: الدخول بعد 24 ساعة، والفشلات الموزعة على أكثر من يوم لا تقفل، والدخول الناجح يصفّر العداد اليومي في الواجهتين).
- **مشكلة وحلها:** فشل اختباران في أول تشغيل لأنهما أرسلا 8 فشلات متتالية فاشتغل قفل الـ5 المتتالية قبل الحد اليومي؛ عُدّلا لينتظرا انتهاء قفل الـ15 دقيقة بين الدفعتين.
- **التحقق:** `manage.py check` (0 issues)، و`manage.py test` على SQLite (Ran 174 tests — OK).
- **Commit:** `feat(amendment-5): add the daily login lockout limit (TASK-35)`

### [TASK-36] — [تعديل 5] ترويسات الحماية (HSTS وCSP) وتهريب علامات الاقتباس

- **التاريخ:** 2026-12-29
- **التوثيق الرسمي:** تحقق الوكيل من توثيق Django `6.1` (`ref/csp/` و`howto/csp/`): CSP مدمج منذ `6.0` عبر `django.middleware.csp.ContentSecurityPolicyMiddleware` والإعداد `SECURE_CSP` والثوابت `django.utils.csp.CSP`، والـ `nonce` عبر `django.template.context_processors.csp` والمتغير `{{ csp_nonce }}` (يُولَّد ويُضاف للترويسة فقط عند استخدامه في القالب).
- **`config/settings.py`:** `SECURE_HSTS_SECONDS = 31536000` مع `includeSubDomains` ودون `preload`. و`SECURE_CSP` عند `DEBUG=False` فقط: `script-src 'self' <nonce>` و`frame-ancestors 'none'` و`form-action 'self'`. لم يُضبط `default-src` أو `style-src` لأن القوالب تستخدم `<style>` و`style=""` المضمّنة، والمواصفة تخص السكربتات فقط. وإضافة الـ middleware والـ context processor (في التطوير لا تُرسل ترويسة CSP لأن `SECURE_CSP` غير مضبوط).
- **القوالب:** `nonce="{{ csp_nonce }}"` للسكربتات المضمّنة الأربعة (`review.html` و`dashboard/index.html` و`requests.html` و`settings.html`). لا توجد معالجات أحداث مضمّنة (`onclick=`) ولا سكربتات خارجية.
- **`settings.html`:** `escapeHtml` تهرّب `&` و`<` و`>` و`"` و`'` بالاستبدال المباشر، بدل `textContent`/`innerHTML` التي لا تهرّب علامات الاقتباس (كانت تكسر `value="..."` في حقل التعديل).
- **الاختبارات:** فئة `SecurityHeadersTests` (6 اختبارات، حالات الفشل أولاً: `TC-F70` لتهريب الاسم في الصفحة ولدالة `escapeHtml`، وغياب CSP في التطوير، وأن كل `<script>` في القوالب يحمل الـ `nonce`. ثم `TC-S53`: قيم إعدادات الإنتاج، وترويستا HSTS وCSP على خمس صفحات مع تطابق الـ `nonce` بين الترويسة والسكربت ودون `unsafe-inline`).
- **الفحص اليدوي (`DEBUG=False`):** خادم محلي بملف إعدادات مؤقت خارج المشروع (يعطّل تحويل HTTPS والـ cookies الآمنة فقط للعمل على `http://127.0.0.1`) وقاعدة SQLite مؤقتة ببيانات `seed_demo_data` وحساب طاقم تجريبي، حُذفت كلها بعد الفحص. النتيجة: ترويسة CSP موجودة، ودخول المستفيد وإضافة فرد في `/review/`، ونافذة معاينة الأسرة في `/dashboard/`، ونافذة الطلب في `/dashboard/requests/`، وإضافة قيمة فيها `"` و`'` وفتحها للتعديل في الإعدادات (تظهر كاملة) تعمل كلها دون أي خطأ CSP في الكونسول.
- **التحقق:** `manage.py check` (0 issues)، و`manage.py check --deploy` بمتغيرات إنتاج وهمية: تحذير واحد متبقٍ `security.W021` (`SECURE_HSTS_PRELOAD`) — مقصود حسب المواصفة 5.6 (دون `preload`، ولا ينطبق على نطاق `*.vercel.app`)، و`manage.py test` على SQLite (Ran 180 tests — OK).
- **Commit:** `feat(amendment-5): add CSP, one-year HSTS and quote escaping (TASK-36)`

### [TASK-38 — متابعة] — [تعديل 6] تبسيط ثلاثة نصوص في واجهة المستفيد

- **التاريخ:** 2026-12-29
- **بطلب المستخدم**، اختُصرت ثلاثة نصوص (القوالب فقط، دون تغيير في المنطق أو قاعدة البيانات):
  - `login.html` (البند 3): *"إذا كان الزوج متزوجاً بأكثر من زوجة: كل زوجة تدخل برقم هويتها."*
  - `review.html` (البند 1 في الملخص): *"... البيانات الخاطئة قد تؤخر العملية."*
  - `review.html` (تلميح أفراد الأسرة): حُذفت عبارة *"لأنهم محسوبون في عدد الأفراد"*.
- **`docs/PRD.md`:** تحديث النصوص المعتمدة في تعديل 6 — 6.3 لتطابق القوالب. قاعدة تعدد الزوجات (6.4) لم تتغير.
- **التحقق:** `manage.py check` (0 issues)، و`manage.py test` على SQLite (Ran 167 tests — OK).
- **Commit:** `docs(amendment-6): simplify three beneficiary instruction texts (TASK-38)`

### [نشر] — `TASK-31` إلى `TASK-34` وتبسيط نصوص تعديل 6 على الإنتاج

- **التاريخ:** 2026-12-29
- **ما نُشر:** 5 commits من `adf98aa` (`TASK-31`) إلى `b4fbb65` (تبسيط النصوص): انتهاء الجلسات الخاملة ومنع تخزين الصفحات الخاصة، وتدوير الجلسة عند الدخول وفصل الجلسات وتسجيل الخروج بـ `POST` فقط، وحدود بطاقات الأفراد وأطوال الحقول، وتعطيل `/admin/`، والنصوص الثلاثة المبسطة.
- **قبل النشر:** `git status` نظيف، و`manage.py check` (0 issues)، و`manage.py test` على SQLite (Ran 167 tests — OK). لا ترحيلات جديدة ولا متغيرات بيئة جديدة (إعدادات الجلسة في `config/settings.py`).
- **الخطوات:** `git push` إلى `origin/main` بموافقة المستخدم (`92eb8c4..b4fbb65`)، ثم شغّل المستخدم `vercel deploy --prod` من طرفيته.
- **فحص ما بعد النشر:** فحص المستخدم الموقع وأكّد أن كل شيء يعمل على الإنتاج.

### [TASK-37] — [نشر] `TASK-35` و`TASK-36` على الإنتاج

- **التاريخ:** 2026-12-29
- **ما نُشر:** `c41f854` (الحد اليومي لقفل الدخول) و`6248ec4` (CSP وHSTS لسنة وتهريب علامات الاقتباس). مع النشر السابق لـ `TASK-31` إلى `TASK-34` يكتمل تعديل 5 على الإنتاج.
- **قبل النشر:** `git status` نظيف، و`manage.py test` على SQLite (Ran 180 tests — OK)، ولا ترحيلات ولا متغيرات بيئة جديدة، وكل الملفات المعدّلة داخل `beneficiaries/` و`config/` (مسموحة في `.vercelignore`).
- **الخطوات:** `git push` إلى `origin/main` بموافقة المستخدم (`c8d3a10..6248ec4`)، ثم شغّل المستخدم `vercel deploy --prod` من طرفيته.
- **`TC-S54` — فحص الوكيل (طلبات `GET` فقط بموافقة المستخدم):** على `/` و`/dashboard/login/` و`/admin/` و`/admin/login/` و`/review/` و`/dashboard/`: `Strict-Transport-Security: max-age=31536000; includeSubDomains`، و`Content-Security-Policy: script-src 'self'; frame-ancestors 'none'; form-action 'self'`، و`X-Frame-Options: DENY`. `/admin/` و`/admin/login/` ترجعان `404`. `/review/` و`/dashboard/` دون جلسة تحوّلان لصفحة الدخول مع `Cache-Control: ... no-store ...`. و`http://` يحوّل إلى `https://` (`308`).
- **`TC-S54` — فحص المستخدم:** إغلاق المتصفح يطلب الدخول، وزر الرجوع بعد الخروج، والدخول والحفظ والمراجعة، وعمل النوافذ دون أخطاء CSP — فحصها المستخدم وأكّد أن كل شيء يعمل على الإنتاج.

---

## نقاط التوقف والمزامنة (Checkpoints & Sync)

### [CHECKPOINT] — رفع وحفظ كود المرحلة الأولى (Phase 1 MVP) على GitHub

- **التاريخ:** 2026-12-13
- **ما تم إنجازه:** ربط المشروع بمستودع GitHub البعيد على الفرع `main` ورفع كافة التزامات المرحلة الأولى (`TASK-01` إلى `TASK-05`) لتكون نقطة مرجعية أساسية (Breakpoint) وسجل تاريخي قبل البدء بأي إضافات أو الانتقال للمرحلة الثانية.
- **المستودع:** [https://github.com/MahmoudAlQataa/Aid-Data-Update](https://github.com/MahmoudAlQataa/Aid-Data-Update)
- **الحالة:** `origin/main` متطابق مع الفرع المحلي بالكامل.

### [CHECKPOINT] — أول نسخة احتياطية لقاعدة الإنتاج (`pg_dump`)

- **التاريخ:** 2026-12-28
- **أدوات PostgreSQL على جهاز المستخدم (بموافقته):** قبل الحذف فحص الوكيل PostgreSQL 17 المحلي: الخدمة تعمل، و3 قواعد افتراضية فقط (39 MB)، ولا اتصالات في السجلات، ولا مشاريع أو خدمات تعتمد عليه. ثم ثبّت أدوات سطر الأوامر لـ PostgreSQL 18.7 فقط (winget `PostgreSQL.PostgreSQL.18` مع `--disable-components server,pgAdmin,stackbuilder`)، وحذف PostgreSQL 17 (مزيل التثبيت الرسمي ثم تنظيف البقايا والريجستري ومدخل `17\bin` من PATH المستخدم). التحقق في طرفية جديدة: `pg_dump -V` و`pg_restore -V` يعطيان 18.7.
- **النسخة:** شغّل الوكيل سكربت `pg_dump -Fc -v` في طرفية المستخدم، وأدخل المستخدم الرابط المباشر لفرع `production` بإدخال مخفي (لم يطّلع عليه الوكيل، وحُذف المتغير بعد التشغيل). النتيجة: `backups/aid_20261228_1407.dump` (148 KB) وسجله `aid_20261228_1407.log`، رمز الخروج 0، ولا أخطاء أو تحذيرات في السجل.
- **التحقق:** `pg_restore --list`: `Dumped from database version: 18.7` و`Dumped by pg_dump version: 18.7`، و20 جدولاً مع بياناتها. وعدّ الصفوف دون عرضها: 958 أسرة و125 فرداً و25 ترحيلاً (مطابق للإنتاج).
- **`backups/`:** مستثنى في `.gitignore` (`git check-ignore` يؤكد ذلك) وغير مدرج في `.vercelignore`. يُنصح بنسخ الملف إلى وسيط خارجي آمن لأنه يحتوي بيانات حقيقية.
- **التوثيق:** تحديث `docs/DEPLOYMENT.md` (القسم 6: الإصدار المثبّت، والحصول على الرابط المباشر، و`Read-Host -MaskInput`، وأمر التحقق بـ `pg_restore --list`).

### [CHECKPOINT] — نسخة احتياطية قبل تعميم الرابط على المستفيدين

- **التاريخ:** 2026-12-29
- **السبب:** نقطة مرجعية للبيانات قبل تعميم رابط الموقع وبدء وصول طلبات المستفيدين، بعد اكتمال تعديل 5 على الإنتاج.
- **النسخة:** شغّل الوكيل سكربت `pg_dump -Fc -v` (حسب `docs/DEPLOYMENT.md` القسم 6) في طرفية المستخدم، وأدخل المستخدم الرابط المباشر لفرع `production` بإدخال مخفي (لم يطّلع عليه الوكيل، وحُذف المتغير بعد التشغيل، وحُذف السكربت المؤقت). النتيجة: `backups/aid_20261229_1621.dump` (149 KB) وسجله `aid_20261229_1621.log`، رمز الخروج 0، ولا أخطاء أو تحذيرات في السجل.
- **التحقق:** `pg_restore --list`: `Dumped from database version: 18.7` و`Dumped by pg_dump version: 18.7`، و20 جدولاً مع بياناتها. وعدّ الصفوف دون عرضها: 959 أسرة (منها سجل تجريبي باسم "تجريبي" أضافه المستخدم ويبقى بطلبه) و125 فرداً و0 طلبات تعديل و26 ترحيلاً وحسابا طاقم.
- **`backups/`:** مستثنى في `.gitignore` (`git check-ignore` يؤكد ذلك). يُنصح بنسخ الملف إلى وسيط خارجي آمن.

### [CHECKPOINT] — الفحص الأمني الشامل وخطة تعديل 5

- **التاريخ:** 2026-12-28
- **الدافع:** لاحظ المستخدم أن الجلسة تبقى بعد إغلاق المتصفح، وأن زر الرجوع بعد تسجيل الخروج يعرض الصفحة.
- **طريقة الفحص:** مراجعة الكود كاملاً (views وservices وsettings وurls والقوالب والـ JavaScript)، وفحص ترويسات الموقع المنشور بطلبات `GET` فقط، واختبارات مؤقتة على SQLite ببيانات وهمية (حُذفت بعد التشغيل ولم تُضَف للمستودع).
- **ما تأكد:** جلسة مدتها أسبوعان (`SESSION_COOKIE_AGE` الافتراضي)، وغياب `no-store` (الإنتاج يرسل `Cache-Control: public, max-age=0, must-revalidate`)، وعدم تجديد مفتاح الجلسة عند دخول المستفيد، ومشاركة الجلسة بين المستفيد والطاقم، وتسجيل الخروج بـ `GET`، و`/admin/login/` بلا قفل (25 محاولة خاطئة ثم دخول ناجح)، و`member_count` بلا حد (`20000` أخذ 21 ثانية واستجابة 141 MB)، وHSTS ساعة واحدة دون CSP.
- **ما ثبت سليماً:** تهريب HTML في نوافذ الأدمن (XSS)، وCSRF، وحماية `next` من إعادة التوجيه المفتوح، وعزل بيانات كل أسرة، وإعدادات الإنتاج. وتزوير `X-Forwarded-For` غير ممكن على Vercel لأنه يستبدل الترويسة (حسب توثيقه الرسمي).
- **قرارات المستخدم:** مهلة 30 دقيقة للمستفيد و8 ساعات للطاقم، وإبقاء رسالة الزوج/الزوجة، ولا عامل دخول ثانٍ (البيانات غير موثوقة) مع تشديد القفل، وتعطيل `/admin/` نهائياً، وإبقاء صلاحيات المراجعين حالياً.
- **النتيجة:** المواصفة في `docs/PRD.md` (تعديل 5)، والمهام `TASK-31` إلى `TASK-37`، وحالات الاختبار `TC-F57` إلى `TC-F70` و`TC-S48` إلى `TC-S54`. لم يتغير أي كود.

### [CHECKPOINT] — خطة تعديل 7 (تخفيف جدول الأسر) وإعادة ترتيب تعديل 8

- **التاريخ:** 2026-12-30
- **الدافع:** جدول الأسر في `/dashboard/` عريض ويحتاج تمريراً أفقياً للوصول إلى زر "معاينة".
- **قرار المستخدم:** حذف عمودي `الجوال 2` و`الجنس` وفلتر `الجنس` من الجدول فقط، مع بقاء الحقلين في قاعدة البيانات ونافذة المعاينة ونماذج التعديل وواجهة المستفيد. وينفَّذ الحذف قبل إضافة عمود `آخر تعديل بواسطة`.
- **إعادة الترتيب:** صار الحذف تعديل 7 (`TASK-39`، حالات `TC-F73` و`TC-F74` و`TC-S57` و`TC-S58`، القسم 11 في `docs/TEST_CASES.md`). وصار عمود آخر معدّل تعديل 8 (`TASK-40`، حالات `TC-F75` و`TC-F76` و`TC-S59` و`TC-S60`، القسم 12)، ويعتمد على `TASK-39` مع `colspan` من `10` إلى `11`.
- **النتيجة:** تحديث `docs/PRD.md` و`docs/TASKS.md` و`docs/TEST_CASES.md`. لم يتغير أي كود.

### [TASK-39] — [تعديل 7] حذف عمودي `الجوال 2` و`الجنس` وفلتر `الجنس` من جدول الأسر

- **التاريخ:** 2026-12-30
- **`_table_section.html`:** حُذف عنوانا العمودين وخليتاهما، و`colspan` لسطر "لا توجد سجلات" صار `10`، وحُذف `&gender=` من رابطي الصفحة السابقة والتالية.
- **`index.html`:** حُذف بلوك فلتر `الجنس` (`filter-gender`) من نموذج الفلاتر.
- **`dashboard_views.py`:** حُذفت قراءة `gender` وفلترة `head_gender_id` و`filters["gender"]` من `_build_dashboard_context`، وحُذف `head_gender` من `select_related` لأن الجدول لم يعد يعرضه. وبقي `genders` في السياق لقائمة `الجنس` في نموذج إضافة وتعديل الأسرة.
- **الاختبارات:** فئة `DashboardTableSlimmingTests` (4 اختبارات ببيانات وهمية، حالات الفشل أولاً: `TC-F73` و`TC-F74` ثم `TC-S57` و`TC-S58`)، وحُذف `gender` من اختبار الفلترة المجمّعة `test_tc_s14_filters_alone_and_combined_with_search`.
- **التحقق:** `manage.py check` (0 issues)، و`makemigrations --check` (No changes detected)، و`manage.py test` على SQLite (Ran 184 tests — OK).
- **لم يُنفَّذ:** معاينة الجدول في المتصفح، لأنها تحتاج دخول طاقم على القاعدة المحلية التي فيها بيانات حقيقية. يتحقق المستخدم من ظهور زر "معاينة" دون تمرير أفقي.
- **المتبقي:** **[موافقة]** `git push` بعد عرض قائمة الملفات، و**[المستخدم]** النشر على Production (لا ترحيلات).
- **Commit:** `feat(amendment-7): drop mobile 2 and gender columns and the gender filter from the families table (TASK-39)`

### [TASK-40] — [تعديل 8] عرض اسم آخر حساب عدّل بيانات الأسرة في لوحة المسؤول

- **التاريخ:** 2026-12-30
- **`dashboard_views.py`:** إضافة `last_updated_by` إلى `select_related` في `_build_dashboard_context` و`dashboard_family_detail_view` واستعلامي إرجاع الأسرة بعد الإضافة والتعديل، وإضافة الحقل `last_updated_by` (اسم المستخدم أو نص فارغ) إلى `_serialize_family_detail`.
- **`_table_section.html`:** عمود "آخر تعديل بواسطة" يعرض اسم المستخدم أو `-` (تهريب Django الافتراضي)، و`colspan` لسطر "لا توجد سجلات" صار `11`.
- **`_family_modal.html` و`index.html`:** سطر "آخر تعديل بواسطة" بجانب شارة حالة الطلب، يُعبَّأ بـ `textContent` (و`-` عند الفراغ)، ويُخفى في وضع إضافة أسرة جديدة.
- **الاختبارات:** فئة `DashboardLastUpdatedByTests` (4 اختبارات بأسماء مستخدمين وهمية، حالات الفشل أولاً: `TC-F75` و`TC-F76` ثم `TC-S59` و`TC-S60`)، ومنها التحقق من أن عدد استعلامات صفحة الجدول لا يزيد بزيادة الأسر. وتحديث توقع `colspan` في اختبار `TC-S57` من `10` إلى `11`.
- **التحقق:** `manage.py check` (0 issues)، و`makemigrations --check` (No changes detected)، و`manage.py test` على SQLite (Ran 188 tests — OK).
- **لم يُنفَّذ:** معاينة الجدول والنافذة في المتصفح، لأنها تحتاج دخول طاقم على القاعدة المحلية التي فيها بيانات حقيقية. يتحقق منها المستخدم.
- **المتبقي:** **[موافقة]** `git push` بعد عرض قائمة الملفات (يشمل `TASK-39`)، و**[المستخدم]** النشر على Production (لا ترحيلات).
- **Commit:** `feat(amendment-8): show the last account that edited a family in the dashboard (TASK-40)`

### [TASK-40 — متابعة] — [تعديل 8] تقصير عنوان عمود آخر معدّل إلى "المراجع"

- **التاريخ:** 2026-12-30
- **الدافع:** بعد إضافة العمود رجع الجدول يحتاج تمريراً أفقياً، وعنوان "آخر تعديل بواسطة" طويل.
- **قرار المستخدم:** تغيير النص إلى "المراجع" فقط، لأن قبول الطلب من واجهة الطلبات يسجّل اسم المراجع نفسه. ولا تغيير آخر حالياً (اقتراحات تصغير الجدول الأخرى لم تُعتمد).
- **التغيير:** نص `<th>` في `_table_section.html` ونص السطر في `_family_modal.html` فقط. الحقل `last_updated_by` وJSON التفاصيل والـ JavaScript والتنسيق كما هي.
- **الاختبارات:** تحديث توقع عنوان العمود في `test_tc_f75_no_editor_shows_dash`.
- **التحقق:** `manage.py check` (0 issues)، واختبارات `DashboardLastUpdatedByTests` و`DashboardTableSlimmingTests` (Ran 8 tests — OK). لم تُشغَّل المجموعة كاملة لأن التغيير نص فقط ولا يرد النص القديم في أي اختبار آخر.
- **المتبقي:** **[موافقة]** `git push` بعد عرض قائمة الملفات (يشمل `TASK-39` و`TASK-40`)، و**[المستخدم]** النشر على Production (لا ترحيلات).
- **Commit:** `fix(amendment-8): rename the last editor label to "المراجع" (TASK-40)`

### [TASK-39 + TASK-40] — رفع ونشر تعديل 7 وتعديل 8 على Production

- **التاريخ:** 2026-12-30
- **`git push` (بموافقة المستخدم):** بعد عرض قائمة الملفات (9 ملفات، 5 commits، دون أسرار أو بيانات حقيقية): `7ae21ec..3d3ef34` على `origin/main`.
- **النشر:** راجع الوكيل `.vercelignore` (كل ملفات الكود المعدّلة داخل `beneficiaries/`، ولا ملفات جديدة تحتاج إضافة). وشغّل المستخدم `vercel deploy --prod` من طرفيته (لا ترحيلات) أثناء استمرار وصول طلبات المستفيدين، لأن التغيير في لوحة المسؤول فقط والجلسات وCSRF لا تتأثر بالنشر.
- **التحقق:** أكّد المستخدم أن الموقع يعمل وأن التغييرات ظاهرة على الإنتاج.
- **Commit:** `docs(progress): record the push and deploy of TASK-39 and TASK-40`

### [CHECKPOINT] — خطة تعديل 9 (تحسين تجربة المستفيد) والتنفيذ المتوازي في worktrees

- **التاريخ:** 2026-12-31
- **الدافع:** بعد تعميم الرابط على نحو 100 إلى 200 أسرة (نحو 30 إلى 35 طلباً)، تكررت أخطاء: حساب الأب والأم ضمن الأبناء، واختيار الأرملة "جريح" أو "حالة خاصة" لزوجها، وعدم إضافة الأطفال بعمر 15 سنة أو أقل.
- **قرارات المستخدم:** رسائل خطأ تحت الحقول تشرح الحل (للمستفيد فقط حالياً)، وقاعدة الأبناء `- 2` للمتزوج و`- 1` لغيره (للمستفيد والأدمن)، وإخفاء `جريح` و`حالة خاصة` للزوج/ة عند `أرمل/ة` مع بقاء `شهيد` قابلاً للإلغاء، وبقاء `شهيد` متاحاً للمتزوج، وتنبيه أطفال دائم قبل الإرسال عند وجود أبناء، وعدد الأبناء في نموذج الأدمن دون تعديل الأفراد منه، وإعادة فتح الطلب المقبول إلى `مرفوض` بملاحظة إجبارية دون تغيير `Family`، وصفحة ملخص تجريبية محلية. وتأجيل تقرير الطلبات المشكوك فيها، وعدم إرسال الرابط للباقي قبل النشر.
- **ملاحظة:** قاعدة عمر `طفل` (`validate_child_age`) موجودة أصلاً، فتغيّر `TASK-44` رسالتها فقط.
- **التنفيذ:** متوازٍ في Git worktrees على 4 موجات، مع جلسة دمج واحدة في المجلد الرئيسي تدمج الفروع وتوثّق المهام بترتيب أرقامها (القواعد في `docs/TASKS.md`، قائمة مهام تعديل 9).
- **النتيجة:** `docs/PRD.md` (تعديل 9)، والمهام `TASK-41` إلى `TASK-48`، وحالات الاختبار `TC-F77` إلى `TC-F87` و`TC-S61` إلى `TC-S71` (القسم 13). لم يتغير أي كود.

### [TASK-41] — [تعديل 9.1] رسائل الخطأ تحت الحقول بأسلوب يشرح الحل (واجهة المستفيد)

- **التاريخ:** 2026-12-31
- **التنفيذ:** متوازٍ في worktree على الفرع `amend9/task-41` (commit `c5cff76`)، ودُمج في فرع الدمج بـ `--no-ff` (`2b4a59d`).
- **`services.py`:** صنف جديد `FormErrors` (يرث `list`) يبقي قائمة النصوص المسطحة التي تستخدمها لوحة الأدمن كما هي (`{"ok": false, "errors": [...]}` وبالنصوص نفسها)، ويربط كل رسالة في وضع المستفيد بحقلها (`errors.fields`) أو ببطاقة الفرد (`errors.members[رقم البطاقة][الحقل]`) أو بالملخص (`errors.general`). الإضافة عبر `errors.add(رسالة_الأدمن, field=..., member=..., review_message=...)`. وأُعيدت صياغة رسائل `/review/` بأسلوب يشرح ما يفعله المستفيد.
- **`views.py` و`review.html`:** الرسالة تحت الحقل وداخل بطاقة الفرد، وملخص بعدد الأخطاء أعلى الصفحة، وانتقال وتركيز تلقائي على أول خطأ، وبقاء القيم المُدخلة. قواعد التحقق نفسها لم تتغير.
- **الاختبارات:** `beneficiaries/test_amend9_task41.py` (11 اختباراً ببيانات وهمية، `TC-F77` ثم `TC-S61`)، وتحديث 19 توقعاً في `tests.py` للنصوص الجديدة فقط.
- **التحقق:** `manage.py check` (0 issues)، و`makemigrations --check` (No changes detected)، و`manage.py test` على الفرع (Ran 199 tests — OK)، وبعد دمجه مع `TASK-47` (Ran 206 tests — OK).
- **المعاينة:** معاينة محلية على قاعدة وهمية، ثم اختبار يدوي شامل في المتصفح (8 سيناريوهات مع `TASK-47`، كلها نجحت). ملاحظات الاختبار اليدوي في `TASK-49`.
- **Commit:** `feat(amendment-9): show /review/ errors under their fields with guidance wording (TASK-41)`

### [TASK-42] — [تعديل 9.2] قاعدة عدد الأبناء (−2 للمتزوج، −1 لغيره) في واجهة المستفيد

- **التاريخ:** 2026-12-31
- **التنفيذ:** متوازٍ في worktree على الفرع `amend9/task-42` (commit `8d553fa`)، ودُمج بـ `--no-ff` (`3031872`) بعد `TASK-44`.
- **`services.py`:** دالتان مشتركتان `max_children_allowed(family_size, marital_status_code)` (المتزوج `- 2`، وغيره `- 1`، ولا يقل الحد عن صفر) و`add_children_limit_error(...)` مع الثابت `MARRIED_MARITAL_CODE = "married"`، وحلّتا محل قاعدة `المجموع <= عدد الأفراد` في `parse_and_validate_review_submission` على الحقل `children_total`. وتُطبَّق القاعدة فقط عند صحة العددين وعدد الأفراد واختيار الحالة الاجتماعية.
- **الرسائل:** للمتزوج: "عدد الأبناء لا يشمل الأب والأم. إذا كان عدد الأفراد {N} وأنت متزوج، فأكبر عدد للأبناء {الحد}." ولغيره: "عدد الأبناء لا يشمل رب الأسرة. إذا كان عدد الأفراد {N}، فأكبر عدد للأبناء {الحد}." ورسالة الأدمن (تستخدمها `TASK-46`): "مجموع عدد الأبناء الذكور والإناث يجب ألا يتجاوز {الحد} (عدد الأفراد دون رب الأسرة والزوج/ة)."
- **`review.html`:** التلميح "الأبناء فقط، بدون رب الأسرة والزوج/ة." تحت حقلي الأبناء.
- **الاختبارات:** `beneficiaries/test_amend9_task42.py` (`TC-F78` و`TC-F79` ثم `TC-S62` واختبارات الدالتين). وفي `tests.py`: `TC-F40` يتوقع الرسالة الجديدة، و`TC-S31` صار عدد الأفراد فيه `6` ليبقى ضمن حد المتزوج.
- **التحقق:** `manage.py check` و`makemigrations --check` نظيفان، و`manage.py test` على الفرع (Ran 215 tests — OK)، وبعد دمج الموجة 2 (`TASK-42` و`TASK-44`) (Ran 222 tests — OK).
- **أسئلة مفتوحة للمستخدم:** نص "وأنت متزوج" كما في مثال المواصفة غير محايد للجنس. والمتزوج بعدد أفراد `1` يكون حده `0` (حالة غير مذكورة في المواصفة).
- **Commit:** `feat(amendment-9): children count limit -2 married, -1 otherwise on /review/ (TASK-42)`

### [TASK-43] — [تعديل 9.3] قواعد الزوج/ة عند الحالة `أرمل/ة`

- **التاريخ:** 2026-12-31
- **التنفيذ:** متوازٍ في worktree على الفرع `amend9/task-43` (commit `48bc5e8`)، ودُمج بـ `--no-ff` (`b3aab26`) آخر مهام الموجة 3.
- **`services.py` (`_parse_and_validate_family_base`):** الثابت `WIDOWED_MARITAL_CODE = "widowed"`، ورفض `جريح` أو `حالة خاصة` للزوج/ة عند `أرمل/ة` برسالة واحدة على الحقل `spouse_cases`، للمستفيد والأدمن معاً. وعندها لا تُفحص حقولهما التابعة، ولا يُكرَّر خطأ الجمع مع `شهيد`.
- **الرسائل:** للمستفيد: "الحالة الاجتماعية أرمل/ة تعني أن الزوج/الزوجة متوفى، فألغِ اختيار جريح وحالة خاصة. اترك شهيد مختاراً، أو ألغِه إذا كانت الوفاة طبيعية." وللأدمن: "الزوج/الزوجة: لا يمكن اختيار جريح أو حالة خاصة عندما تكون الحالة الاجتماعية أرمل/ة."
- **`review.html`:** `syncSpouseCasesForWidowed(code)` من `syncMaritalStatus` عند تغيير الحالة وعند تحميل الصفحة: يخفي الخيارين ويلغي تحديدهما ويفرّغ حقولهما التابعة، ويعيد إظهارهما لأي حالة أخرى. ويبقى تعليم `شهيد` التلقائي عند اختيار `أرمل/ة` قابلاً للإلغاء. ولا يعمل في وضع القراءة فقط.
- **`_family_modal.html` و`index.html`:** السلوك نفسه في نموذج إضافة وتعديل الأسرة عبر `syncSpouseCasesForWidowed(maritalCode)` من `syncEditConditionals`. **تغيير سلوك في لوحة الأدمن:** كان `syncEditConditionals` يعيد تعليم `شهيد` عند كل تغيير ما دامت الحالة `أرمل/ة`، فصار يُعلَّم فقط عند تغيير الحالة إلى `أرمل/ة` ويستطيع المسؤول إلغاءه.
- **الاختبارات:** `beneficiaries/test_amend9_task43.py` (14 اختباراً، `TC-F80` و`TC-F81` في `/review/` وإضافة الأسرة وتعديلها من لوحة الأدمن، ثم `TC-S63` و`TC-S64` والجزء الآلي من `TC-S65`).
- **التحقق:** `manage.py check` و`makemigrations --check` نظيفان، و`manage.py test` على الفرع (Ran 236 tests — OK)، وعلى النسخة النهائية بعد دمج المهام السبع (Ran 252 tests — OK).
- **المعاينة اليدوية (قاعدة وهمية، `TC-S65`):** أسرة أرملة محفوظة بزوج/ة جريح وحالة خاصة: أُخفي الخياران وفُرِّغت حقولهما عند تحميل `/review/` وقُبل الإرسال مباشرة، وكذلك في نموذج تعديل الأسرة في لوحة الأدمن.
- **سؤال مفتوح للمستخدم:** في وضع القراءة فقط (طلب مقبول) تظهر قيمة `جريح` أو `حالة خاصة` المحفوظة كما هي. إخفاؤها هناك تغيير سطر واحد.
- **Commit:** `feat(amendment-9): reject injured or special case spouse when widowed (TASK-43)`

### [TASK-44] — [تعديل 9.4] قسم أفراد الأسرة ورسالة عمر الطفل

- **التاريخ:** 2026-12-31
- **التنفيذ:** متوازٍ في worktree على الفرع `amend9/task-44` (commit `f91dcfc`)، ودُمج بـ `--no-ff` (`50e727c`).
- **`review.html`:** عنوان كبير لقسم الأفراد: "أضف هنا: كل طفل عمره 15 سنة أو أقل، وكل يتيم أو جريح أو شهيد أو حالة خاصة." مع إبقاء التنبيه "**لا تُضف** الأبناء الأصحاء الأكبر من 15 سنة." وزر "+ إضافة فرد" في مكانه.
- **`services.py`:** الثابت `CHILD_AGE_REVIEW_MESSAGE` ورسالته داخل البطاقة تحت تاريخ الميلاد: "هذا الفرد عمره أكبر من 15 سنة، فلا يُختار له طفل. إذا كان عنده حالة أخرى اخترها، وإلا احذف بطاقته." ورسالة الأدمن وقاعدة `validate_child_age` كما هما. وتاريخ الميلاد في المستقبل يبقى برسالته الحالية (لا تظهر له رسالة "أكبر من 15").
- **دون تغيير (تم التحقق):** تاريخ الميلاد يظهر فقط بعد اختيار `طفل` أو `يتيم`، ولا تعليم تلقائي لخيار `طفل`.
- **الاختبارات:** `beneficiaries/test_amend9_task44.py` (7 اختبارات بتواريخ نسبية لليوم، `TC-F82` ثم `TC-S66`)، وتحديث توقع واحد في `tests.py`.
- **التحقق:** `manage.py check` و`makemigrations --check` نظيفان، و`manage.py test` على الفرع (Ran 213 tests — OK)، وبعد دمج الموجة 2 (Ran 222 tests — OK).
- **للمعاينة اليدوية:** التفاف العنوان الطويل بجانب زر "+ إضافة فرد" على شاشة الجوال.
- **Commit:** `feat(amendment-9): clear members heading and child-age message in the card (TASK-44)`

### [TASK-45] — [تعديل 9.5] تنبيه الأطفال قبل الإرسال

- **التاريخ:** 2026-12-31
- **التنفيذ:** متوازٍ في worktree على الفرع `amend9/task-45` (commit `7dc2128`)، ودُمج بـ `--no-ff` (`15b18b7`).
- **`review.html` فقط (لا تغيير في الخادم):** نافذة تأكيد داخل الصفحة `#children-confirm` (`role="dialog"`) بزرين "متابعة الإرسال" و"رجوع للتعديل"، في `<script nonce>` مستقل وداخل `{% if not is_readonly %}`. تظهر عند الإرسال كلما كان مجموع الأبناء أكبر من صفر، بنص "لم تُضف أي طفل. إذا كان عندك أطفال عمرهم 15 سنة أو أقل فيجب إضافتهم في قسم أفراد الأسرة." أو "أضفت X أطفال. تأكد أنك أضفت كل طفل عمره 15 سنة أو أقل." حسب عدد بطاقات `طفل` المحددة (`input[data-name="is_child"]:checked`). "رجوع" (وكذلك Escape والنقر خارج النافذة) يغلقها وينتقل لقسم الأفراد دون إرسال، و"متابعة" يرسل مرة واحدة فقط.
- **الاختبارات:** `beneficiaries/test_amend9_task45.py` (7 اختبارات لوجود النصين والنافذة وأزرارها في القالب).
- **التحقق:** `manage.py check` نظيف، و`manage.py test` على الفرع (Ran 229 tests — OK).
- **المعاينة اليدوية (قاعدة وهمية):** نجحت حالات `TC-F83` و`TC-S67` كلها: نص "أضفت 2 أطفال"، ونص "لم تُضف أي طفل"، وعدم ظهور التنبيه عند صفر أبناء، وعدم الإرسال عند الرجوع، وإرسال واحد عند الضغط مرتين على "متابعة"، وبقاء سلوك `TASK-41` عند خطأ من الخادم، وشكل سليم على شاشة الجوال.
- **سؤال مفتوح للمستخدم:** مع بطاقة واحدة يصير النص "أضفت 1 أطفال" (صياغة المواصفة حرفياً). تغيير صيغة المفرد أو المثنى يحتاج تعديل المواصفة أولاً.
- **Commit:** `feat(amendment-9): confirm the children cards before submitting the review form (TASK-45)`

### [TASK-46] — [تعديل 9.6] عدد الأبناء في نموذج إضافة وتعديل الأسرة (لوحة الأدمن)

- **التاريخ:** 2026-12-31
- **التنفيذ:** متوازٍ في worktree على الفرع `amend9/task-46` (commit `56fddfd`)، ودُمج بـ `--no-ff` (`480a763`).
- **`services.py` (`parse_and_validate_admin_family` فقط):** قراءة `male_children_count` و`female_children_count` اختيارياً (الفارغ يُحفظ `None`، والمُعبَّأ عدد صحيح `>= 0` عبر `_parse_children_count`)، وتطبيق `add_children_limit_error` من `TASK-42` برسالة الأدمن عند تعبئة العددين و`عدد الأفراد` والحالة الاجتماعية فقط. والحفظ عبر `save_admin_family` دون تغييرها.
- **`_family_modal.html` و`index.html`:** حقلان رقميان اختياريان بعد "عدد الأفراد"، وسطران في `populateEditForm` لتعبئتهما من JSON التفاصيل (ويُفرَّغان في وضع الإضافة). و`_serialize_family_detail` ونافذة المعاينة كانا يعرضان الحقلين أصلاً.
- **سلوك للعلم:** تفريغ الحقلين في التعديل يعيد القيمتين المحفوظتين إلى فارغ، كبقية الحقول الاختيارية في نموذج الأدمن.
- **الاختبارات:** `beneficiaries/test_amend9_task46.py` (9 اختبارات، `TC-F84` ثم `TC-S68`). لم يتغير أي اختبار قائم.
- **التحقق:** `manage.py check` و`makemigrations --check` نظيفان، و`manage.py test` على الفرع (Ran 231 tests — OK).
- **للمعاينة اليدوية:** تعبئة الحقلين عند التعديل وفراغهما عند الإضافة، ورسالة الحد لأسرة متزوجة من 4 أفراد مع `2 + 1` أبناء.
- **Commit:** `feat(amendment-9): add children counts to the admin add/edit family form (TASK-46)`

### [TASK-47] — [تعديل 9.7] إعادة فتح طلب مقبول

- **التاريخ:** 2026-12-31
- **التنفيذ:** متوازٍ في worktree على الفرع `amend9/task-47` (commit `da20f11`)، ودُمج أولاً بـ `--no-ff` (`b853948`)، ووُثِّق بعد `TASK-46` حسب قاعدة التوثيق بالتسلسل.
- **`services.py`:** `reopen_update_request(update_request, reviewer, note)` بعد `reject_update_request` داخل `@transaction.atomic` مع `select_for_update`: تقبل `approved` فقط، والملاحظة إجبارية بعد إزالة المسافات (1000 حرف كحد أقصى)، وتغيّر الحالة إلى `rejected` وتحفظ `rejection_note` و`reviewed_by` و`reviewed_at`. بيانات `Family` وأفرادها لا تتغير.
- **`dashboard_views.py` و`urls.py`:** `dashboard_request_reopen_view` (`@staff_required` و`@require_POST`) على المسار `dashboard/requests/<id>/reopen/` باسم `dashboard_request_reopen`، يقرأ الحقل `reopen_note` ويرد بـ JSON كمسار الرفض.
- **`_request_modal.html` و`requests.html`:** زر "إعادة فتح الطلب" للطلبات المقبولة فقط، مع صندوق ملاحظة (`maxlength=1000`) وتأكيد وإلغاء.
- **الاختبارات:** `beneficiaries/test_amend9_task47.py` (7 اختبارات، `TC-F85` و`TC-F86` ثم `TC-S69` و`TC-S70`). سلوك المستفيد بعد إعادة الفتح يعمل بمسار الرفض الحالي دون تغيير في `views.py`.
- **التحقق:** `manage.py check` و`makemigrations --check` نظيفان، و`manage.py test` على الفرع (Ran 195 tests — OK)، وبعد دمجه مع `TASK-41` (Ran 206 tests — OK).
- **الاختبار اليدوي:** نجح في المتصفح (الظهور للمقبول فقط، ورفض الملاحظة الفارغة والطويلة، والانتقال لتبويب المرفوضة، ورؤية المستفيد للملاحظة وإعادة الإرسال). رسالة الملاحظة الفارغة تظهر أعلى النافذة خارج المنطقة الظاهرة، وهي ضمن `TASK-49`.
- **Commit:** `feat(amendment-9): reopen an approved request (TASK-47)`

### [CHECKPOINT] — اكتمال تنفيذ تعديل 9 بالتوازي (`TASK-41` إلى `TASK-47`)

- **التاريخ:** 2026-12-31
- **نقطة الرجوع:** الوسم المحلي `checkpoint/before-amend9` على `cef8d09` (قبل أي كود لتعديل 9).
- **التنفيذ:** 3 موجات من جلسات مهام متوازية، كل مهمة في worktree وفرع `amend9/task-NN`، وجلسة دمج واحدة (فرع `claude/task-distribution-team-504fd1`) دمجت الفروع بـ `--no-ff` بترتيب انتهائها (`47`، `41`، `44`، `42`، `45`، `46`، `43`) دون أي تعارض، ووثّقت المهام بترتيب أرقامها.
- **التحقق بعد كل موجة:** بعد الموجة 1 (Ran 206 tests — OK)، وبعد الموجة 2 (Ran 222 tests — OK)، وعلى النسخة النهائية بعد الموجة 3 (Ran 252 tests — OK)، و`makemigrations --check` (No changes detected).
- **اختبار يدوي في المتصفح:** لـ `TASK-41` و`TASK-47` على قاعدة SQLite وهمية خاصة بالـ worktree (8 سيناريوهات نجحت)، وملاحظاته في `TASK-49`. ولم تُلمس القاعدة المحلية التي فيها البيانات الحقيقية.
- **المتبقي:** `TASK-48` (`TODO`)، و`TASK-49` (مؤجلة). ودفعات النشر: **[موافقة]** `git push` بعد عرض قائمة الملفات، و**[المستخدم]** النشر من طرفيته (لا ترحيلات).

### [TASK-41 إلى TASK-47] — رفع ونشر تعديل 9 على Production

- **التاريخ:** 2026-12-31
- **`git push` (بموافقة المستخدم):** بعد عرض قائمة الملفات (22 ملفاً، 24 commit، دون أسرار أو بيانات حقيقية): `78b4ba4..0741852` على `origin/main`.
- **النشر:** شغّل المستخدم `vercel deploy --prod` من المجلد الرئيسي (لا ترحيلات ولا متغيرات بيئة جديدة، وكل الملفات الجديدة داخل `beneficiaries/`)، وأصبح `https://mushahara-aid.vercel.app` على النسخة الجديدة.
- **التحقق:** صفحتا `/login/` و`/dashboard/login/` تعملان (`200`)، ومسار إعادة الفتح الجديد `/dashboard/requests/<id>/reopen/` يحوّل غير المسجّل إلى صفحة الدخول (`302`) بدلاً من `404`. والتحقق اليدوي من واجهة المستفيد ولوحة الأدمن على الإنتاج عند المستخدم.
- **المتبقي:** `TASK-48` (`TODO`) و`TASK-49` (مؤجلة).


### [CHECKPOINT] — خطة تعديل 10 (إصلاحات ما بعد الاختبار اليدوي لتعديل 9)

- **التاريخ:** 2027-01-02
- **الدافع:** ملاحظات الاختبار اليدوي لتعديل 9 التي كانت مجمّعة في `TASK-49` (المؤجلة)، وناقشها المستخدم بنداً بنداً.
- **قرارات المستخدم:** تأجيل `TASK-48` إلى ما بعد تعديل 10. إصلاح التاريخ الفارغ في تبويبي المقبولة والمرفوضة، وعرض كل أوقات لوحة الأدمن بتوقيت `Asia/Gaza` **وبصيغة 12 ساعة مع `AM`/`PM` بالإنجليزية**. إظهار أخطاء نوافذ الأدمن حيث يراها المسؤول. "طفل (15 سنة أو أقل)" بدل `≤`، و"طلبك يحتاج إلى تعديل" بدل "تم رفض الطلب"، و"والحالة الاجتماعية متزوج/ة" بدل "وأنت متزوج". والإبقاء دون تغيير على: حد الأبناء `0` للمتزوج بعدد أفراد `1` (دون قاعدة جديدة)، ونص "أضفت X أطفال"، وعرض قيمة الزوج/ة الأرمل/ة المحفوظة في وضع القراءة فقط.
- **التقسيم:** `TASK-49` القديمة أُعيدت كتابتها كقسم "تعديل 10" من 3 مهام بالتسلسل: `TASK-49` (التواريخ والأوقات)، و`TASK-50` (رسائل نوافذ الأدمن)، و`TASK-51` (نصوص المستفيد). ودفعة نشر واحدة بعد `TASK-51`.
- **النتيجة:** `docs/PRD.md` (تعديل 10، وملاحظة على مثال 9.1)، و`docs/TASKS.md` (قائمة مهام تعديل 10، وتأجيل `TASK-48`)، وحالات الاختبار `TC-F88` إلى `TC-F92` و`TC-S72` إلى `TC-S74` (القسم 14). لم يتغير أي كود.
- **Commit:** `docs(amendment-10): plan the post-amendment-9 fixes as TASK-49 to TASK-51`

### [TASK-49] — [تعديل 10.1] التواريخ والأوقات في لوحة الأدمن

- **التاريخ:** 2027-01-02
- **`services.py`:** دالة `format_admin_datetime(value)` تحوّل الوقت إلى `Asia/Gaza` بـ `timezone.localtime()` وتُرجعه بصيغة `Y-m-d hh:mm AM/PM`، و`AM`/`PM` تُبنى يدوياً بالإنجليزية (لا ترجمة Django `ar` ولا `strftime("%p")` المعتمدة على لغة النظام). والقيمة الفارغة تُرجع نصاً فارغاً.
- **`beneficiaries/templatetags/admin_format.py` (جديد):** فلتر القالب `admin_datetime` يستخدم الدالة نفسها.
- **`_requests_table_section.html`:** `reviewed_at|default:updated_at|admin_datetime` في تبويبي المقبولة والمرفوضة (كان فلتر `date` يُطبَّق مرتين فتظهر الخانة فارغة)، و`submitted_at|admin_datetime` في تبويب قيد المراجعة.
- **`dashboard_views.py`:** الدالة في JSON نافذة الطلب (`submitted_at` و`reviewed_at`) وفي رد إنشاء حساب المراجع (`date_joined`). **`settings.html`:** الفلتر في عمود تاريخ إنشاء الحساب.
- **الاختبارات:** `beneficiaries/test_amend10_task49.py` (11 اختباراً: `TC-F88` و`TC-F89` ثم `TC-S72`، مع الظهر ومنتصف الليل). فشلت أولاً قبل التنفيذ.
- **التحقق:** `manage.py check` (0 issues)، و`manage.py test` (Ran 263 tests — OK).
- **المعاينة المحلية:** على قاعدة SQLite وهمية مؤقتة في مجلد خارج المشروع (`seed_demo_data` وحساب أدمن تجريبي)، حُذفت بعد الفحص، ولم تُلمس القاعدة المحلية. النتيجة: `12:30` UTC يظهر `02:30 PM` و`07:05` UTC يظهر `09:05 AM` في تبويبات الجدول الثلاثة ونافذة الطلب وتبويب الحسابات في الإعدادات.
- **المتبقي:** `TASK-50` ثم `TASK-51`، ثم دفعة النشر.
- **Commit:** `fix(amendment-10): show admin times in Gaza time with 12-hour AM/PM (TASK-49)`

### [TASK-50] — [تعديل 10.2] رسائل الأخطاء في نوافذ لوحة الأدمن

- **التاريخ:** 2027-01-02
- **نافذة الطلب (`_request_modal.html` و`requests.html`):** حُذف صندوق الخطأ أعلى النافذة (`req-modal-alert-box`)، ولكل صندوق إجراء (القبول والرفض وإعادة الفتح) سطر خطأ خاص به فوق أزراره (`req-approve-error` و`req-reject-error` و`req-reopen-error`). الدالة `showBoxError` تعرض الرسالة (الملاحظة الفارغة وأخطاء الخادم والاتصال) في صندوق الزر المضغوط وتنقل النافذة إليها، و`clearAlert` تمسح الأسطر الثلاثة عند فتح أي صندوق أو طلب.
- **نافذة الأسرة (`_family_modal.html` و`index.html`):** صندوق `modal-form-error-box` فوق زر الحفظ مباشرة تظهر فيه أخطاء الحفظ (إضافة وتعديل) مع الانتقال إليه. وعنوان القسم (`edit-form-section-title`) يصير "البيانات الأساسية لرب الأسرة" في الإضافة و"تعديل البيانات الأساسية لرب الأسرة" في التعديل. وصندوق النجاح أعلى النافذة ينتقل إليه أيضاً (`scrollIntoView`).
- **`base.html`:** نمط `.modal-box-error` لسطر الخطأ داخل الصناديق.
- **رسالة هوية الزوج/ة:** تنتهي بنقطة أصلاً في الكود الحالي ("رقم هوية الزوج/الزوجة: رقم الهوية يجب أن يتكون من 9 أرقام إنجليزية فقط.")، وظهرت كذلك في المعاينة، فلم يُعدَّل `services.py`. ويُغطيها اختبار يتحقق من النقطة.
- **الاختبارات:** `beneficiaries/test_amend10_task50.py` (12 اختباراً: `TC-F90` و`TC-F91` ثم `TC-S73`). فشل 7 منها قبل تعديل القوالب، ونجحت كلها بعده.
- **التحقق:** `manage.py check` (0 issues)، و`manage.py test` (Ran 275 tests — OK).
- **المعاينة المحلية:** على قاعدة SQLite وهمية مؤقتة خارج المشروع وحساب أدمن تجريبي، ولم تُلمس القاعدة المحلية. النتيجة: رسالة الملاحظة الفارغة تظهر داخل صندوق إعادة الفتح، وخطأ هوية الزوج/ة يظهر فوق زر "إضافة الأسرة"، وعنوان القسم في الإضافة دون "تعديل". **معاينة `TASK-46` المؤجلة:** حقلا عدد الأبناء الذكور والإناث يظهران في النموذج، ورسالة حدهما (متزوج، 3 أفراد، 2+1 أبناء) تظهر فوق زر الحفظ.
- **خارج النطاق:** خطأ حذف الأسرة ما زال يظهر أعلى النافذة (مع الانتقال إليه الآن).
- **المتبقي:** `TASK-51`، ثم دفعة النشر.
- **Commit:** `fix(amendment-10): show admin modal errors next to the action (TASK-50)`

### [TASK-49 و TASK-50] — رفع ونشر الدفعة الأولى من تعديل 10 على Production

- **التاريخ:** 2027-01-02
- **تغيير خطة النشر (بقرار المستخدم):** بدل دفعة واحدة بعد `TASK-51`، نُشرت `TASK-49` و`TASK-50` الآن، وتُنفَّذ `TASK-51` في محادثة جديدة ثم تُرفع وتُنشر في دفعة ثانية.
- **`git push` (بموافقة المستخدم):** بعد عرض قائمة الملفات (18 ملفاً، 3 commits، دون أسرار أو بيانات حقيقية): `89d020e..1fe162f` على `origin/main`.
- **النشر:** شغّل المستخدم `vercel --prod` من المجلد الرئيسي (لا ترحيلات ولا متغيرات بيئة جديدة، والمجلد الجديد `beneficiaries/templatetags/` داخل قائمة السماح)، وأصبح `https://mushahara-aid.vercel.app` على النسخة الجديدة.
- **التحقق:** `/login/` و`/dashboard/login/` تعملان (`200`)، و`/dashboard/requests/` يحوّل غير المسجّل إلى صفحة الدخول (`302`). والتحقق اليدوي من لوحة الأدمن على الإنتاج عند المستخدم.
- **المتبقي:** `TASK-51` ثم دفعة نشرها، و`TASK-48` (مؤجلة).

### [TASK-51] — نصوص واجهة المستفيد (تعديل 10.3)

- **التاريخ:** 2027-01-02
- **`review.html`:** "طفل (≤ 15 سنة)" صار "طفل (15 سنة أو أقل)" في بطاقة الفرد وفي قالب البطاقة الجديدة (`member-card-template`). ونص شارة الرفض (`rejection-note-banner`) صار "طلبك يحتاج إلى تعديل — يرجى مراجعة الملاحظة وتعديل البيانات ثم إعادة الإرسال:"، وهو نص واحد للمرفوض وللمقبول المعاد فتحه (كلاهما بحالة `rejected`).
- **`services.py` (`add_children_limit_error`):** رسالة المتزوج صارت "... إذا كان عدد الأفراد N والحالة الاجتماعية متزوج/ة، فأكبر عدد للأبناء M.".
- **تحديث الاختبارات القائمة:** `test_amend9_task42.py` (`MARRIED_7_MESSAGE`) و`tests.py` (`TC-F40`) بالنص الجديد. ولم يكن أي اختبار يتحقق من "≤" أو "تم رفض الطلب".
- **10.4:** لا تغيير (حد الأبناء `0` للمتزوج بفرد واحد، ونص "أضفت X أطفال"، وعرض الزوج/ة الأرمل/ة للقراءة فقط).
- **الاختبارات:** `beneficiaries/test_amend10_task51.py` (4 اختبارات: `TC-F92` ثم `TC-S74` للبطاقات والمرفوض والمعاد فتحه). فشلت الأربعة قبل التعديل، ونجحت بعده.
- **التحقق:** `manage.py check` (0 issues)، و`manage.py test` (Ran 279 tests — OK).
- **المعاينة المحلية:** على قاعدة SQLite وهمية مؤقتة خارج المشروع (أسرة وطلب مرفوض وهميان)، ولم تُلمس القاعدة المحلية. الشارة تظهر بالنص الجديد مع الملاحظة، وبطاقة الفرد الجديدة تعرض "طفل (15 سنة أو أقل)" ولا يوجد `≤` في الصفحة. **معاينة `TASK-44` المؤجلة:** على عرض جوال `375px` يلتف عنوان قسم الأفراد على أسطر داخل البطاقة دون تمرير أفقي.
- **المتبقي:** دفعة النشر الثانية (**[موافقة]** `git push` بعد عرض قائمة الملفات، و**[المستخدم]** `vercel --prod`)، و`TASK-48` (مؤجلة).
- **Commit:** `fix(amendment-10): neutral beneficiary texts on the review page (TASK-51)`

### [TASK-51] — رفع ونشر الدفعة الثانية من تعديل 10 على Production

- **التاريخ:** 2027-01-02
- **`git push` (بموافقة المستخدم):** بعد عرض قائمة الملفات (7 ملفات، commitان: `aa6db6f` للتوثيق و`b74ff23` للمهمة، دون أسرار أو بيانات حقيقية): `1fe162f..b74ff23` على `origin/main`.
- **النشر:** شغّل المستخدم `vercel --prod` من المجلد الرئيسي (لا ترحيلات ولا متغيرات بيئة جديدة)، وأصبح `https://mushahara-aid.vercel.app` على النسخة الجديدة.
- **التحقق:** `/login/` و`/dashboard/login/` تعملان (`200`)، و`/dashboard/requests/` يحوّل غير المسجّل إلى صفحة دخول الأدمن (`302`)، و`/review/` يحوّل غير المسجّل إلى صفحة الدخول (`302`). والتحقق اليدوي من نصوص `/review/` على الإنتاج عند المستخدم.
- **المتبقي:** `TASK-48` (مؤجلة). وبهذا اكتمل تعديل 10.
