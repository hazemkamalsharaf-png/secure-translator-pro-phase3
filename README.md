# Secure Translator Pro

[![Version](https://img.shields.io/badge/version-3.0.0-4f46e5.svg)](https://github.com/hazemkamalsharaf-png/secure-translator-pro-phase3/releases)
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Platform](https://img.shields.io/badge/Platform-Windows%2010%2F11%20(64--bit)-lightgrey.svg)]()

> استوديو ترجمة أدبية خاص يعمل على سطح المكتب، بفريق نشر يتذكر الكتاب كله، ونماذج محلية أو سحابية.
> A private desktop studio for long-form literary translation, with a publishing team that remembers the whole book, over a local or cloud model.

- **المستودع / Repository:** <https://github.com/hazemkamalsharaf-png/secure-translator-pro-phase3>
- **الإصدار / Version:** `v3.0.0`
- **الترخيص / License:** MIT (© 2026 Hazem Kamal Sharaf)
- **التوثيق / Docs:** [دليل المستخدم](docs/USER_GUIDE.md) · [User guide](docs/USER_GUIDE.md) · [Architecture](docs/ARCHITECTURE.md) · [Changelog](CHANGELOG.md)

---

## العربية

### نظرة عامة

**Secure Translator Pro** تطبيق سطح مكتب لترجمة الكتب والمستندات الطويلة بين العربية والإنجليزية، مع دعم الفرنسية والألمانية والإسبانية. لا يرسل التطبيق النص إلى أي خدمة إلا إذا اخترت المحرّك السحابي صراحةً؛ ففي الوضع المحلي يبقى كل شيء على جهازك.

يعمل التطبيق كدار نشر صغيرة: يقرأ الكتاب كله أولًا، ثم يترجم كل فقرة وهو يتذكر ما سبقها.

| المرحلة | الدور | ما يفعله |
|---|---|---|
| 1 | المحلل | يقرأ كل الفصول قبل الترجمة، ويسجل الشخصيات وجنسها والأماكن والمصطلحات وملخص كل فصل |
| 2 | مدير التحرير | يكتب ملخص الكتاب ودليل الأسلوب |
| ✋ | **أنت** | تعتمد الأسماء، ثم فصلًا تجريبيًا، قبل ترجمة الباقي (اختياري) |
| 3 | المترجم | يترجم ومعه القصة حتى الآن، والأصل والترجمة السابقان، والشخصيات الحاضرة، وتصحيحاتك |
| 4 | المراجع | يقارن بالأصل جملة بجملة ومعه السياق نفسه، ويسجل أي اسم جديد |
| 5 | المحرر الأدبي | يحرر الفصل دون رؤية الأصل حتى يُقرأ كأنه كُتب بلغة الهدف |
| 6 | المدقق الأخير | يقارن الفصل النهائي بالأصل، ويعلّم الأخطاء ويقترح تصحيحها، والقرار لك |

### ما الجديد في 3.0.0

- **ذاكرة للكتاب كله** تصل إلى كل مرحلة، مع مراجعة الأسماء والمصطلحات على الكتاب كله قبل تثبيتها.
- **اعتماد قبل الترجمة:** الأسماء أولًا، ثم فصل تجريبي.
- **شاشة Book review** للمراجعة والتعديل، وتقرير جودة.
- **EPUB** وملف Word بمقاس كتاب يحافظ على العناوين والتنسيق والهوامش والصور.
- التفاصيل والإصلاحات في [CHANGELOG](CHANGELOG.md).

### ما الجديد في 2.1.3

- **إصلاح اختفاء حقول الاتصال:** حقول **API provider** و**Connection link (API URL)** و**Model** و**Password / API key** كانت بتترسم كأبناء لبطاقة الإعدادات وبتتحط جوه صف تاني، فكانت بتختفي على بعض إعدادات التكبير/الشاشة. اتصلح parenting خلاص، وكل حقل بقى جوه صفه مباشرة بنفس ستايل حقول Retries وMax output tokens.
- اتأكدنا إن الحقول الأربعة ظاهرة وقابلة للكتابة، و**Save settings** و**Test API key** بيقروا منها مباشرة.

### ما الجديد في 2.1.2

- **إضافة API يدوي بالكامل:** في نوع الاتصال السحابي بقى عندك اختيار **API provider** بين **Google Gemini** و**OpenAI-compatible API**. لو اخترت OpenAI-compatible بتكتب بنفسك:
  - **Connection link (API URL)** — لينك الـ API الكامل، مثال `https://openrouter.ai/api/v1` أو `https://api.openai.com/v1`.
  - **Password / API key** — مفتاح المزوّد.
  - **Model** — اسم الموديل بالظبط زي ما المزوّد بيطلبه.
- مفيش endpoint ثابت لجوجل؛Endpoint جوجل بيظهر فقط لما تختار Gemini، وأي مزوّد متوافق مع OpenAI (OpenRouter، Groq، DeepSeek، Together…) بيشتغل بنفس الحقول.
- باقي إصلاح 2.1.1: حقول الاتصال بتظهر تحت نوع الاتصال مباشرة، من غير Scroll.

### ما الجديد في 2.1.1

- إصلاح تبويب الإعدادات بترتيب البطاقات وإظهار لوحة الاتصال المختارة فقط، مع حفظ قيم كل نوع عند التبديل.

### ما الجديد في 2.1.0

إعادة بناء كاملة للواجهة على نظام تصميم موحد مع بطاقات وشارات وإشعارات ومربّعات حوار منسّقة، وتحسينات جوهرية في المحرّك (استئناف ذكي، تقطيع عند حدود الفقرات والجمل، قاموس مُفلتر لكل قطعة)، وتقليل حجم المثبّت من 1.4 غيغابايت إلى ~40 ميجابايت.

### الميزات الأساسية

| الميزة | التفصيل |
|---|---|
| ذاكرة للكتاب | شخصيات ومصطلحات وملخصات ودليل أسلوب محفوظة لكل كتاب وتصل إلى كل مرحلة |
| شاشة مراجعة | الأصل بجوار الترجمة، مع التعديل وإعادة ترجمة فقرة وتقرير جودة |
| إخراج للنشر | Word بمقاس 6×9 بوصة مع العناوين والمائل والهوامش والجداول والصور، وEPUB 3 |
| تشغيل محلي أو سحابي | أي خادم متوافق مع OpenAI (LM Studio وغيره) على `localhost:1234`، أو أي API سحابي متوافق مع OpenAI (OpenAI / OpenRouter / Groq / DeepSeek)، أو Google Gemini بمفتاح API |
| قاموس مُفلتر لكل قطعة | لا تُحقن إلا المصطلحات الموجودة فعلاً في نص القطعة الحالية |
| تحقّق تلقائي من المخرجات | نسب طول الكلمات، ونسبة الحروف العربية، وكشف أنماط الاعتذار أو تسرّب الوسوم |
| استرداد متدرّج | إعادة المحاولة بدرجة حرارة أعلى، ثم تقسيم القطعة إلى نصفين عند الفشل المتكرر |
| إخراج Word | مستند `.docx` باتجاه RTL للعربية مع الحفاظ على الفقرات، ونسخة نصية اختيارية |
| سجل نشاط ودوامات ملفات | سجل مباشر في الواجهة، وملف `app.log` دوّار بحجم 5 ميجابايت × 3 نسخ |

### البنية التقنية

```
secure-translator-pro-phase3/
├── main.py                    # نقطة الدخول: تهيئة المسارات والثيم ثم النافذة
├── paths.py                   # مسارات التطوير والحزمة وبيانات المستخدم
├── version.py                 # الاسم والإصدار وروابط المستودع والمؤلف
├── requirements.txt
├── build_app.py               # بناء PyInstaller
├── build_release.py           # بناء + مثبّت Inno Setup
├── generate_icons.py          # توليد أيقونات التطبيق
├── installer.iss              # سكربت Inno Setup
├── core/
│   ├── agents.py              # تعليمات فريق النشر وطبقة الاتصال بالنماذج
│   ├── engine.py              # مراحل العمل وإعادة المحاولة والاستئناف
│   ├── book.py                # الفصول والفقرات والمقاطع والترقيم
│   ├── memory.py              # ما يراه النموذج من ذاكرة الكتاب
│   ├── project.py             # ملف المشروع لكل كتاب (SQLite)
│   ├── qa.py                  # فحوص الجودة والتقرير
│   ├── export.py              # إخراج Word وEPUB وTXT
│   ├── document.py            # قراءة TXT/MD و DOCX مع الإحصاءات
│   ├── text_utils.py          # تنظيف المخرجات، عيّنة الأسلوب، التحقق
│   └── logging_helper.py      # سجل دوّار مشترك
├── data/
│   ├── config.py              # إعدادات JSON بتحقّق وكتابة ذرّية
│   ├── database.py            # قاموس SQLite + CSV + نسخ احتياطي
│   └── assets/                # الأيقونات والخطوط (IBM Plex Sans Arabic)
├── ui/
│   ├── main_window.py         # الهيكل، الشريط العلوي، التنقّل، الاختصارات
│   ├── sidebar.py             # الشريط الجانبي
│   ├── theme.py               # رموز التصميم والخطوط والألوان
│   ├── strings.py             # كل نصّ ظاهر في الواجهة
│   ├── components/            # card, button, badge, stat, toast, dialog …
│   └── tabs/                  # translation, review, glossary, settings, about
├── docs/                      # USER_GUIDE.md · ARCHITECTURE.md · DESIGN_SYSTEM.md
├── tests/                     # config, database, documents, text, engine, UI smoke
└── .github/workflows/ci.yml   # فحص الصياغة واختبارات pytest
```

### المتطلبات والتثبيت

- **Python 3.10 أو أحدث** (تمّ التطوير والاختبار على 3.11).

```powershell
git clone https://github.com/hazemkamalsharaf-png/secure-translator-pro-phase3.git
cd secure-translator-pro-phase3

python -m venv .venv
.venv\Scripts\Activate.ps1        # PowerShell
pip install -r requirements.txt
python main.py
```

لا حاجة إلى أي خطوة تهيئة يدوية: عند أول تشغيل تُنشأ مجلّدات البيانات والسجلات والمخرجات تلقائياً.

### الإعداد السريع

كل الإعدادات من تبويب **Settings**:

| الإعداد | القيمة الافتراضية | ملاحظات |
|---|---|---|
| وضع المحرّك | `local` | `local` أو `cloud`؛ يحدّد أيّهما يُستخدم في الترجمة |
| عنوان الخادم المحلي | `http://localhost:1234/v1/chat/completions` | أي خادم متوافق مع OpenAI |
| مفتاح API المحلي (اختياري) | فارغ | لالخوادم التي تتطلب مصادقة؛ LM Studio لا يحتاجه |
| مهلة الطلب / إعادة المحاولة | 300 ثانية / 2 | بين 5–3600 ثانية، و0–10 مرات |
| حدّ رموز الإخراج | 12000 | `0` يلغي الحدّ |
| مزوّد السحابة / النموذج | `gemini` / `gemini-2.5-flash` | أو `gemini-2.5-pro`، `gemini-2.0-flash` |
| مفتاح السحابة / الباسورد | فارغ | يُخزَّن محلياً في `config.json` ويُرسل للمزوّد الذي تحدّده فقط |
| اللغة المصدر / الهدف | `en` → `ar` | خمس لغات: `en`, `ar`, `fr`, `de`, `es` |

**إعداد LM Studio:** شغّل الخادم المحلي ← Settings ← المحرّك = Local ← "Detect models" ← "Test connection".
**إعداد Gemini:** احصل على مفتاح من Google AI Studio ← Settings ← المحرّك = Cloud ← اختر المزوّد Gemini ← الصق المفتاح ← "Test API key".
**إعداد API يدوي:** Settings ← المحرّك = Cloud ← اختر **OpenAI-compatible API** ← اكتب رابط الـ API والمفتاح واسم الموديل ← "Test API key".

> المحرّك السحابي يرسل نصّ المستند إلى المزوّد الذي تحدّده فقط (Google Gemini أو خدمة متوافقة مع OpenAI). الوضع المحلي لا يرسل شيئاً خارج جهازك.

### صيغ الملفات والحدود

- **الإدخال:** `.txt` و`.docx` أساسًا، وكذلك `.md` و`.text`.
- **الحد الأقصى لحجم الملف:** 20 ميجابايت.
- **الإخراج:** `<الاسم>_translated.docx` (باتجاه RTL للعربية)، و`.epub`، ونسخة `.txt` اختيارية. تظهر الهوامش مرقمة في نهاية كل فصل.

### استئناف التشغيل المنقطع

لكل كتاب مجلد `<الاسم>_<لغة>-<لغة>_project` داخل مجلد الإخراج، يحفظ كل فقرة فور انتهائها. شغّل **الملف نفسه** مرة أخرى، أو اضغط **Continue translation** في Book review. ملفات `.progress.jsonl` من الإصدارات السابقة لا تُستخدم.

### استكشاف الأخطاء

| الرسالة / الأعراض | السبب | الحل |
|---|---|---|
| `Cannot connect to LLM server` | LM Studio غير مشغّل أو العنوان خاطئ | شغّل الخادم المحلي، ثم "Test connection" |
| `LLM request timed out` | النموذج أبطأ من المهلة | ارفع مهلة الطلب أو استخدم نموذجًا أصغر |
| `Local LLM Error (401)` | الخادم يتطلب مصادقة | املأ **Password / API key** في لوحة «Local server connection» |
| `Cloud API key is missing` | لا يوجد مفتاح سحابي | أضف المفتاح أو بدّل إلى المحلي |
| `Model output was cut off` | تجاوز حدّ الرموز | ارفع `max_tokens` أو سياق النموذج |
| `Paragraph N could not be translated` | رفض متكرر أو تحقّق فاشل | أعد التشغيل، أو اكتب ترجمة الفقرة بنفسك في Book review ثم أكمل |

ملف السجل: `data\logs\app.log` (دوّار، 5 ميجابايت × 3).

### الترخيص والمؤلف

هذا المشروع مُصدَر تحت **ترخيص MIT** — انظر [LICENSE](LICENSE).

**Hazem Kamal Sharaf** — [@hazemkamalsharaf-png](https://github.com/hazemkamalsharaf-png)

---

## English

### Overview

**Secure Translator Pro** is a desktop application for translating books and long documents between Arabic and English, with French, German and Spanish also supported. Nothing leaves your machine unless you explicitly choose the cloud engine: in local mode the whole pipeline runs against a model server on your own computer.

The app works like a small publishing house: it reads the whole book first, then translates every passage while remembering what came before.

| Stage | Role | What it does |
|---|---|---|
| 1 | Analyst | Reads every chapter before translation starts; records characters and their gender, places, terms and a summary per chapter |
| 2 | Editorial director | Writes the synopsis and the style guide |
| ✋ | **You** | Approve the names, then a sample chapter, before the rest is translated (optional) |
| 3 | Translator | Works with the story so far, the previous source and translation, the people present and your corrections |
| 4 | Reviser | Compares with the source sentence by sentence, with the same context, and records new names |
| 5 | Literary editor | Edits the chapter without seeing the source, so it reads as original prose |
| 6 | Final checker | Compares the finished chapter with the source, flags errors and suggests corrections for you to decide |

### What's new in 3.0.0

- **Memory of the whole book** in every stage, with names and terms checked against the whole book first.
- **Approval before translation:** the names, then a sample chapter.
- **Book review page** for reviewing and editing, plus a quality report.
- **EPUB** and a book-sized Word file that keeps headings, formatting, notes and images.
- Details and fixes are in the [CHANGELOG](CHANGELOG.md).

### What's new in 2.1.3

- **Fixed invisible connection inputs:** the **API provider**, **Connection link (API URL)**, **Model**
  and **Password / API key** widgets were created under the card body but packed into a sibling row,
  which made them disappear on some DPI/screen setups. They are now created inside their row and use
  the same styling as the working Retries and Max output tokens fields.
- Verified that all four widgets are mapped and editable, and that **Save settings** / **Test API key**
  read directly from them.

### What's new in 2.1.2

- **Manual cloud API support:** the cloud connection now has an **API provider** choice between **Google Gemini** and **OpenAI-compatible API**. For OpenAI-compatible services you type the details yourself:
  - **Connection link (API URL)** — the full API URL, e.g. `https://openrouter.ai/api/v1` or `https://api.openai.com/v1`.
  - **Password / API key** — your provider key.
  - **Model** — the exact model id your provider expects.
- No fixed Google endpoint: Gemini's endpoint is used only when Gemini is selected, and any OpenAI-compatible provider (OpenRouter, Groq, DeepSeek, Together…) works through the same fields.
- Keeps the 2.1.1 fix: connection fields appear directly under the selected connection type, without scrolling.

### What's new in 2.1.1

- Settings reordered so the selected connection panel appears first and only that panel is shown; each engine keeps its values when switching.

### What's new in 2.1.0

A complete UI rebuild on a shared design system (cards, badges, toasts, styled dialogs), plus engine improvements — smart resume, paragraph-aware chunking, per-chunk glossary filtering — and the installer shrank from 1.4 GB to ~40 MB.

### Key features

| Feature | Detail |
|---|---|
| Book memory | Characters, terms, summaries and a style guide are stored per book and reach every stage |
| Review desk | Source beside translation, with editing, re-translation of a paragraph and a quality report |
| Print-ready output | 6×9 inch Word with headings, italics, notes, tables and images, plus EPUB 3 |
| Local or cloud | Any OpenAI-compatible server (LM Studio and similar) at `localhost:1234`, any OpenAI-compatible cloud API (OpenAI, OpenRouter, Groq, DeepSeek), or Google Gemini with an API key |
| Chapter-aware passages | Passages never cross a chapter; paragraphs are numbered so a missing one is detected at once |
| Per-chunk glossary | Only terms that actually occur in the current chunk are injected into the prompt |
| Output validation | Word-count ratio ranges, Arabic letter share, refusal/commentary detection and leaked-tag detection |
| Staged recovery | Retry with higher temperature, then split the chunk in half on repeated failure |
| Interrupted-run resume | Every finished paragraph is stored in the book project; language pairs never mix |
| Activity log and rotating log | Live UI log plus `app.log` (5 MB × 3 backups) |

### Architecture

```
secure-translator-pro-phase3/
├── main.py                    # entry point: paths, theme, window
├── paths.py                   # dev vs frozen (_MEIPASS) vs user-data paths
├── version.py                 # name, version, repository URLs, author
├── requirements.txt
├── build_app.py               # PyInstaller build
├── build_release.py           # build + Inno Setup installer
├── generate_icons.py          # generates app.ico and app.png
├── installer.iss              # Inno Setup script
├── core/
│   ├── agents.py              # publishing-team prompts + model transport
│   ├── engine.py              # pipeline stages, retries, resume
│   ├── book.py                # chapters, paragraphs, passages, numbering
│   ├── memory.py              # what the model sees of the book memory
│   ├── project.py             # per-book project store (SQLite)
│   ├── qa.py                  # quality checks and report
│   ├── export.py              # Word, EPUB and TXT output
│   ├── document.py            # TXT/MD and DOCX reading with statistics
│   ├── text_utils.py          # output cleaning, style sample, validation
│   └── logging_helper.py      # shared rotating logger
├── data/
│   ├── config.py              # validated, atomically written JSON config
│   ├── database.py            # SQLite glossary + CSV + backup
│   └── assets/                # icons and fonts (IBM Plex Sans Arabic)
├── ui/
│   ├── main_window.py         # shell, top bar, navigation, shortcuts
│   ├── sidebar.py             # navigation rail
│   ├── theme.py               # design tokens, fonts, colours
│   ├── strings.py             # every user-visible string
│   ├── components/            # card, button, badge, stat, toast, dialog …
│   └── tabs/                  # translation, review, glossary, settings, about
├── docs/                      # USER_GUIDE.md · ARCHITECTURE.md · DESIGN_SYSTEM.md
├── tests/                     # config, database, documents, text, engine, UI smoke
└── .github/workflows/ci.yml   # syntax check + pytest
```

### Requirements and installation

- **Python 3.10 or later** (developed and tested on 3.11).

```powershell
git clone https://github.com/hazemkamalsharaf-png/secure-translator-pro-phase3.git
cd secure-translator-pro-phase3

python -m venv .venv
.venv\Scripts\Activate.ps1        # PowerShell
pip install -r requirements.txt
python main.py
```

No manual setup is required: on first launch the data, log and output folders are created automatically.

### Quick configuration

All settings live in the **Settings** tab:

| Setting | Default | Notes |
|---|---|---|
| Engine mode | `local` | `local` or `cloud`; selecting a type shows its connection panel |
| Connection link (API URL) | `http://localhost:1234/v1/chat/completions` | Any OpenAI-compatible server |
| Password / API key (local) | empty | For authenticated servers; LM Studio does not need it |
| Timeout / Retries | 300 s / 2 | 5–3600 seconds, 0–10 retries |
| Max output tokens | 12000 | `0` disables the cap |
| Cloud provider / model | `gemini` / `gemini-2.5-flash` | or `openai` with any URL/model your provider gives you |
| Cloud password / API key | empty | stored locally and sent only to the provider you configure |
| Source / target language | `en` → `ar` | five languages: `en`, `ar`, `fr`, `de`, `es` |

**LM Studio:** Start the local server ← Settings ← Engine = Local ← "Detect models" ← "Test connection".
**Gemini:** Get a key from Google AI Studio ← Settings ← Engine = Cloud ← provider Gemini ← paste the key ← "Test API key".
**Manual API:** Settings ← Engine = Cloud ← provider **OpenAI-compatible API** ← enter the API URL, key and model ← "Test API key".

> The cloud engine sends document text only to the provider you configure (Google Gemini or an OpenAI-compatible API). Local mode sends nothing off your machine.

### File formats and limits

- **Input:** `.txt` and `.docx` primarily, plus `.md` and `.text`.
- **Maximum file size:** 20 MB.
- **Output:** `<name>_translated.docx` (RTL for Arabic), `.epub`, and an optional `.txt` copy. Footnotes become numbered notes at the end of each chapter.

### Resuming an interrupted run

Each book has a `<name>_<source>-<target>_project` folder inside the output folder that stores every paragraph as soon as it is finished. Run the **same file** again, or press **Continue translation** in Book review. `.progress.jsonl` files from earlier versions are not used.

### Troubleshooting

| Message / symptom | Cause | Fix |
|---|---|---|
| `Cannot connect to LLM server` | LM Studio not running or wrong URL | Start the local server, then "Test connection" |
| `LLM request timed out` | Model slower than timeout | Raise the timeout or use a smaller model |
| `Local LLM Error (401)` | Server requires authentication | Fill in **Password / API key** in the "Local server connection" panel |
| `Cloud API key is missing` | No cloud key configured | Add the key, or switch to local engine |
| `Model output was cut off` | Token limit reached | Raise `max_tokens` or context length |
| `Paragraph N could not be translated` | Repeated refusal or validation failure | Run again, or type its translation in Book review and continue |

Log file: `data\logs\app.log` (rotating, 5 MB × 3).

### License and author

Released under the **MIT License** — see [LICENSE](LICENSE).

**Hazem Kamal Sharaf** — [@hazemkamalsharaf-png](https://github.com/hazemkamalsharaf-png)
