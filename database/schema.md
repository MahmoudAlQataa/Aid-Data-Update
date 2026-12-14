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
- `family`: `OneToOneField(Family, on_delete=CASCADE)` *(في MVP لكل أسرة طلب واحد نشط يعرض حالتها: `pending` قيد المراجعة أو `approved` تم قبوله؛ وعند عدم وجود سجل تُعرض الحالة في الواجهة كـ `لم يقدم بعد`)*.
- `status`: CharField(20) — القيم: `pending` (`قيد المراجعة`) | `approved` (`تم قبوله`).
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

## 6. اعتبارات المرحلة الثانية — المحور الأول (واجهة الأدمن الرئيسية)

- **عدم الحاجة لجداول جديدة:** تعتمد واجهة الأدمن في المحور الأول على الجداول الحالية (`Family`, `FamilyMember`, `UpdateRequest` والجداول المرجعية الخمسة)، بالإضافة إلى جدول مستخدمي Django المدمج (`auth_user` مع `is_staff=True`) لإدارة دخول المسؤولين.
- **تعديل/إضافة/حذف `Family` من واجهة الأدمن:**
  - التعديل والإضافة في المحور الأول يتمّان مباشرة على جدول `Family` مع تطبيق قيود التحقق والتفرد (`head_national_id` فريد من 9 أرقام، `mobile_1` يبدأ بـ `05`).
  - حذف سجل `Family` يؤدي تلقائياً عبر `on_delete=CASCADE` إلى حذف كافة السجلات المرتبطة به في `FamilyMember` و `UpdateRequest` و `UpdateRequestMember`.
  - تُقرأ "حالة الطلب" في جدول الأدمن من علاقة `Family` مع `UpdateRequest` (`لم يقدم بعد` عند عدم وجود سجل، أو `pending` / `approved` عند وجوده).
