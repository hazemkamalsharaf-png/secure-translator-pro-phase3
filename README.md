# Secure Translator Pro

[![Version](https://img.shields.io/badge/version-2.1.0-4f46e5.svg)](https://github.com/hazemkamalsharaf-png/secure-translator-pro-phase3/releases)
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Platform](https://img.shields.io/badge/Platform-Windows%2010%2F11%20(64--bit)-lightgrey.svg)]()

> استوديو ترجمة أدبية خاص يعمل على سطح المكتب، بخط أنابيب من أربعة وكلاء، ونماذج محلية أو سحابية.
> A private desktop studio for long-form literary translation, powered by a four-agent pipeline over a local or cloud model.

- **المستودع / Repository:** <https://github.com/hazemkamalsharaf-png/secure-translator-pro-phase3>
- **الإصدار / Version:** `v2.1.0`
- **الترخيص / License:** MIT (© 2026 Hazem Kamal Sharaf)
- **التوثيق / Docs:** [دليل المستخدم](docs/USER_GUIDE.md) · [User guide](docs/USER_GUIDE.md) · [Architecture](docs/ARCHITECTURE.md) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md)

---

## العربية

### نظرة عامة

**Secure Translator Pro** تطبيق سطح مكتب لترجمة الكتب والمستندات الطويلة من العربية إلى الإنجليزية والعكس، ويدعم أيضاً الفرنسية والألمانية والإسبانية. لا يرسل التطبيق النص إلى أي خدمة إلا إذا اخترت المحرّك السحابي صراحةً؛ ففي الوضع المحلي يبقى كل شيء على جهازك.

يعمل التطبيق بخط أنابيب من **أربعة وكلاء**: تحليل واحد لأسلوب المستند في البداية، ثم ثلاث مراحل متتابعة لكل قطعة (chunk):

| المرحلة | الوكيل | ما يفعله |
|---|---|---|
| 0 | وكيل تحليل الأسلوب والصوت | يُشغَّل **مرة واحدة** لكل مستند على عيّنة من بدايته ووسطه وآخره، ويُخرج «مخطط أسلوب» من خمس نقاط يُحقن في كل الوكلاء بعد ذلك |
| 1 | وكيل المسودة | ينتج ترجمة أولية للقطعة ملتزمةً بالقواميس والسياق وبأسلوب المستند |
| 2 | وكيل المراجعة | يقارن المسودة بالنص الأصلي جملةً بجملة ويصحّح الأخطاء والحذف والإضافة واتساق المصطلحات |
| 3 | وكيل الصياغة الصوتية (الخبير الثقافي) | يضبط التعابير الاصطلاحية والفكاهة وأصوات الشخصيات دون تغيير المعنى |

### ما الجديد في 2.1.0

- **واجهة جديدة بالكامل** مبنية على نظام تصميم موحّد: رموز ألوان للوضعين الفاتح والداكن، ومكوّنات جاهزة (بطاقات، شارات حالة، إشعارات، مربّعات حوار منسّقة).
- **شريط جانبي** بأربعة أقسام: الترجمة، القاموس، الإعدادات، حول — مع مفتاح تبديل الوضع الليلي/النهاري وإصدار التطبيق في الأسفل.
- **شريط إحصاءات** أعلى مساحة العمل يعرض المحرّك المستخدم، وزوج اللغات، وعدد مصطلحات القاموس.
- **بطاقة المستند** مع حجم الملف وعدد الكلمات والفقرات وقائمة بأحدث أربعة مستندات.
- **قوالب شخصية المترجم**: أدبي، تقني، أمين، حواري — أو نصّك الخاص.
- **تقدّم حيّ** بالنسبة المئوية ورقم القطعة والزمن المنقضي والوقت المتبقي التقديري، مع سجل نشاط قابل للنسخ والمسح.
- **إعدادات المحرّكين معاً**: لوحتا «Local server & model» و«Cloud API & model» ظاهرتان دائماً بشارة المحرّك النشط، مع مفتاح Bearer اختياري للخادم المحلي.
- **مربّعات حوار منسّقة** بدلاً من نوافذ النظام، وورقة اختصارات على `F1`.
- **تبويب «حول»** يعرض البيئة والإصدار وروابط المستودع، وزر **التحقّق من التحديثات** عبر واجهة GitHub.
- **القاموس**: تعديل وحذف لكل صفّ على حدة، وبحث فوري، واستيراد/تصدير CSV.

### الميزات الأساسية

| الميزة | التفصيل |
|---|---|
| خط أنابيب رباعي المراحل | تحليل أسلوب مرة واحدة + مسودة + مراجعة + صياغة صوتية لكل قطعة |
| تشغيل محلي أو سحابي | أي خادم متوافق مع OpenAI (LM Studio وغيره) على `http://localhost:1234/v1/chat/completions` مع رمز Bearer اختياري، أو Google Gemini بمفتاح API |
| تقطيع ذكي | قطع بحدود 400 كلمة تُقطَع عند حدود الفقرات ثم الجمل، مع سياق من آخر جملتين للقطعة السابقة |
| قاموس مُفلتر لكل قطعة | لا تُحقن إلا المصطلحات الموجودة فعلاً في نص القطعة الحالية |
| تحقّق تلقائي من المخرجات | نسب طول الكلمات، ونسبة الحروف العربية، وكشف أنماط الاعتذار أو التعليق أو تسرّب الوسوم |
| استرداد متدرّج | إعادة المحاولة بدرجة حرارة أعلى، ثم الرجوع إلى مخرجات المراجعة أو المسودة إن كانت صالحة، ثم تقسيم القطعة إلى نصفين |
| استئناف بعد الانقطاع | ملف نقاط استئناف `<الاسم>.progress.jsonl` يحفظ كل قطعة ناجحة مع بصمتها |
| إخراج Word | مستند `.docx` باتجاه RTL للعربية، مع الحفاظ على الفقرات، ونسخة نصية `.txt` اختيارية |
| سجل نشاط ودوامات ملفات | سجل مباشر في الواجهة، وملف `app.log` دوّار بحجم 5 ميجابايت × 3 نسخ |
| قاموس SQLite | بحث غير حسّاس لحالة الأحرف، وترتيب أبجدي، ودالة نسخ احتياطي عبر واجهة SQLite |

### واجهة التطبيق في 2.1.0

**الشريط الجانبي** ثابت العرض (248 بكسل) ويحتوي على العلامة وشارة PRO، ثم قسم **Workspace** (الترجمة، القاموس)، وقسم **System** (الإعدادات، حول)، وفي الأسفل مفتاح الوضع الليلي/النهاري والإصدار ورابط GitHub.

**مساحة العمل (الترجمة)** تتكوّن من:

- **شريط إحصاءات** من ثلاث بطاقات: المحرّك، زوج اللغات، عدد مصطلحات القاموس.
- **بطاقة المستند**: لوحة كبيرة لاختيار ملف — النقر عليها يفتح مربّع اختيار الملف. السحب والإفلات **غير مدعوم**؛ استخدم زر «Browse file» أو انقر اللوحة. بعد الاختيار تظهر بطاقة الملف بحجمه وعدد كلماته وفقراته، مع زرَّي «تغيير» و«إزالة»، وقائمة «الأحدث».
- **بطاقة شخصية المترجم**: قائمة قوالب جاهزة (أدبي، تقني، أمين، حواري) ومربّع نصّي لشخصيتك المخصّصة، مع عدّاد أحرف وزر إعادة تعيين.
- **بطاقة الخيارات**: «فتح المستند المترجَم عند الانتهاء» و«حفظ نسخة نصية أيضاً».
- **بطاقة التشغيل**: شارة الحالة، النسبة المئوية، شريط التقدّم، رسالة الحالة، ثم ثلاثة مؤشرات (القطعة، المنقضي، المتبقي) وزرّا البدء والإلغاء.
- **بطاقة النشاط**: سجل المحرّك المباشر مع زرَّي نسخ ومسح.

**القاموس** صفحة واحدة فيها شريط بحث (بتأخير 160 مللي ثانية)، وزرَّا استيراد/تصدير CSV، وزر إضافة مصطلح، وجدول صفوف بأزرار تعديل وحذف لكل صفّ.

**الإعدادات** بطاقات مرتّبة: المظهر (الوضع + حجم الواجهة)، زوج اللغات مع زر تبديل، مجلّدات العمل، المحرّك، ثم **لوحتان تظهران دائماً**: «Local server & model» و«Cloud API & model». زرّ الراديو أعلى الصفحة يحدّد المحرّك **النشط** فقط؛ أمّا حقول اللوحة الأخرى فتبقى ظاهرة وقابلة للتعديل وتُحفظ معاً. اللوحة النشطة تحمل شارة «● Active engine» وإطاراً ملوّناً، وغير النشطة شارة «○ Available — not selected». ولكل محرّك زر اختبار اتصال، مع مؤشّر «تغييرات غير محفوظة» وزر استعادة الإعدادات الافتراضية.

**حول** يعرض الاسم والإصدار والوصف، وخمس نقاط عن مكوّنات التطبيق، وبيئة التشغيل (إصدار Python، النظام، CustomTkinter، مجلّدا البيانات والسجلات)، وروابط المصدر والملاحظات والمشكلات، وزر التحقّق من التحديثات.

**المظهر**: وضعان (فاتح/داكن) عبر رموز ألوان في `ui/theme.py`، وحجم واجهة (مضغوط/افتراضي/كبير) يُطبَّق عند التشغيل التالي.

### البنية التقنية

```
secure-translator-pro-phase3/
├── main.py                    # نقطة الدخول: تهيئة المسارات والثيم ثم النافذة
├── paths.py                   # مسارات التطوير والحزمة (`_MEIPASS`) وبيانات المستخدم
├── version.py                 # الاسم والإصدار وروابط المستودع والمؤلف
├── requirements.txt
├── build_app.py               # بناء PyInstaller
├── build_release.py           # بناء + مثبّت Inno Setup
├── generate_icons.py          # توليد data/assets/app.ico و app.png
├── installer.iss              # سكربت Inno Setup
├── core/
│   ├── agents.py              # الوكلاء الأربعة وطبقة الاتصال بالنماذج
│   ├── engine.py              # التقطيع والتحقّق وإعادة المحاولة والاستئناف وإخراج docx
│   ├── document.py            # قراءة TXT/MD و DOCX مع الإحصاءات
│   ├── text_utils.py          # تنظيف المخرجات، عيّنة الأسلوب، التحقق، نقاط الاستئناف
│   └── logging_helper.py      # سجل دوّار مشترك
├── data/
│   ├── config.py              # إعدادات JSON بتحقّق وكتابة ذرّية
│   ├── database.py            # قاموس SQLite + CSV + نسخ احتياطي
│   └── assets/                # app.ico و app.png وخطوط IBM Plex Sans Arabic
├── ui/
│   ├── main_window.py         # الهيكل، الشريط العلوي، التنقّل، الاختصارات
│   ├── sidebar.py             # الشريط الجانبي
│   ├── theme.py               # رموز التصميم والخطوط والألوان
│   ├── strings.py             # كل نصّ ظاهر في الواجهة
│   ├── help_dialog.py         # ورقة الاختصارات (F1)
│   ├── icon_factory.py        # رسم الأيقونات برمجياً بـ Pillow
│   ├── asset_path.py          # غلاف متوافق لمسارات الأصول
│   ├── components/            # card, button, badge, stat, toast, dialog, nav_item, icon, section_header
│   └── tabs/                  # translation_tab, glossary_tab, settings_tab, about_tab
├── docs/                      # DESIGN_SYSTEM.md, USER_GUIDE.md, ARCHITECTURE.md
├── tests/                     # config, database, documents, text, engine, UI smoke
└── .github/workflows/ci.yml   # فحص الصياغة واختبارات pytest
```

### المتطلبات

- **Python 3.10 أو أحدث** (تمّ التطوير والاختبار على 3.11).
- الحزم المذكورة في `requirements.txt`:
  - `customtkinter>=5.2.2`
  - `pillow>=10.0.0`
  - `google-generativeai>=0.7.0,<0.9` (only needed for the cloud engine; imported lazily)
  - `requests>=2.31.0`
  - `python-docx>=1.1.0`
  - `pytest>=8.0.0` (tests only)

### التثبيت من المصدر

```powershell
git clone https://github.com/hazemkamalsharaf-png/secure-translator-pro-phase3.git
cd secure-translator-pro-phase3

python -m venv .venv
.venv\Scripts\Activate.ps1        # PowerShell
# .venv\Scripts\activate.bat      # CMD
# source .venv/bin/activate       # macOS / Linux

pip install -r requirements.txt
python main.py
```

لا حاجة إلى أي خطوة تهيئة يدوية: عند أول تشغيل تُنشأ مجلّدات البيانات والسجلات والمخرجات تلقائياً، ويُكتب `config.json` بالقيم الافتراضية عند أول حفظ.

### الإعداد

كل ما يلي من تبويب **Settings**:

| الإعداد | القيمة الافتراضية | ملاحظات |
|---|---|---|
| وضع المحرّك | `local` | `local` أو `cloud`؛ يحدّد أيّهما يُستخدم في الترجمة، واللوحتان تظهران دائماً وتُحفظ حقولهما معاً |
| عنوان الخادم المحلي (API URL) | `http://localhost:1234/v1/chat/completions` | أي خادم متوافق مع OpenAI؛ يقبل العنوان بدون `/chat/completions` ويضيفه تلقائياً |
| مفتاح API المحلي (اختياري) | فارغ | يُخزَّن في `config.json` ويُرسل كـ `Authorization: Bearer …` إلى الخادم المحلي؛ LM Studio يتجاهله عادةً |
| اسم النموذج المحلي | `local-model` | زر «Detect models» يقرأ القائمة من `<base>/models` ويرسل المفتاح إن وُجد |
| مهلة الطلب | 300 ثانية | بين 5 و3600 |
| عدد إعادة المحاولة | 2 | بين 0 و10 |
| حدّ رموز الإخراج | 12000 | `0` يلغي الحدّ |
| مزوّد السحابة | `gemini` | |
| نموذج Gemini | `gemini-2.5-flash` | أو `gemini-2.5-pro` أو `gemini-2.0-flash` |
| مفتاح Gemini API | فارغ | يُخزَّن محلياً في `config.json` |
| اللغة المصدر / الهدف | `en` → `ar` | خمس لغات: `en`, `ar`, `fr`, `de`, `es`، ولا بدّ أن تختلفا |
| مجلّد الإخراج | `data\translated` | أو مجلّد تختاره |
| مجلّد الأرشيف | `data\archived` | تُنقل إليه الملفات الأصلية بعد نجاح الترجمة |
| المظهر | داكن | فاتح/داكن + حجم واجهة |

**إعداد LM Studio محلياً:**

1. نزّل LM Studio وثبّته.
2. حمّل نموذجاً يجيد الترجمة الأدبية.
3. شغّل الخادم المحلي (المنفذ الافتراضي 1234).
4. في التطبيق: Settings ← المحرّك = Local، ثم «Detect models» ثم «Test connection».
5. إن كان خادمك يتطلّب مصادقة، املأ «API key (optional)» داخل لوحة «Local server & model»؛ ويُرسل عندها كـ `Authorization: Bearer …` في طلبات الترجمة وفي «Detect models» و«Test connection». LM Studio لا يحتاجه، فيمكن تركه فارغاً.

**إعداد Gemini:**

1. احصل على مفتاح من Google AI Studio.
2. Settings ← المحرّك = Cloud، والصق المفتاح، واختر النموذج.
3. اضغط «Test API key».

> المحرّك السحابي يرسل نصّ المستند إلى Google فقط. الوضع المحلي لا يرسل شيئاً خارج جهازك.

### صيغ الملفات والحدود

- **الإدخال:** `.txt` و`.docx` أساساً، وكذلك `.md` و`.text`. تُقرأ ملفات TXT بترتيب: UTF‑16 عند وجود BOM، ثم UTF‑8 مع/بدون BOM، ثم CP1256، ثم Latin‑1. تُقرأ ملفات DOCX بالفقرات والجداول بترتيب ظهورها في المستند.
- **الحد الأقصى لحجم الملف:** 20 ميجابايت (يُفحص في الواجهة قبل القراءة).
- **الإخراج:** `<الاسم>_translated.docx`، ونسخة `<الاسم>_translated.txt` عند تفعيل الخيار.
- **عدم الكتابة فوق ملف سابق:** إذا وُجد الاسم نفسه يُضاف ` (2)` ثم ` (3)`…
- **الأرشيف:** بعد النجاح يُنقل الملف الأصلي إلى مجلّد الأرشيف؛ وإن وُجد اسم مطابق يُضاف طابع زمني.

### استئناف التشغيل المنقطع

أثناء الترجمة يُكتب ملف `<الاسم>.progress.jsonl` بجوار المخرجات، يحمل لكل قطعة: رقمها، وبصمة محتواها (SHA‑1 مختصرة)، ونصّها المترجَم، وحالة التحقّق. عند الإلغاء أو فشل قطعة:

1. تُحفظ القطع المكتملة في `<الاسم>_PARTIAL.docx`.
2. يبقى ملف النقاط كما هو.
3. شغّل **الملف نفسه** مرة أخرى مع **مجلّد الإخراج نفسه**، فيُعاد استخدام كل قطعة ما زالت بصمتها مطابقة بدل إعادة ترجمتها.

عند اكتمال الترجمة بنجاح يُحذف ملف النقاط تلقائياً. أمّا ملفات التصحيح `*.debug.chunk*.txt` فتُكتب فقط عند فشل قطعة، وتُحذف عند النجاح.

### أين تُحفظ بياناتك

| الحالة | المسار |
|---|---|
| تشغيل من المصدر | `<مجلّد المشروع>\data\` |
| نسخة مثبَّتة (Windows) | `%LOCALAPPDATA%\SecureTranslatorPro\data\` |
| macOS من المصدر/حزمة | `~/Library/Application Support/SecureTranslatorPro/data/` |
| Linux | `$XDG_DATA_HOME/SecureTranslatorPro/data/` أو `~/.local/share/…` |

داخل هذا المجلّد: `config.json`، `glossary.db`، `logs\app.log`، `translated\`، `archived\`. سبب نقل البيانات في النسخ المثبَّتة أن البرنامج يُثبَّت تحت `Program Files` وهو غير قابل للكتابة للمستخدم العادي.

### اختصارات لوحة المفاتيح

| الاختصار | الوظيفة |
|---|---|
| `Ctrl + 1` … `Ctrl + 4` | التنقّل بين الترجمة والقاموس والإعدادات وحول |
| `Ctrl + O` | اختيار مستند (ينتقل إلى تبويب الترجمة) |
| `Ctrl + Enter` | بدء الترجمة |
| `Esc` | إلغاء الترجمة الجارية (بعد تأكيد) / إغلاق مربّع حوار |
| `Ctrl + S` | حفظ: إعدادات في تبويب الإعدادات، وشخصية المترجم في تبويب الترجمة |
| `Ctrl + Shift + L` | تبديل الوضع الفاتح/الداكن |
| `F1` | ورقة الاختصارات |

### البناء والإصدار

```powershell
python generate_icons.py     # اختياري: إعادة توليد data\assets\app.ico و app.png
python build_app.py          # PyInstaller → dist\SecureTranslatorPro\SecureTranslatorPro.exe
python build_release.py      # المثبّت + ZIP محمول → output\
python build_release.py --github   # نفس البناء ثم نشر الإصدار على GitHub
```

- `build_app.py` يحذف `build\` و`dist\` قبل البناء، ويستبعد الحزم الثقيلة غير المستخدمة (`torch`, `transformers`, `scipy`, `pandas`, `faiss`, `sklearn`, `matplotlib`, …) حتى لا يتضخّم المثبّت. يمرّر `version.py` إلى PyInstaller، ويضيف أيقونة التطبيق وملف موارد الإصدار.
- `build_release.py` يبني `dist\` ثم يشغّل Inno Setup (يبحث عن `ISCC.exe` في المسار الافتراضي للمستخدم أو في `Program Files`)، وينتج:
  - `output\SecureTranslatorPro_2.1.0_Setup.exe`
  - `output\SecureTranslatorPro_2.1.0_portable.zip`
  مع `--github` ينشئ/يحدّث وسم `v2.1.0` ويرفع الملفين تلقائياً عبر GitHub CLI.
- **قبل كل إصدار:** حدّث `APP_VERSION` في `version.py` فقط؛ اسم الملفات وإصدار المثبّت يُشتقّان منه تلقائياً. ملف `installer.iss` يحتفظ بقيمة احتياطية `2.1.0` عند تشغيله يدوياً.

### استكشاف الأخطاء

| الرسالة / الأعراض | السبب | الحل |
|---|---|---|
| `Cannot connect to LLM server` | LM Studio غير مشغّل أو العنوان خاطئ | شغّل الخادم المحلي، وتأكّد من العنوان والمنفذ، ثم «Test connection» |
| `Local LLM Error (401)` | الخادم المحلي يتطلّب مصادقة | املأ «API key (optional)» في لوحة «Local server & model» |
| `LLM request timed out` | النموذج أبطأ من المهلة | ارفع «Timeout» أو استخدم نموذجاً أصغر |
| `Cloud API key is missing` | لا يوجد مفتاح في إعدادات السحابة | أضف المفتاح أو بدّل إلى المحلي |
| `Cloud translation needs the Gemini SDK` | حزمة Gemini غير مثبَّتة | `pip install google-generativeai` |
| `Model output was cut off` / `OutputTruncatedError` | تجاوز حدّ الرموز | ارفع `max_tokens` أو سياق النموذج في LM Studio |
| `Could not read the document` | ترميز غير مدعوم أو ملف تالف | أعد حفظ الملف بترميز UTF‑8 |
| `Chunk N failed after 3 attempts` | رفض متكرّر أو تحقّق فاشل | راجع سجل النشاط وملفات `*.debug.chunk*`، ثم أعد التشغيل للاستئناف |
| لا يبدأ التطبيق بسبب `config.json` | ملف إعدادات تالف | التطبيق يتعافى تلقائياً؛ وإلا فاحذف `config.json` |
| الخط العربي يظهر افتراضياً | خط IBM Plex غير محمّل | الخطوط مرفقة في `data/assets/fonts`؛ وإلا فسيُستخدم خط النظام |

ملف السجل: `data\logs\app.log` (دوّار، 5 ميجابايت × 3). وتجد مساره أيضاً في تبويب «حول».

### الترخيص والمؤلف

هذا المشروع مُصدَر تحت **ترخيص MIT** — انظر [LICENSE](LICENSE).

**Hazem Kamal Sharaf** — [@hazemkamalsharaf-png](https://github.com/hazemkamalsharaf-png)

---

## English

### Overview

**Secure Translator Pro** is a desktop application for translating books and long documents between Arabic and English, with French, German and Spanish also supported. Nothing leaves your machine unless you explicitly choose the cloud engine: in local mode the whole pipeline runs against a model server on your own computer.

Translation runs through **four agents**: a single document-level style analysis, then three passes — draft, critique and voice polish — for every chunk:

| Stage | Agent | What it does |
|---|---|---|
| 0 | Style & Voice Profiler | Runs **once per document** on a sample from the beginning, middle and late part; returns a five-point style blueprint injected into every later prompt |
| 1 | Drafting | Produces the first translation, constrained by the glossary, the previous context and the blueprint |
| 2 | Critic | Compares the draft with the source sentence by sentence and fixes mistranslations, omissions, additions and term drift |
| 3 | Voice & Idiom Polish | Repairs literal idioms, humour and flat character voices without changing meaning |

### What's new in 2.1.0

- **A complete UI redesign** on a shared design system: colour tokens for light and dark, reusable cards, status badges, in-window toasts and styled dialogs.
- **Sidebar** with four pages — Translation, Glossary, Settings, About — plus a theme switch, the version and a GitHub link.
- **Stat strip** above the workspace showing the active engine, the language pair and the glossary size.
- **Document card** with file size, word and paragraph counts, and the four most recent documents.
- **Translator persona presets**: Literary, Technical, Faithful, Conversational — or your own text.
- **Live progress** with percentage, chunk counter, elapsed time and an estimated remaining time, plus a copyable activity log.
- **Both engine panels at once**: "Local server & model" and "Cloud API & model" are always visible with an active-engine badge, and the local server accepts an optional bearer token.
- **Styled dialogs** instead of raw system message boxes, and an `F1` shortcut sheet.
- **About page** with environment details, repository links and a **Check for updates** button backed by the GitHub releases API.
- **Glossary**: per-row edit and delete, instant search, CSV import and export.

### Key features

| Feature | Detail |
|---|---|
| Four-stage pipeline | One style analysis per document, then draft + critique + voice polish for every chunk |
| Local or cloud | Any OpenAI-compatible server (LM Studio and similar) at `http://localhost:1234/v1/chat/completions`, with an optional bearer token, or Google Gemini with an API key |
| Smart chunking | 400-word target, split at paragraph and sentence boundaries, with the last two sentences of the previous chunk as context |
| Per-chunk glossary | Only terms that actually occur in the current chunk are injected into the prompt |
| Output validation | Word-count ratio ranges, Arabic letter share, refusal/commentary detection and leaked-tag detection |
| Staged recovery | Retry with a higher temperature, fall back to a valid critic or draft result, then split the chunk in half |
| Interrupted-run resume | A `.progress.jsonl` checkpoint records every validated chunk with its hash |
| Word output | `.docx` with RTL alignment for Arabic and paragraphs preserved; optional plain-text `.txt` copy |
| Activity log and rotating log | Live UI log plus `app.log` (5 MB × 3 backups) |
| SQLite glossary | Case-insensitive search, alphabetical ordering and an online-backup helper |

### The 2.1.0 interface

The **sidebar** is a fixed 248 px rail with the brand and PRO badge, a **Workspace** group (Translation, Glossary), a **System** group (Settings, About), and a footer with the light/dark switch, the version and a GitHub button.

The **Translation workspace** contains:

- A three-tile **stat strip**: engine, language pair, glossary terms.
- A **document card**: a large panel that opens the file picker when clicked. Drag-and-drop is **not** implemented — use the panel, the "Browse file" button, `Ctrl + O`, or one of the recent documents listed below it. After selection the card shows size, words and paragraphs, with Change/Remove actions and a Recent list.
- A **persona card**: four presets (Literary, Technical, Faithful, Conversational), a free-text persona box, a character counter and a reset button.
- An **options card**: "Open the translated document when finished" and "Also save a plain-text copy".
- A **run card**: status badge, percentage, progress bar, status line, three metrics (chunk, elapsed, remaining) and Start/Cancel buttons.
- An **activity card**: the live engine log with Copy and Clear.

The **Glossary** page has a debounced search field, CSV import/export, an add-term button and one row per term with edit and delete actions.

**Settings** is grouped into appearance (theme plus interface size), language pair with a swap button, workspace folders, engine mode, and **two panels that are always visible**: "Local server & model" and "Cloud API & model". The radio at the top only selects the **active** engine; both panels stay editable and both sets of API fields are saved. The active panel carries a "● Active engine" badge and a coloured border, the other one "○ Available — not selected". Each engine has a connection test, plus an unsaved-changes indicator and a restore-defaults button.

**About** shows the name, version and description, five feature bullets, the environment (Python, OS, CustomTkinter, data and log folders), links to the source, releases and issues, and the update checker.

**Appearance**: two themes driven by tokens in `ui/theme.py`, and three interface sizes (Compact, Default, Large) that take effect on the next launch.

### Architecture

```
secure-translator-pro-phase3/
├── main.py                    # entry point: paths, theme, window
├── paths.py                   # dev vs frozen (_MEIPASS) vs user-data paths
├── version.py                 # name, version, repository URLs, author
├── requirements.txt
├── build_app.py               # PyInstaller build
├── build_release.py           # build + Inno Setup installer
├── generate_icons.py          # writes data/assets/app.ico and app.png
├── installer.iss              # Inno Setup script
├── core/
│   ├── agents.py              # four agents + model transport (local HTTP, Gemini)
│   ├── engine.py              # chunking, validation, retries, resume, docx output
│   ├── document.py            # TXT/MD and DOCX reading with statistics
│   ├── text_utils.py          # output cleaning, style sample, validation, checkpoints
│   └── logging_helper.py      # shared rotating logger
├── data/
│   ├── config.py              # validated, atomically written JSON config
│   ├── database.py            # SQLite glossary + CSV + backup
│   └── assets/                # app.ico, app.png, IBM Plex Sans Arabic fonts
├── ui/
│   ├── main_window.py         # shell, top bar, navigation, shortcuts
│   ├── sidebar.py             # navigation rail
│   ├── theme.py               # design tokens, fonts, colours
│   ├── strings.py             # every user-visible string
│   ├── help_dialog.py         # keyboard shortcut sheet (F1)
│   ├── icon_factory.py        # Pillow-drawn vector icons
│   ├── asset_path.py          # compatibility wrapper around paths.py
│   ├── components/            # card, button, badge, stat, toast, dialog, nav_item, icon, section_header
│   └── tabs/                  # translation_tab, glossary_tab, settings_tab, about_tab
├── docs/                      # DESIGN_SYSTEM.md, USER_GUIDE.md, ARCHITECTURE.md
├── tests/                     # config, database, documents, text, engine, UI smoke
└── .github/workflows/ci.yml   # syntax check + pytest
```

### Requirements

- **Python 3.10 or later** (developed and tested on 3.11).
- The packages in `requirements.txt`:
  - `customtkinter>=5.2.2`
  - `pillow>=10.0.0`
  - `google-generativeai>=0.7.0,<0.9` (only needed for the cloud engine; imported lazily)
  - `requests>=2.31.0`
  - `python-docx>=1.1.0`
  - `pytest>=8.0.0` (tests only)

### Installation from source

```powershell
git clone https://github.com/hazemkamalsharaf-png/secure-translator-pro-phase3.git
cd secure-translator-pro-phase3

python -m venv .venv
.venv\Scripts\Activate.ps1        # PowerShell
# .venv\Scripts\activate.bat      # CMD
# source .venv/bin/activate       # macOS / Linux

pip install -r requirements.txt
python main.py
```

No manual setup step is required: on first launch the data, log and output folders are created, and `config.json` is written with defaults at the first save.

### Configuration

Everything below lives in the **Settings** tab:

| Setting | Default | Notes |
|---|---|---|
| Engine mode | `local` | `local` or `cloud`; selects which engine a run uses — both panels stay visible and both are saved |
| Local API URL | `http://localhost:1234/v1/chat/completions` | Any OpenAI-compatible server; a URL without `/chat/completions` is accepted and completed automatically |
| Local API key (optional) | empty | stored in `config.json`, sent as `Authorization: Bearer …` to the local server; LM Studio ignores it |
| Local model name | `local-model` | "Detect models" reads the list from `<base>/models` and sends the key when set |
| Request timeout | 300 s | 5 to 3600 |
| Retries | 2 | 0 to 10 |
| Max output tokens | 12000 | `0` disables the cap |
| Cloud provider | `gemini` | |
| Gemini model | `gemini-2.5-flash` | or `gemini-2.5-pro`, `gemini-2.0-flash` |
| Gemini API key | empty | stored locally in `config.json` |
| Source / target language | `en` → `ar` | five languages: `en`, `ar`, `fr`, `de`, `es`; they must differ |
| Output folder | `data\translated` | or a folder you pick |
| Archive folder | `data\archived` | source files move here after a successful run |
| Appearance | dark | light/dark plus interface size |

**Setting up LM Studio locally:**

1. Download and install LM Studio.
2. Load a model that handles literary translation well.
3. Start the local server (default port 1234).
4. In the app: Settings → Engine = Local, then "Detect models" and "Test connection".
5. If your server requires authentication, fill "API key (optional)" in the "Local server & model" panel. It is then sent as `Authorization: Bearer …` for translation requests, "Detect models" and "Test connection". LM Studio does not need it, so it can stay empty.

**Setting up Gemini:**

1. Get a key from Google AI Studio.
2. Settings → Engine = Cloud, paste the key, pick a model.
3. Press "Test API key".

> The cloud engine sends the document text to Google, nothing else. Local mode sends nothing off your machine.

### File formats and limits

- **Input:** `.txt` and `.docx` primarily, plus `.md` and `.text`. TXT files are decoded in this order: UTF-16 when a BOM is present, UTF-8 with or without BOM, CP1256, then Latin-1. DOCX files are read paragraph by paragraph and table by table, in document order.
- **Maximum file size:** 20 MB, checked in the UI before reading.
- **Output:** `<name>_translated.docx`, plus `<name>_translated.txt` when the option is on.
- **No overwriting:** an existing name gets ` (2)`, then ` (3)`, and so on.
- **Archive:** after success the source file moves to the archive folder; a name clash adds a timestamp.

### Resuming an interrupted run

During a translation the engine writes `<name>.progress.jsonl` next to the output, recording for each chunk its index, a short SHA-1 hash of the source, the translated text and its validation state. If you cancel, or a chunk fails:

1. Finished chunks are written to `<name>_PARTIAL.docx`.
2. The checkpoint file is kept.
3. Run the **same file** again with the **same output folder**: every chunk whose hash still matches is reused instead of re-translated.

On a successful finish the checkpoint is deleted. Debug files (`*.debug.chunk*.txt`) are only written when a chunk fails, and are removed on success.

### Where your data is stored

| Situation | Location |
|---|---|
| Running from source | `<project>\data\` |
| Installed Windows build | `%LOCALAPPDATA%\SecureTranslatorPro\data\` |
| macOS (source or bundle) | `~/Library/Application Support/SecureTranslatorPro/data/` |
| Linux | `$XDG_DATA_HOME/SecureTranslatorPro/data/` or `~/.local/share/…` |

That folder holds `config.json`, `glossary.db`, `logs\app.log`, `translated\` and `archived\`. Installed builds keep user data outside `Program Files` because that directory is not writable for standard users.

### Keyboard shortcuts

| Shortcut | Action |
|---|---|
| `Ctrl + 1` … `Ctrl + 4` | Switch between Translation, Glossary, Settings and About |
| `Ctrl + O` | Choose a document (switches to the Translation tab) |
| `Ctrl + Enter` | Start the translation |
| `Esc` | Cancel the running translation (after confirmation) / close a dialog |
| `Ctrl + S` | Save: settings on the Settings tab, the persona on the Translation tab |
| `Ctrl + Shift + L` | Toggle light/dark mode |
| `F1` | Shortcut sheet |

### Build and release

```powershell
python generate_icons.py           # optional: regenerate data\assets\app.ico and app.png
python build_app.py                # PyInstaller → dist\SecureTranslatorPro\SecureTranslatorPro.exe
python build_release.py            # installer + portable ZIP → output\
python build_release.py --github   # build, then publish the GitHub release
```

- `build_app.py` cleans `build\` and `dist\`, then excludes libraries this app never imports (`torch`, `transformers`, `scipy`, `pandas`, `faiss`, `sklearn`, `matplotlib`, `googleapiclient`, …) so the distribution stays small. It passes the version from `version.py` to PyInstaller and adds the app icon plus a Windows version resource.
- `build_release.py` builds the app, then runs Inno Setup (searching the per-user install, `Program Files`, or `iscc` on `PATH`) and produces:
  - `output\SecureTranslatorPro_2.1.0_Setup.exe`
  - `output\SecureTranslatorPro_2.1.0_portable.zip`
  With `--github` it creates/updates the `v2.1.0` release and uploads both assets through the GitHub CLI.
- **Before each release:** bump `APP_VERSION` in `version.py` only — the asset names and installer version are derived from it. `installer.iss` keeps a `2.1.0` fallback for manual runs.

### Troubleshooting

| Message / symptom | Cause | Fix |
|---|---|---|
| `Cannot connect to LLM server` | LM Studio is not running, or the URL is wrong | Start the local server, check the URL and port, then "Test connection" |
| `LLM request timed out` | The model is slower than the timeout | Raise the timeout or use a smaller model |
| `Local LLM Error (401)` | The local server requires authentication | Fill "API key (optional)" in the "Local server & model" panel |
| `Cloud API key is missing` | No key in the cloud settings | Add the key, or switch to the local engine |
| `Cloud translation needs the Gemini SDK` | Gemini package not installed | `pip install google-generativeai` |
| `Model output was cut off` / `OutputTruncatedError` | Token limit reached | Raise `max_tokens` or the context length in LM Studio |
| `Could not read the document` | Unsupported encoding or damaged file | Re-save the file as UTF-8 |
| `Chunk N failed after 3 attempts` | Repeated refusal or failed validation | Read the activity log and the `*.debug.chunk*` files, then run again to resume |
| The app will not start because of `config.json` | Corrupt config | The app repairs or falls back automatically; otherwise delete `config.json` |
| Arabic text falls back to a system font | IBM Plex not loaded | The fonts ship in `data/assets/fonts`; otherwise a system font is used |

Log file: `data\logs\app.log` (rotating, 5 MB × 3). Its path is also shown in the About tab.

### License and author

Released under the **MIT License** — see [LICENSE](LICENSE).

**Hazem Kamal Sharaf** — [@hazemkamalsharaf-png](https://github.com/hazemkamalsharaf-png)
