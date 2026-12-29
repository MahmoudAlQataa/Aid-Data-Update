# دليل النشر والتشغيل (Deployment Guide)

يوثّق هذا الملف تشغيل **Aid Data Update** على الإنتاج: **Vercel** للتطبيق و**Neon Postgres** لقاعدة البيانات.
لا يحتوي على أي قيمة سرية. القيم الحقيقية موجودة فقط في `.env` المحلي وفي إعدادات مشروع Vercel.

> **مراجع رسمية (رُوجعت 2026-12-27):**
> - Neon: `https://neon.com/docs/manage/backup-pg-dump` و`https://neon.com/docs/import/migrate-from-postgres` و`https://neon.com/docs/postgres/backup-restore/history-window`
> - Vercel: `https://vercel.com/docs/cli/deploy` و`https://vercel.com/docs/cli/redeploy` و`https://vercel.com/docs/cli/promote`

---

## 1. البنية

| المكوّن | الخدمة | ملاحظات |
| --- | --- | --- |
| التطبيق | Vercel (مشروع `mushahara-aid`، Python 3.13 من `.python-version`) | Django يُكتشف تلقائياً، و`collectstatic` يعمل وقت البناء، ولا يوجد `vercel.json`. |
| قاعدة البيانات | Neon Postgres (منطقة AWS Frankfurt) | فرع `production` للبيانات الحقيقية، وفرع `dev` للبيانات التجريبية. |
| الملفات الثابتة | `whitenoise` | تُقدَّم من التطبيق نفسه. |
| الملفات المرفوعة | `.vercelignore` (قائمة سماح) | تُرفع `beneficiaries/` و`config/` و`manage.py` و`requirements.txt` و`.python-version` فقط. |

---

## 2. متغيرات البيئة

| المتغير | Vercel Production | Vercel Preview | `.env` المحلي | الوصف |
| --- | --- | --- | --- | --- |
| `DJANGO_SECRET_KEY` | ✅ (Sensitive) | ✅ (Sensitive، مختلف عن Production) | اختياري | إلزامي عند `DJANGO_DEBUG=False`. |
| `DJANGO_DEBUG` | `False` | `False` | `True` | الافتراضي `False`. |
| `DATABASE_URL` | ✅ رابط فرع `production` المجمّع (Sensitive) | ✅ رابط فرع `dev` (Sensitive) | مؤقتاً فقط عند العمل على Neon | فارغ أو معلَّق ← SQLite. |
| `ADMIN_USERNAME` | ✅ | ✅ | ✅ | اسم الأدمن الرئيسي (يتحكم في تبويب إدارة الحسابات). |
| `ADMIN_PASSWORD` و`ADMIN_EMAIL` | ❌ | ❌ | ✅ | يستخدمهما `create_initial_admin` محلياً فقط. |
| `DJANGO_ALLOWED_HOSTS` و`DJANGO_CSRF_TRUSTED_ORIGINS` | اختياري | اختياري | — | نطاقات `*.vercel.app` تُضاف تلقائياً من متغيرات Vercel النظامية. |
| `ADMIN_CONTACT_PHONE` | ✅ | ✅ | اختياري | رقم جوال المسؤول في فوتر صفحتي المستفيد ورسالة القبول (تعديل 6). ليس سرياً لكنه لا يُكتب في المستودع العام. إذا كان فارغاً يُخفى سطر التواصل. |

- أي تغيير في متغير بيئة على Vercel لا يصل للموقع إلا بعد **نشر جديد أو إعادة نشر** (القسم 5).

- يجب أن يبقى خيار **Automatically expose System Environment Variables** مفعّلاً في Vercel، لأن `VERCEL_URL` و`VERCEL_BRANCH_URL` و`VERCEL_PROJECT_PRODUCTION_URL` تُضاف إلى `ALLOWED_HOSTS` و`CSRF_TRUSTED_ORIGINS`.
- لتوليد مفتاح سري جديد محلياً (يُنسخ مباشرة إلى Vercel ولا يُحفظ في أي ملف):

