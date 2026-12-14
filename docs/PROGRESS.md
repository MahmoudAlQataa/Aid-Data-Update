# سجل التقدم (Progress Log)

يتتبع هذا الملف حالة المراحل والمهام المنجزة في مشروع **Aid Data Update**.

---

## الحالة الحالية

- **المرحلة الحالية:** اكتملت مهام Phase 1 — MVP (`TASK-01` إلى `TASK-06`) ومهام **Phase 2 — المحور الأول (الواجهة الرئيسية للأدمن: `TASK-07` إلى `TASK-10`)** بنجاح.
- **نطاق التركيز الحالي:** مناقشة واعتماد تفاصيل **المحور الثاني** (واجهة معاينة ومراجعة طلبات التأكيد/التعديل: قبول أو رفض الطلبات) ثم صفحة الإعدادات لإدارة حسابات الموظفين.

### حالة تخطيط المرحلة الثانية (Phase 2 — لوحة تحكم الأدمن)

1. **المحور الأول (معتمد وجاهز للتنفيذ — `TASK-07` إلى `TASK-10`):** الواجهة الرئيسية للأدمن (`/dashboard/`)
   - دخول/خروج مستقل للمسؤولين (`/dashboard/login/`، `/dashboard/logout/`).
   - جدول البيانات الأساسية (`رقم الهوية`، `الاسم`، `الجوال`، `الجوال 2`، `الجنس`، `الحالة الاجتماعية`، `عدد الأفراد`، `هوية الزوج`، `اسم الزوج`، `وضع السكن`، `حالة الطلب`) بواقع 50 سجلاً لكل صفحة.
   - فلاتر بسيطة + بحث لحظي فوري (Live Search) على مستوى قاعدة البيانات كاملة في حقل واحد ذكي يبحث في بيانات رب الأسرة والزوج معاً.
   - زر **"معاينة"** واحد لكل صف يفتح نافذة قراءة فقط (شاملة الأفراد الفرعيين `FamilyMember`)، ومن داخلها أزرار: **"تعديل البيانات الأساسية"** (يحدث `Family` فقط دون المساس بحالة الطلب)، و**"حذف الأسرة"** (مع تأكيد)، و**"مراجعة طلب التعديل"** (عند حالة `قيد المراجعة` للربط مع المحور الثاني)، بالإضافة لزر **"إضافة أسرة"** فوق الجدول.

2. **المحور الثاني (مؤجل للمناقشة):** واجهة معاينة ومراجعة طلبات التأكيد/التعديل (قبول أو رفض الطلبات)، تليها صفحة الإعدادات لإدارة حسابات الموظفين.

---

## سجل المراحل

| المرحلة | الوصف | الحالة | ملاحظات |
| --- | --- | --- | --- |
| تهيئة المشروع | إنشاء مشروع Django والبيئة الافتراضية وملف `README.md` | منجز | مبدئي |
| إعداد بيئة العمل | إنشاء `AGENTS.md` وملفات التتبع (`PROGRESS.md`, `LESSONS.md`) | منجز | معتمد |
| مناقشة قصص المستخدمين و PRD | حسم المتطلبات وإنشاء `docs/PRD.md` | منجز | شمل القوائم الديناميكية وبطاقة الفرد الموحدة |
| تصميم قاعدة البيانات | إعداد `database/schema.md` | منجز | فصل البيانات الأصلية عن طلبات التعديل |
| تخطيط المهام | إعداد `docs/TASKS.md` (5 مهام صغيرة للـ MVP) | منجز | جاهز للتنفيذ بدءاً من `TASK-01` |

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

---

## نقاط التوقف والمزامنة (Checkpoints & Sync)

### [CHECKPOINT] — رفع وحفظ كود المرحلة الأولى (Phase 1 MVP) على GitHub

- **التاريخ:** 2026-12-13
- **ما تم إنجازه:** ربط المشروع بمستودع GitHub البعيد على الفرع `main` ورفع كافة التزامات المرحلة الأولى (`TASK-01` إلى `TASK-05`) لتكون نقطة مرجعية أساسية (Breakpoint) وسجل تاريخي قبل البدء بأي إضافات أو الانتقال للمرحلة الثانية.
- **المستودع:** [https://github.com/MahmoudAlQataa/Aid-Data-Update](https://github.com/MahmoudAlQataa/Aid-Data-Update)
- **الحالة:** `origin/main` متطابق مع الفرع المحلي بالكامل.
