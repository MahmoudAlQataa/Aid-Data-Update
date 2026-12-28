# تصميم قاعدة البيانات (Database Schema)

**المشروع:** Aid Data Update  
**المحرك:** SQLite (`db.sqlite3`)  
**المرجع:** [docs/PRD.md](file:///f:/Mahmoud/build-with-agents/Aid-Data-Update/docs/PRD.md)

---

## 1. المبادئ التصميمية

1. **فصل البيانات الأصلية عن طلبات التعديل:**
   - جداول البيانات الأصلية (`Family`, `FamilyMember`) تمثل الكشف المعتمد ولا يُسمح بتعديلها من واجهة المستفيد.
   - جداول طلبات التعديل (`UpdateRequest`, `UpdateRequestMember`) تحفظ مسودة/طلب رب الأسرة بحالة `قيد المراجعة` حتى يراجعه المسؤول مستقبلاً.
2. **ديناميكية القوائم المنسدلة (Lookup Tables):**
   - جميع القوائم المنسدلة (`الجنس`، `الحالة الاجتماعية`، `وضع السكن`، `نوع الحالة الخاصة`، `نوع الإصابة`) مخزنة في جداول مرجعية، ليتمكن الأدمن مستقبلاً من إضافة أو تعديل أو تعطيل الخيارات دون تغيير الكود.
3. **بطاقة الفرد الموحدة (Unified Member Model):**
   - كل فرد (أو الزوج/رب الأسرة) يحمل حقول `Boolean` للحالات المطبقة عليه مع حقول التواريخ/النوع المرتبطة بها، مما يمنع تكرار السجل لنفس الشخص عند اجتماع أكثر من حالة.

---

## 2. الجداول المرجعية للقوائم المنسدلة (Lookup Tables)

تشترك الجداول المرجعية الخمسة في البنية التالية:
- `id`: Integer (PK)
- `name_ar`: CharField(100, unique=True) — النص المعروض للمستخدم
- `code`: CharField(50, unique=True) — معرّف ثابت برمجياً للحالات الشرطية (مثل `married`, `widowed`, `single`, `divorced`)
- `is_active`: BooleanField(default=True) — للتحكم في الظهور دون حذف تاريخي
- `sort_order`: PositiveSmallIntegerField(default=0)

### الجداول الخمسة وقيمها الابتدائية (Seed Data):
1. **`Gender` (الجنس):** `ذكر` (`male`)، `أنثى` (`female`)
2. **`MaritalStatus` (الحالة الاجتماعية):** `متزوج/ة` (`married`)، `عازب/ة` (`single`)، `أرمل/ة` (`widowed`)، `مطلق/ة` (`divorced`)
3. **`HousingStatus` (وضع السكن):** `خيمة` (`tent`)، `نازح في منزل` (`displaced_home`)، `منزل متضرر بشدة` (`severely_damaged`)، `منزل متضرر جزئياً` (`partially_damaged`)، `منزل سليم` (`intact_home`)، `مستأجر` (`rented`)
4. **`SpecialCaseType` (نوع الحالة الخاصة):** `مريض القلب` (`heart_disease`)، `ذوي إعاقة` (`disability`)، `كبار سن` (`elderly`)، `كفيف` (`blind`)
5. **`InjuryType` (نوع الإصابة):** `بتر` (`amputation`)، `شلل` (`paralysis`)، `حروق` (`burns`)، `كسور / شظايا` (`fractures_shrapnel`)، `إعاقة حركية` (`mobility_impairment`)، `أخرى` (`other`)

---

## 3. جداول البيانات الأصلية (Original / Approved Data)

### 3.1 `Family` (الأسرة — البيانات الأصلية)
| الحقل | النوع | القيود | الوصف |
| --- | --- | --- | --- |
| `id` | AutoField | PK | المعرّف الداخلي |
| `head_national_id` | CharField(9) | Unique, Index | رقم هوية رب الأسرة (9 أرقام) |
| `head_full_name` | CharField(150) | Not Null | اسم رب الأسرة رباعي |
| `head_gender` | FK(`Gender`) | Protect | الجنس |
| `head_birth_date` | DateField | Null, Blank | تاريخ ميلاد رب الأسرة (القسم 11) |
| `marital_status` | FK(`MaritalStatus`) | Protect | الحالة الاجتماعية |
| `mobile_1` | CharField(10) | Not Null | رقم الجوال الأساسي (`05xxxxxxxx`) |
| `mobile_2` | CharField(10) | Blank, Null | رقم الجوال الثانوي (اختياري) |
| `family_size` | PositiveSmallIntegerField | Not Null | عدد الأفراد |
| `housing_status` | FK(`HousingStatus`) | Protect | وضع السكن |
| `head_is_injured` | BooleanField | Default=False | هل رب الأسرة جريح |
| `head_injury_date` | DateField | Null, Blank | تاريخ إصابة رب الأسرة |
| `head_injury_type` | FK(`InjuryType`) | Null, Blank, Protect | نوع إصابة رب الأسرة |
| `head_injury_notes` | TextField | Blank | وصف الإصابة/ملاحظات (اختياري) |
| `head_is_special_case` | BooleanField | Default=False | هل رب الأسرة حالة خاصة |
| `head_special_case_type` | FK(`SpecialCaseType`) | Null, Blank, Protect | نوع الحالة الخاصة لرب الأسرة |
| `head_special_case_notes` | TextField | Blank | وصف الحالة/ملاحظات (اختياري) |
| `spouse_national_id` | CharField(9) | Null, Blank, Index | رقم هوية الزوج/الزوجة |
| `spouse_full_name` | CharField(150) | Blank | اسم الزوج/الزوجة |
| `spouse_is_injured` | BooleanField | Default=False | هل الزوج جريح |
| `spouse_injury_date` | DateField | Null, Blank | تاريخ إصابة الزوج |
| `spouse_injury_type` | FK(`InjuryType`) | Null, Blank, Protect | نوع إصابة الزوج |
| `spouse_injury_notes` | TextField | Blank | وصف الإصابة/ملاحظات للزوج (اختياري) |
| `spouse_is_martyr` | BooleanField | Default=False | هل الزوج شهيد |
| `spouse_martyrdom_date` | DateField | Null, Blank | تاريخ استشهاد الزوج |
| `spouse_is_special_case` | BooleanField | Default=False | هل الزوج حالة خاصة |
| `spouse_special_case_type` | FK(`SpecialCaseType`) | Null, Blank, Protect | نوع الحالة الخاصة للزوج |
| `spouse_special_case_notes` | TextField | Blank | وصف الحالة/ملاحظات للزوج (اختياري) |
| `last_updated_by` | FK(`User`) | Null, Blank, Set_Null | آخر مسؤول قام بتعديل السجل يدوياً |
| `created_at` | DateTimeField | auto_now_add | تاريخ الإنشاء |
| `updated_at` | DateTimeField | auto_now | تاريخ آخر تحديث |

### 3.2 `FamilyMember` (أفراد الأسرة ذوو الحالات — البيانات الأصلية)
| الحقل | النوع | القيود | الوصف |
| --- | --- | --- | --- |
| `id` | AutoField | PK | المعرّف |
| `family` | FK(`Family`) | Cascade | الأسرة المرتبط بها |
| `national_id` | CharField(9) | Not Null | رقم هوية الفرد (9 أرقام) |
| `full_name` | CharField(150) | Not Null | اسم الفرد |
| `is_orphan` | BooleanField | Default=False | يتيم |
| `is_child` | BooleanField | Default=False | طفل (≤ 15 سنة) |
| `birth_date` | DateField | Null, Blank | تاريخ الميلاد (إجباري لليتيم أو الطفل) |
| `is_injured` | BooleanField | Default=False | جريح |
| `injury_date` | DateField | Null, Blank | تاريخ الإصابة |
| `injury_type` | FK(`InjuryType`) | Null, Blank, Protect | نوع الإصابة |
| `injury_notes` | TextField | Blank | وصف الإصابة/ملاحظات (اختياري) |
| `is_martyr` | BooleanField | Default=False | شهيد (حصري) |
| `martyrdom_date` | DateField | Null, Blank | تاريخ الاستشهاد |
| `is_special_case` | BooleanField | Default=False | حالة خاصة |
| `special_case_type` | FK(`SpecialCaseType`) | Null, Blank, Protect | نوع الحالة الخاصة |
| `special_case_notes` | TextField | Blank | وصف الحالة/ملاحظات (اختياري) |

- **قيد فريد (Unique Constraint):** `("family", "national_id")` لمنع تكرار نفس الفرد داخل نفس الأسرة.

---

## 4. جداول طلبات التعديل (Staging / Update Requests)

### 4.1 `UpdateRequest` (طلب تعديل الأسرة)
يحمل نفس حقول `Family` (باستثناء عدم تغيير `head_national_id`) مضافاً إليها حقول تتبع الطلب:
- `family`: `OneToOneField(Family, on_delete=CASCADE)` *(في MVP لكل أسرة طلب واحد نشط يعرض حالتها: `pending` قيد المراجعة أو `approved` تم قبوله أو `rejected` مرفوض؛ وعند عدم وجود سجل تُعرض الحالة في الواجهة كـ `لم يقدم بعد`)*.
- `status`: CharField(20) — القيم: `pending` (`قيد المراجعة`) | `approved` (`تم قبوله`) | `rejected` (`مرفوض — يرجى التعديل`).
- `rejection_note`: TextField(blank=True) — ملاحظة الرفض الموجهة للمستفيد (اختيارية).
- `reviewed_by`: `FK(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")` — المسؤول الذي قام بمراجعة الطلب (قبول/رفض).
- `reviewed_at`: DateTimeField(null=True, blank=True) — وقت المراجعة والاعتماد أو الرفض.
- `submitted_at`: DateTimeField(auto_now_add=True)
- `updated_at`: DateTimeField(auto_now=True)

### 4.2 `UpdateRequestMember` (أفراد الأسرة ضمن طلب التعديل)
- `update_request`: `FK(UpdateRequest, on_delete=CASCADE)`
- نفس حقول `FamilyMember` بالكامل، مع قيد فريد `("update_request", "national_id")`.

---

## 5. العلاقة بين الجداول

```text
Lookup Tables (Gender, MaritalStatus, HousingStatus, SpecialCaseType, InjuryType)
        ▲
        │ (FK Protect)
   ┌────┴─────────────────┐
   │ Family (Original)    │──< FamilyMember (Original)
   └────┬─────────────────┘
        │ 1:1 (Staging)
   ┌────▼─────────────────┐
   │ UpdateRequest        │──< UpdateRequestMember (Staging)
   └──────────────────────┘
```

- **عند عرض صفحة المراجعة:**
  - إذا وُجد `UpdateRequest` للأسرة، تُقرأ البيانات المعروضة من `UpdateRequest` و `UpdateRequestMember`.
  - إذا لم يوجد `UpdateRequest`، تُعرض الحالة `لم يقدم بعد` وتُقرأ البيانات الأولية من `Family` و `FamilyMember`.
- **عند الضغط على "حفظ" (واجهة المستفيد):**
  - يُنشأ أو يُحدّث سجل `UpdateRequest` بحالة `pending` (`قيد المراجعة`) وتُحفظ قائمة `UpdateRequestMember` دون المساس بـ `Family` أو `FamilyMember`.

---

## 7. اعتبارات المرحلة الثانية — المحور الثاني (واجهة معالجة الطلبات)

1. **حالة الطلب المرفوض (`rejected`):**
   - تضاف حالة `rejected` إلى قائمة حالات `UpdateRequest`.
   - عند الرفض: يُحفظ سبب الرفض في `rejection_note` واسم المراجع في `reviewed_by` ووقت اللحظة في `reviewed_at`.
   - تبقى سجلات `UpdateRequest` و `UpdateRequestMember` محفوظة دون حذف، بحيث عندما يدخل المستفيد لصفحة `/review/` يرى آخر بياناته ويعدلها مع ظهور التنبيه.
   - عند إعادة إرسال الطلب من المستفيد: تعود الحالة تلقائياً إلى `pending` وتُمسح `rejection_note`.

2. **اعتماد الطلب وترحيل البيانات (`approved`):**
   - عند ضغط "قبول الطلب" من لوحة الأدمن، تُنفذ الخطوات التالية داخل معاملة ذرية (`@transaction.atomic`):
     1. نسخ كامل بيانات `UpdateRequest` إلى سجل `Family` المرتبط، وتحديث `last_updated_by` بالمسؤول الحالي.
     2. حذف أفراد `FamilyMember` المرتبطين بالأسرة واستبدالهم بأفراد جدد منسوخين من `UpdateRequestMember`.
     3. تحديث `UpdateRequest.status` إلى `approved` وتعيين `reviewed_by` و `reviewed_at`.
   - يضمن ذلك تحديث الكشف المعتمد فوراً دون أي ازدواجية أو تعارض.

- **عدم الحاجة لجداول جديدة:** تعتمد واجهة الأدمن في المحور الأول على الجداول الحالية (`Family`, `FamilyMember`, `UpdateRequest` والجداول المرجعية الخمسة)، بالإضافة إلى جدول مستخدمي Django المدمج (`auth_user` مع `is_staff=True`) لإدارة دخول المسؤولين.
- **تعديل/إضافة/حذف `Family` من واجهة الأدمن:**
  - التعديل والإضافة في المحور الأول يتمّان مباشرة على جدول `Family` مع تطبيق قيود التحقق والتفرد (`head_national_id` فريد من 9 أرقام، `mobile_1` يبدأ بـ `05`).
  - حذف سجل `Family` يؤدي تلقائياً عبر `on_delete=CASCADE` إلى حذف كافة السجلات المرتبطة به في `FamilyMember` و `UpdateRequest` و `UpdateRequestMember`.
  - تُقرأ "حالة الطلب" في جدول الأدمن من علاقة `Family` مع `UpdateRequest` (`لم يقدم بعد` عند عدم وجود سجل، أو `pending` / `approved` عند وجوده).

---

## 8. اعتبارات المرحلة الثانية — المحور الثالث (صفحة الإعدادات)

1. **عدم الحاجة لجداول أو ترحيلات جديدة:**
   - تعتمد صفحة الإعدادات (`/dashboard/settings/`) بالكامل على الجداول المرجعية القائمة (`HousingStatus`، `SpecialCaseType`، `InjuryType`) وجدول مستخدمي Django المدمج (`auth_user`).
   - تبقى قائمتا `Gender` و`MaritalStatus` خارج نطاق الإضافة/التعديل/الحذف في واجهة الإعدادات لحماية المنطق الشرطي.

2. **قواعد الحذف والتعطيل للقوائم المنسدلة:**
   - روابط القوائم المنسدلة في `Family` و`UpdateRequest` و`FamilyMember` و`UpdateRequestMember` مضبوطة بـ `on_delete=PROTECT` لحماية السجلات التاريخية.
   - قبل الحذف النهائي لقيمة في أي من القوائم الثلاث، يُتحقق من عدم استخدامها في الجداول الأربعة؛ وعند وجود استخدام يُمنع الحذف ويُتاح التبديل على `is_active` (`True`/`False`).

3. **توليد الحقول التلقائية للقوائم المنسدلة:**
   - تستقبل الواجهة `name_ar` فقط؛ وعند الإضافة يُولَّد `code` تلقائياً وبشكل فريد في الخلفية، ويُضبط `sort_order` تلقائياً في نهاية القائمة (`max(sort_order) + 1`).

4. **صلاحية الأدمن الرئيسي وحذف حسابات المراجعين:**
   - يُحدَّد الأدمن الرئيسي بمطابقة `request.user.username` مع متغير البيئة `ADMIN_USERNAME` (المحمل من ملف `.env` في `config/settings.py`).
   - الحسابات المضافة من الإعدادات تُنشأ بـ `is_staff=True` و`is_superuser=False`، ولا يظهر حساب `ADMIN_USERNAME` ضمن القائمة القابلة للحذف.
   - حقول `UpdateRequest.reviewed_by` و`Family.last_updated_by` مضبوطة بـ `on_delete=models.SET_NULL`، لذا فإن حذف أي مراجع يُبقي كافة سجلات المراجعة والتعديل سليمة دون حذف.

5. **سياسة التحقق في واجهة الإعدادات:**
   - كلمة المرور (عند التغيير الشخصي أو عند إضافة مراجع جديد): الشرط الوحيد للطول هو **8 أحرف على الأقل**.
   - اسم المستخدم (عند إضافة مراجع جديد): **حرفان على الأقل** وفريد في `auth_user`.

---

## 9. التعديلات المعتمدة ما قبل المرحلة الثالثة (Schema Amendments)

1. **إضافة حقلي الأبناء في `BaseFamilyData` (`Family` و`UpdateRequest`):**
   - `male_children_count`: `PositiveSmallIntegerField(null=True, blank=True)` — عدد الأبناء الذكور.
   - `female_children_count`: `PositiveSmallIntegerField(null=True, blank=True)` — عدد الأبناء الإناث.
   - في واجهة المستفيد (`/review/`): الحقلان إجباريان (`>= 0`) وبشرط `male_children_count + female_children_count <= family_size`.

2. **إضافة حقل `gender` في `BaseMemberData` (`FamilyMember` و`UpdateRequestMember`):**
   - `gender`: `ForeignKey(Gender, on_delete=models.PROTECT, null=True, blank=True, related_name="+")` — جنس الفرد.
   - في واجهة المستفيد (`/review/`): إجباري لكل فرد في جميع الحالات.

3. **تخفيف قيود قاعدة البيانات على `Family` و`FamilyMember` لدعم الإضافة الإدارية السريعة واستيراد الإكسل:**
   - في `BaseFamilyData`: السماح بالقيم الفارغة (`null=True, blank=True`) للحقول التي كانت إجبارية على مستوى النموذج سابقاً (`head_full_name`, `head_gender`, `marital_status`, `family_size`, `housing_status`)، بحيث يبقى `head_national_id` و`mobile_1` فقط إلزاميين عند الإضافة/التعديل من لوحة الأدمن أو عند الاستيراد من الإكسل.
   - تبقى جميع قواعد الإلزام والتحقق الصارم مطبقة في طبقة الخدمة الخاصة بواجهة المستفيد (`/review/`).

4. **قاعدة البيانات التجريبية وبيئة النشر:**
   - يتم حذف قاعدة البيانات التجريبية المحلية (`db.sqlite3`) وإعادة إنشائها بعد تطبيق الترحيلات الجديدة وإعادة تشغيل `seed_demo_data`.
   - للمرحلة الثالثة (النشر): يُعتمد **Neon Postgres** على **Vercel** عبر `DATABASE_URL` في الإنتاج، مع بقاء **SQLite** للتطوير المحلي.

---

## 10. إضافات المرحلة الثالثة (Phase 3 Schema Additions)

1. **جدول `LoginAttempt` (حماية تسجيل الدخول من التخمين — `docs/PRD.md` القسم 7.3):**
   - `key`: `CharField(max_length=150, unique=True, db_index=True)` — مفتاح العداد بصيغة `ben-id:<رقم الهوية>` أو `staff-user:<اسم المستخدم>` أو `ip:<العنوان>`.
   - `failures`: `PositiveIntegerField(default=0)` — عدد المحاولات الفاشلة المتتالية.
   - `first_failure_at`: `DateTimeField(null=True, blank=True)` — بداية نافذة العد (لحد الـ IP خلال 15 دقيقة).
   - `locked_until`: `DateTimeField(null=True, blank=True)` — نهاية القفل؛ القفل فعّال إذا كانت القيمة في المستقبل.
   - `updated_at`: `DateTimeField(auto_now=True)`.
   - يُحفظ في قاعدة البيانات (وليس في الذاكرة أو `LocMemCache`) لأن نسخ Vercel المؤقتة لا تتشارك الذاكرة.
   - لا يرتبط بأي جدول آخر، ولا يمس بيانات `Family` أو `UpdateRequest`.

2. **لا تغييرات على جداول البيانات الأصلية للاستيراد:** جداول `Family` و`FamilyMember` تقبل الحقول الناقصة منذ التعديلات (القسم 9)، ويبقى `head_national_id` (فريد) و`mobile_1` إلزاميين. أي تغيير إضافي يظهر أثناء كتابة أمر الاستيراد يتطلب موافقة المستخدم أولاً.

---

## 11. تعديلات ما بعد المرحلة الثالثة (Post-Phase 3 Schema Amendments)

1. **إضافة حقل `head_birth_date` في `BaseFamilyData` (`Family` و`UpdateRequest`) — `docs/PRD.md` تعديل 4:**
   - `head_birth_date`: `DateField(null=True, blank=True)` — تاريخ ميلاد رب الأسرة.
   - الترحيل يضيف عموداً يقبل `null` فقط، ولا يغيّر أو يحذف أي بيانات قائمة؛ وتبقى قيمته فارغة للأسر الحالية.
   - الإلزام (إجباري) مطبق في طبقة الخدمة لواجهة المستفيد (`/review/`) فقط، والحقل اختياري في لوحة الأدمن وفي الاستيراد.
   - على الإنتاج: يُطبَّق الترحيل على Neon **قبل** نشر الكود الجديد، لأن الكود الجديد يقرأ العمود.
2. **تعديل 6 (تحسين واجهة المستفيد):** لا يغيّر قاعدة البيانات. قاعدة تعدد الزوجات (كل زوجة أسرة مستقلة والزوج في `spouse_national_id` عند كل واحدة) يدعمها التصميم الحالي لأن `spouse_national_id` غير فريد (`db_index` فقط).