```powershell
.\venv\Scripts\python.exe -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

---

## 3. روابط Neon: المجمّع والمباشر

- **التطبيق والأوامر (`migrate` و`import_excel`):** الرابط **المجمّع** (المضيف يحتوي `-pooler`).
- **النسخ الاحتياطي والاسترجاع (`pg_dump` و`pg_restore`):** الرابط **المباشر** (بدون `-pooler`، بإلغاء خيار Connection pooling في نافذة Connect)، لأن Neon لا ينصح بتشغيلهما عبر PgBouncer.

---

## 4. تشغيل الأوامر على Neon من جهاز المستخدم

1. ضع رابط الفرع المطلوب في سطر `DATABASE_URL` في `.env` المحلي (دون مشاركة قيمته).
2. شغّل الأوامر المطلوبة:

```powershell
.\venv\Scripts\python.exe manage.py migrate
```

```powershell
.\venv\Scripts\python.exe manage.py create_initial_admin
```

```powershell
.\venv\Scripts\python.exe manage.py import_excel DB-in-Excel/DBinExcel.xlsx --dry-run
```

```powershell
.\venv\Scripts\python.exe manage.py import_excel DB-in-Excel/DBinExcel.xlsx
```

3. **أعد `.env` إلى SQLite** بتعليق سطر `DATABASE_URL` (إضافة `#` في بدايته) فور الانتهاء، لأن `manage.py` **والاختبارات** تتصل بـ Neon ما دام السطر مفعّلاً.

> - لا يُشغَّل `seed_demo_data` على فرع `production` (والأمر يرفض العمل عند `DJANGO_DEBUG=False`).
> - `import_excel` لا يكرر الأسر الموجودة مسبقاً، فإعادة تشغيله آمنة. ملف الـ log يُكتب في `logs/` محلياً (غير متتبَّع).

### إعادة تعيين كلمة مرور مراجع نسيها

لوحة Django الافتراضية (`/admin/`) معطّلة (ترجع `404`)، وتتم إدارة الحسابات من `/dashboard/` فقط. لإعادة تعيين كلمة مرور مراجع يوجد طريقان:

1. **من صفحة الإعدادات (الأبسط):** يدخل المسؤول الرئيسي إلى `/dashboard/settings/`، فيحذف حساب المراجع ثم ينشئه من جديد بالاسم نفسه وكلمة مرور جديدة.
2. **بأمر `changepassword` من جهاز المستخدم:** بعد ضبط `DATABASE_URL` على الفرع المطلوب كما في الخطوة 1 أعلاه:

```powershell
.\venv\Scripts\python.exe manage.py changepassword <اسم_المستخدم>
```

   يطلب الأمر كلمة المرور الجديدة مرتين بإدخال مخفي، ثم **أعد `.env` إلى SQLite** فوراً.

---

## 5. النشر وإعادة النشر (Vercel CLI من طرفية المستخدم)

1. قبل كل نشر: `git status` نظيف، و`manage.py check` و`manage.py test` ناجحان على SQLite.
2. عند إضافة ترحيل جديد: طبّقه على فرع `production` أولاً (القسم 4) ثم انشر.
3. النشر على Production:

```powershell
vercel deploy --prod
```

4. النشر التجريبي (Preview، متصل بفرع `dev`):

```powershell
vercel deploy
```

5. **إعادة النشر** (مثلاً بعد تغيير متغير بيئة):

```powershell
vercel redeploy <deployment-url>
```

6. **التراجع** إلى نشر سابق: من لوحة Vercel (Deployments) أو بترقية نشر Production سابق:

```powershell
vercel promote <older-production-deployment-url>
```

### فحص ما بعد النشر (`TC-S43`)

على رابط الإنتاج `https://mushahara-aid.vercel.app`:
- [ ] صفحة دخول المستفيد تفتح (RTL) وتحويل `http` إلى `https`.
- [ ] صفحة الدخول تعرض الهيدر "إغاثية المشاهرة" وبطاقة التعليمات، والفوتر برقم المسؤول الصحيح (تعديل 6).
- [ ] الدخول بأسرة حقيقية وحفظ طلب بحالة `قيد المراجعة`.
- [ ] دخول لوحة الأدمن (`/dashboard/login/`) ومراجعة الطلب.
- [ ] تحميل الملفات الثابتة (CSS).
- [ ] صفحة غير موجودة تعطي 404 عادية دون صفحة Debug.

---

## 6. النسخ الاحتياطي الدوري (`pg_dump`)

- **متى:** أسبوعياً على الأقل، وقبل أي ترحيل أو استيراد على فرع `production`.
- **أين:** مجلد `backups/` في جذر المشروع (مستثنى في `.gitignore` ولا يُرفع إلى Vercel)، ويُفضَّل نسخه أيضاً إلى وسيط خارجي آمن، لأن الملف يحتوي بيانات شخصية حقيقية.
- **الإصدار:** يجب أن يكون إصدار `pg_dump`/`pg_restore` **مساوياً أو أحدث** من إصدار Postgres على Neon. تحقق بـ `pg_dump -V` مقابل `SELECT version();` على Neon. المثبّت على جهاز المستخدم (منذ 2026-12-28) أدوات سطر الأوامر لـ PostgreSQL **18.7** فقط (حزمة winget `PostgreSQL.PostgreSQL.18` دون خادم)، وخادم Neon 18.7.
- **الرابط المباشر:** الروابط المستخدمة في `.env` وVercel مجمّعة (فيها `-pooler`). للحصول على الرابط المباشر لفرع `production`: من **Connect** في Neon اختر الفرع وألغِ تفعيل **Connection pooling**، أو احذف `-pooler` من اسم المضيف فقط.
- **الأمر** (بالرابط المباشر في متغير جلسة مؤقت، بإدخال مخفي (`-MaskInput` يحتاج PowerShell 7) حتى لا يظهر على الشاشة ولا يُحفظ في سجل الأوامر):

```powershell
$env:NEON_DIRECT_URL = Read-Host "Neon direct URL" -MaskInput
```

```powershell
pg_dump -Fc -v -d $env:NEON_DIRECT_URL -f "backups\aid_$(Get-Date -Format yyyyMMdd_HHmm).dump"
```

```powershell
Remove-Item Env:NEON_DIRECT_URL
```

- **التحقق من الملف** (يعرض البنية فقط دون البيانات): يجب أن يظهر `Dumped from database version: 18.x` و`Dumped by pg_dump version: 18.x` ومدخلات `TABLE DATA` لجداول `beneficiaries_*`:

```powershell
pg_restore --list "backups\<file>.dump" | Select-Object -First 12
```

> **نافذة الاسترجاع الفوري في Neon:** في الخطة المجانية لا تتجاوز **6 ساعات** (History window). أي استرجاع لحالة أقدم يعتمد على ملفات `pg_dump`.

---

## 7. الاسترجاع (Restore)

1. **من نافذة Neon (أقل من 6 ساعات):** من لوحة Neon استرجع الفرع إلى نقطة زمنية سابقة (Instant restore)، أو أنشئ فرعاً من تلك النقطة للمقارنة أولاً.
2. **من ملف `pg_dump`:**
   - يُفضَّل الاسترجاع إلى **فرع جديد فارغ** في Neon والتحقق منه، ثم توجيه `DATABASE_URL` في Vercel Production إليه وإعادة النشر.
   - الأمر (بالرابط المباشر للفرع الهدف):

```powershell
pg_restore -v -O -d $env:NEON_DIRECT_URL "backups\<file>.dump"
```

   - `-O` (`--no-owner`) يتجاهل أوامر `ALTER OWNER`. وللاسترجاع فوق قاعدة فيها جداول: أضف `-c --if-exists`، ويمكن إضافة `--single-transaction` ليكون الاسترجاع كله أو لا شيء.
3. بعد الاسترجاع: نفّذ فحص `TC-S43` (القسم 5).

---

## 8. قواعد الأمان

- لا تُكتب أي قيمة سرية أو بيانات حقيقية في ملف متتبَّع في Git (المستودع عام).
- قبل كل `git push` تُراجع قائمة الملفات المرفوعة، وقبل كل `vercel deploy` تُراجع قائمة الملفات التي يرفعها `.vercelignore`.
- يُنصح بتفعيل **Secret scanning** و**Push protection** في إعدادات مستودع GitHub.
- مفتاح Production السري مختلف عن مفتاح Preview، وعند الاشتباه بتسريب أي سر يُستبدل فوراً في Vercel/Neon ثم يُعاد النشر.
