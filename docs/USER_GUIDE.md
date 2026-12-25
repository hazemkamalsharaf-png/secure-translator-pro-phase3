# دليل المستخدم — Secure Translator Pro 3.0.0

# User Guide — Secure Translator Pro 3.0.0

هذا الدليل يشرح التطبيق خطوة بخطوة، من أول تشغيل حتى استئناف ترجمة انقطعت.
This guide walks through the application step by step, from the first launch to resuming an
interrupted translation.

---

## العربية

### 1. قبل أن تبدأ

تحتاج إلى أحد الأمرين:

- **محرّك محلي:** برنامج LM Studio (أو أي خادم متوافق مع OpenAI) يعمل على جهازك مع نموذج محمَّل. هذا هو الخيار الخاص: لا يخرج النص من جهازك.
- **محرّك سحابي:** إمّا Google Gemini بمفتاح من Google AI Studio، أو أي خدمة متوافقة مع OpenAI (OpenAI / OpenRouter / Groq / DeepSeek). أسرع، لكنه يرسل نصّ المستند إلى المزوّد الذي تختاره.

وإن أردت ترجمة أدبية جيدة، فاختر نموذجاً كبيراً نسبياً؛ فالنموذج الصغير يميل إلى الاختصار والحذف، وهو ما يرفضه التحقّق التلقائي في التطبيق.

### 2. أول تشغيل

1. شغّل التطبيق: نسخة مثبَّتة من قائمة Start، أو `python main.py` من المصدر.
2. تفتح النافذة على تبويب **الترجمة** بالوضع الداكن افتراضياً.
3. لا تحتاج إلى أي معالج تهيئة: تُنشأ مجلّدات البيانات والسجلات والمخرجات تلقائياً.
4. إن كانت هذه أول مرة، اذهب إلى **Settings** وأكمل إعداد المحرّك (القسم 4)، ثم اختر اللغتين (القسم 3).

الإصدار الظاهر في الشريط الجانبي وأعلى النافذة وفي تبويب «حول» هو `3.0.0`.

### 3. اختيار المستند واللغتين

**اختيار المستند:**

1. في تبويب **Translation**، انقر لوحة المستند الكبيرة، أو زر **Browse file**، أو اضغط `Ctrl + O`.
2. اختر ملفاً بصيغة `.txt` أو `.docx` (والمدعوم أيضاً `.md` و`.text`).
3. الحد الأقصى 20 ميجابايت. الملفات الأكبر تُرفض برسالة «That file is larger than 20 MB.»
4. بعد القراءة تظهر بطاقة الملف: الحجم، عدد الكلمات، عدد الفقرات. ويُضاف الملف إلى قائمة **Recent** (أربعة عناصر كحدّ أقصى).
5. زر **Change** يفتح الاختيار من جديد، و**Remove** يلغي الاختيار.

> السحب والإفلات غير مدعوم. اللوحة تُفتح بالنقر فقط.

**اختيار اللغتين:**

1. اذهب إلى **Settings** ← بطاقة **Language pair**.
2. اختر **Source language** و**Target language** من القائمة (تظهر بالشكل `English (en)`).
3. زر التبديل `⇄` يعكس اللغتين.
4. لا بدّ أن تختلف اللغتان؛ وإلا رفض الحفظ برسالة «Source and target languages must differ.»
5. اضغط **Save settings**.

اللغات المدعومة: الإنجليزية، العربية، الفرنسية، الألمانية، الإسبانية. وضبط التحقّق والتوجيه الأسلوبي مضبوطان للعربية↔الإنجليزية؛ أمّا الأزواج الأخرى فتستخدم نسب التحقّق العامة والتوجيه العام.

### 4. إعداد المحرّك

صفحة الإعدادات تبدأ باختيار **نوع الاتصال** (Engine). بمجرد اختيار النوع تظهر تحته لوحة الاتصال الخاصة به فقط، وعليها شارة «● Active connection» وإطار بلون primary:

- **Local (LM Studio / Ollama)** → لوحة **Local server connection**: حقل **Connection link (API URL)**، وحقل **Password / API key** (مخفي بنقاط مع زر Show)، وحقل **Model** مع زر **Detect models**.
- **Cloud API (Gemini / OpenAI-compatible)** → لوحة **Cloud API connection**: اختيار **API provider** بين **Google Gemini** و**OpenAI-compatible API**، ثم **Connection link (API URL)** (قابل للتعديل مع OpenAI-compatible وثابت مع Gemini)، و**Password / API key**، و**Model**.

كل نوع بيحتفظ بعنوانه ومفتاحه وموديله عند التبديل بين الأنواع، والاتنين بيتحفظوا مع بعض عند **Save settings**. الصفحة بترجع تلقائياً لأعلى قسم الاتصال عند تغيير النوع، فمش محتاج تعمل Scroll.

#### الخيار أ — LM Studio محلياً

1. افتح LM Studio، وحمّل نموذجاً، ثم شغّل الخادم المحلي (المنفذ الافتراضي 1234).
2. في التطبيق: **Settings** ← **Engine** ← **Local (LM Studio / Ollama)**.
3. في لوحة **Local server connection**:
   - **Connection link (API URL)**: `http://localhost:1234/v1/chat/completions` (وإن كتبت العنوان بدون `/chat/completions` أضافه التطبيق).
   - **Password / API key**: اتركه فارغاً مع LM Studio. املأه فقط إن كان خادمك المتوافق مع OpenAI يتطلّب مصادقة؛ ويُرسل عندها كـ `Authorization: Bearer …` في كل طلب. الحقل مخفي بنقاط، وزر **Show** يكشفه.
   - **Model**: اضغط **Detect models** لقراءة أسماء النماذج من `<base>/models` واختيار واحد (يرسل المفتاح إن وُجد).
   - **Timeout (s)**: ارفعه إن كان النموذج بطيئاً (الافتراضي 300).
   - **Retries**: عدد المحاولات عند انقطاع الاتصال أو انتهاء المهلة (الافتراضي 2).
   - **Max output tokens**: سقف يمنع الانفلات (الافتراضي 12000، و`0` يلغي السقف).
4. اضغط **Test connection**؛ تظهر النتيجة «Connected — N model(s) available.»
5. اضغط **Save settings**.

#### الخيار ب — Google Gemini

1. احصل على مفتاح API من Google AI Studio.
2. **Settings** ← **Engine** ← **Cloud API (Gemini / OpenAI-compatible)**.
3. في لوحة **Cloud API connection** اختر **API provider**:
   - **Google Gemini:** اضغط على المزوّد، واللينك هيتعرض ثابت (`https://generativelanguage.googleapis.com`)؛ الصق المفتاح في **Password / API key** واختر النموذج (مثل `gemini-3.8-flash`).
   - **OpenAI-compatible API:** اكتب **Connection link (API URL)** الكامل (مثلاً `https://openrouter.ai/api/v1` أو `https://api.openai.com/v1`)، والصق المفتاح، واكتب **Model** بالاسم اللي المزوّد بيطلبه (مثل `gpt-4o-mini` أو `deepseek-chat`).
4. اضغط **Test API key**؛ تظهر «API key accepted. Model is reachable.»
5. اضغط **Save settings**.

> حقول Cloud API key وModel تُحفظ حتى لو كان المحرّك النشط هو المحلي، والعكس صحيح. وإن لم تثبّت حزمة Gemini، يعمل التطبيق طبيعياً في الوضع المحلي؛ ولا تُطلب الحزمة إلا عند الترجمة السحابية.

### 5. شخصية المترجم والقوالب

1. في تبويب **Translation** ← بطاقة **Translator persona**.
2. اختر قالباً من **Preset**: Literary، Technical، Faithful، Conversational. يُملأ المربّع النصّي فوراً.
3. أو اكتب شخصيتك بنفسك. العدّاد أسفل المربّع يبيّن عدد الأحرف.
4. **Reset** يعيد القالب الأدبي الافتراضي.
5. الشخصية تُحفظ في الإعدادات عند بدء الترجمة أو بالضغط على `Ctrl + S`.

نصيحة: اجعل الشخصية قصيرة وواضحة. الدور المحدَّد يعطي صوتاً أكثر اتساقاً في الكتاب كلّه من وصف طويل متشعّب.

### 6. القاموس العام (House glossary)

هذا قاموس الدار: ينطبق على كل الكتب. أما أسماء كل كتاب فتُحفظ معه في **Book review**، واعتمادك هناك له الأولوية.

القاموس يثبّت ترجمة الأسماء والمصطلحات المتكرّرة. لا تُحقن إلا المصطلحات الموجودة فعلاً في القطعة الجاري ترجمتها، فلا يتحمّل النموذج قاموساً كاملاً في كل طلب.

1. اذهب إلى تبويب **House glossary**.
2. **Add term** ← اكتب المصطلح الأصلي وترجمته ← **Add**. (المصطلح الموجود مسبقاً يُحدَّث بعد تأكيد.)
3. للبحث: اكتب في حقل البحث؛ النتائج تتحدّث تلقائياً.
4. لكل صفّ زرّا **تعديل** (قلم) و**حذف** (سلّة). الحذف يطلب تأكيداً.
5. **Import CSV**: ملف بأعمدة `source,translation` (الترويسة اختيارية، والفاصل `,` أو `;` أو Tab). تظهر رسالة بعدد المُضاف والمتجاهَل.
6. **Export CSV**: يحفظ القاموس كاملاً بترويسة `source,translation` بترميز UTF‑8 مع BOM (مناسب لـ Excel).
7. عدد المصطلحات يظهر في شريط الإحصاءات أعلى تبويب الترجمة.

### 7. التشغيل والإلغاء والاستئناف

**بدء الترجمة:**

1. اختر المستند واللغتين، وتأكّد من إعداد المحرّك.
2. اضغط **Start translation** أو `Ctrl + Enter`.
3. يقرأ التطبيق الكتاب كله أولًا، ثم يتوقف ويفتح **Book review** لتعتمد الأسماء ودليل الأسلوب.
4. راجع الاسم والترجمة والجنس، ثم اضغط **Approve and continue**.
5. يترجم فصلًا تجريبيًا ويتوقف مرة ثانية. صحّحه كما تحب: بقية الكتاب تتعلم من تصحيحاتك. ثم **Approve and continue**.

لتشغيل الكتاب دون توقف، أطفئ خيار الاعتماد في بطاقة **Options**.

**شاشة Book review:**

- **Names & style**: ملخص الكتاب ودليل الأسلوب والأسماء. عند تغيير اسم، يعرض التطبيق تعديله في النص المترجم.
- **Text**: الأصل بجوار الترجمة. **Accept** يعتمد الفقرة ولا يغيّرها البرنامج بعدها، و**Translate again** يعيد ترجمتها مع ملاحظة منك، و**Use suggestion** يضع اقتراح المدقق في المحرر، ولا يُحفظ إلا عند الضغط على Accept.
- **Flagged paragraphs**: الفقرات التي تستحق المراجعة في الكتاب كله.
- **Export** يعيد إخراج الملفات بعد تعديلاتك، و**Quality report** يفتح تقرير الجودة.
- **Start over** يضع العمل الحالي في مجلد باسم ينتهي بـ `_old` ويبدأ من جديد.

وسوم `<i>` و`<b>` هي المائل والعريض، و`{{fn1}}` موضع الهامش. اتركها في مكانها.

**الإلغاء والاستئناف:** اضغط **Cancel** أو `Esc`. تُحفظ كل فقرة مكتملة، ويُكتب `<الاسم>_PARTIAL.docx`. للاستئناف شغّل الملف نفسه أو اضغط **Continue translation**.

**إن تعذرت ترجمة فقرة:** يتوقف التشغيل ويذكر رقمها. أعد التشغيل، أو اكتب ترجمتها في Book review ثم أكمل.

**الجودة:** من **Settings** ← **Quality and memory** يمكنك إيقاف التحرير الأدبي أو الفحص الأخير لتسريع العمل، وتغيير حجم المقطع، واختيار نموذج مختلف لكل مرحلة.

### 8. قراءة سجل النشاط

- بطاقة **Activity** في تبويب الترجمة تعرض السجل المباشر بوقت كل سطر.
- **Copy** ينسخ السجل إلى الحافظة، و**Clear** يمسحه من العرض فقط.
- السجل الكامل يُكتب أيضاً في `data\logs\app.log` (ملف دوّار: 5 ميجابايت × 3 نسخ). مساره ظاهر في تبويب **About**.

### 9. تغيير المظهر

- من الشريط الجانبي: زر **Light mode** / **Dark mode**، أو `Ctrl + Shift + L`.
- من **Settings** ← **Appearance**: اختر Light أو Dark، ثم **Save settings**.
- **Interface size**: Compact أو Default أو Large. يُطبَّق عند التشغيل التالي.

### 10. التحقّق من التحديثات

1. اذهب إلى **About**.
2. اضغط **Check for updates**.
3. يقرأ التطبيق أحدث إصدار منشور على GitHub:
   - «You are running the latest release.» إذا كنت على الأحدث.
   - «Version vX.Y.Z is available.» مع زر لفتح صفحة الإصدار.
   - «Could not reach GitHub. Check your connection.» عند انقطاع الشبكة.

### 11. المخرجات والمجلّدات

| العنصر | الموضع الافتراضي |
|---|---|
| المستند المترجَم | `data\translated\<الاسم>_translated.docx` |
| النسخة النصية (اختياري) | `data\translated\<الاسم>_translated.txt` |
| المستند الجزئي عند الإلغاء أو الفشل | `data\translated\<الاسم>_PARTIAL.docx` |
| الكتاب الإلكتروني | `data\translated\<الاسم>_translated.epub` |
| مشروع الكتاب وتقرير الجودة | `data\translated\<الاسم>_<لغة>-<لغة>_project\` |
| نسخة من الملف الأصلي | `data\archived\` |
| الإعدادات | `data\config.json` |
| القاموس | `data\glossary.db` |
| السجلات | `data\logs\app.log` |

في النسخة المثبَّتة تُستبدل `data\` بـ `%LOCALAPPDATA%\SecureTranslatorPro\data\`. يمكنك تغيير مجلّدي الإخراج والأرشيف من **Settings** ← **Workspace folders**.

خياران في تبويب الترجمة: **Open the translated document when finished**، و**Also save a plain-text copy**. وبعد الانتهاء يظهر زرّا **Open document** و**Open output folder**.

### 12. حلّ المشكلات الشائعة

| ما تراه | المعنى | ما تفعله |
|---|---|---|
| `Cannot connect to LLM server` | LM Studio غير مشغّل أو العنوان خاطئ | شغّل الخادم، تأكّد من المنفذ 1234، ثم **Test connection** |
| `Local LLM Error (401)` | الخادم المحلي يتطلّب مصادقة | املأ **Password / API key** في لوحة **Local server connection** |
| `LLM request timed out` | النموذج أبطأ من المهلة | ارفع **Timeout** أو استخدم نموذجاً أصغر |
| `Cloud API key is missing` | لا مفتاح في إعدادات السحابة | أضف المفتاح أو بدّل إلى المحلي |
| `Cloud translation needs the Gemini SDK` | حزمة Gemini غير مثبَّتة | `pip install google-genai` ثم أعد التشغيل |
| `Model output was cut off` | تجاوز حدّ الرموز | ارفع **Max output tokens** أو سياق النموذج في LM Studio |
| `Paragraph N could not be translated` | فشل التحقّق أو رفض النموذج | أعد التشغيل، أو اكتب ترجمتها في Book review ثم أكمل |
| `model_access_denied` | المفتاح لا يملك صلاحية على هذا النموذج | اختر نموذجًا متاحًا لحسابك في Settings |
| `Could not read the document` | ترميز غير مدعوم أو ملف تالف | أعد حفظ الملف بترميز UTF‑8 |
| `The selected file no longer exists.` | نُقل الملف أو حُذف بعد اختياره | اختر الملف من جديد (أو من قائمة Recent) |
| التطبيق لا يبدأ | ملف `config.json` تالف | التطبيق يتعافى تلقائياً غالباً؛ وإلا فاحذف الملف ليعود للإعدادات الافتراضية |

### 13. اختصارات لوحة المفاتيح

| الاختصار | الوظيفة |
|---|---|
| `Ctrl + 1` … `Ctrl + 5` | الترجمة / مراجعة الكتاب / القاموس / الإعدادات / حول |
| `Ctrl + O` | اختيار مستند |
| `Ctrl + Enter` | بدء الترجمة |
| `Esc` | إلغاء الترجمة أو إغلاق مربّع حوار |
| `Ctrl + S` | حفظ الإعدادات أو شخصية المترجم |
| `Ctrl + Shift + L` | تبديل الوضع الفاتح/الداكن |
| `F1` | ورقة الاختصارات |

### 14. الخصوصية وأين تُحفظ بياناتك

- **الوضع المحلي**: لا يغادر النص جهازك؛ الطلبات تذهب إلى `localhost` فقط.
- **الوضع السحابي**: يُرسل نصّ المستند إلى المزوّد الذي تحدّده (Google Gemini أو خدمة متوافقة مع OpenAI) عبر مفتاحك ورابط الاتصال اللي كتبته.
- الإعدادات والقواميس والسجلات كلها محلية. مفتاحا API (المحلي الاختياري والسحابي) يُحفظان في Windows Credential Manager. وإن لم يتوفر مخزن مفاتيح على النظام، يُحفظان كنصّ عادي في `config.json`، فلا تشارك هذا الملف حينها.

---

## English

### 1. Before you start

You need one of these:

- **A local engine:** LM Studio (or any OpenAI-compatible server) running on your machine with a
  model loaded. This is the private option — the text never leaves your computer.
- **The cloud engine:** a Google Gemini API key from Google AI Studio. Faster, but it sends the
  document text to Google.

For literary work, prefer a larger model. Small models tend to summarise and drop sentences, which
the automatic validation will reject.

### 2. First launch

1. Start the app: the installed shortcut, or `python main.py` from source.
2. The window opens on the **Translation** tab in dark mode.
3. There is no setup wizard: the data, log and output folders are created automatically.
4. On a fresh install, open **Settings**, configure the engine (section 4), pick the languages
   (section 3), then save.

The version shown in the sidebar, the top bar and the About tab is `3.0.0`.

### 3. Choosing a document and the languages

**Choosing a document:**

1. On the **Translation** tab, click the large document panel, press **Browse file**, or hit
   `Ctrl + O`.
2. Pick a `.txt` or `.docx` file (`.md` and `.text` also work).
3. The limit is 20 MB. Larger files are rejected with "That file is larger than 20 MB."
4. Once read, the file card shows the size, word count and paragraph count, and the path joins the
   **Recent** list (four entries).
5. **Change** reopens the picker; **Remove** clears the selection.

> Drag-and-drop is not implemented. The panel opens the file dialog when clicked.

**Choosing the languages:**

1. Go to **Settings** → **Language pair**.
2. Pick **Source language** and **Target language** (shown as `English (en)`).
3. The `⇄` button swaps them.
4. The two must differ, otherwise saving is refused with "Source and target languages must differ."
5. Press **Save settings**.

Supported languages: English, Arabic, French, German and Spanish. Validation thresholds and style
guidance are tuned for Arabic↔English; other pairs use the generic ratios and guidance.

### 4. Setting up the engine

Settings starts with the **connection type** (Engine). Choosing a type immediately reveals that type's connection panel underneath, marked **● Active connection** with a primary-coloured border:

- **Local (LM Studio / Ollama)** → **Local server connection** panel with **Connection link (API URL)**, **Password / API key** (masked, with Show) and **Model** plus **Detect models**.
- **Cloud API (Gemini / OpenAI-compatible)** → **Cloud API connection** panel with an **API provider**
  choice, an editable **Connection link (API URL)** (fixed only for Gemini), **Password / API key** and
  **Model**.

Each type keeps its own link, key and model when you switch, and both sets are saved by **Save settings**. The page scrolls back to the connection section when the type changes, so no manual scrolling is needed.

#### Option A — LM Studio, locally

1. Open LM Studio, load a model and start the local server (default port 1234).
2. In the app: **Settings** → **Engine** → **Local (LM Studio / Ollama)**.
3. In the **Local server connection** panel:
   - **Connection link (API URL)**: `http://localhost:1234/v1/chat/completions` (a URL without
     `/chat/completions` is completed for you).
   - **Password / API key**: leave it empty for LM Studio. Fill it only when your
     OpenAI-compatible server requires authentication; it is then sent as
     `Authorization: Bearer …` on every request. The field is masked, and **Show** reveals it.
   - **Model**: press **Detect models** to read the model list from `<base>/models` and pick one
     (the key is sent when set).
   - **Timeout (s)**: raise it for slow models (default 300).
   - **Retries**: attempts after a connection error or timeout (default 2).
   - **Max output tokens**: a runaway guard (default 12000; `0` removes the cap).
4. Press **Test connection**; you should see "Connected — N model(s) available."
5. Press **Save settings**.

#### Option B — Google Gemini

1. Get an API key from Google AI Studio.
2. **Settings** → **Engine** → **Cloud API (Gemini / OpenAI-compatible)**.
3. In the **Cloud API connection** panel, choose the **API provider**:
   - **Google Gemini:** its endpoint is shown fixed
     (`https://generativelanguage.googleapis.com`); paste the key into **Password / API key** and pick a
     model (for example `gemini-3.8-flash`).
   - **OpenAI-compatible API:** type the full **Connection link (API URL)** (for example
     `https://openrouter.ai/api/v1` or `https://api.openai.com/v1`), paste the key and enter the exact
     **Model** id your provider expects (for example `gpt-4o-mini` or `deepseek-chat`).
4. Press **Test API key**; you should see "API key accepted. Model is reachable."
5. Press **Save settings**.

> The Cloud API key and model are saved even while the local engine is active, and vice versa.
> Without the Gemini package installed the app still runs normally in local mode; the package is only
> requested when a cloud translation starts.

### 5. Translator persona and presets

1. On the **Translation** tab, open the **Translator persona** card.
2. Choose a **Preset**: Literary, Technical, Faithful or Conversational. The text box fills in
   immediately.
3. Or write your own persona. The counter below the box shows the character count.
4. **Reset** restores the default literary persona.
5. The persona is saved when a translation starts, or with `Ctrl + S`.

Keep it short. A clear role produces a more consistent voice across a whole book than a long,
branching description.

### 6. The house glossary

These terms apply to every book. The names of one book are kept with it in **Book review**, and your decisions there take priority.

The glossary locks the rendering of recurring names and terms. Only terms that actually occur in the
current chunk are injected into the prompt, so the model is never handed the entire term base.

1. Open the **House glossary** tab.
2. **Add term** → type the source term and its translation → **Add**. An existing source term is
   updated after confirmation.
3. To search, type in the search field; results refresh automatically.
4. Every row has an edit (pencil) and a delete (bin) action. Deleting asks for confirmation.
5. **Import CSV**: columns `source,translation` (header optional; `,`, `;` or tab delimited). A
   message reports how many terms were added and how many were skipped.
6. **Export CSV**: writes the whole glossary with a `source,translation` header as UTF-8 with BOM
   (Excel friendly).
7. The term count appears in the stat strip on the Translation tab.

### 7. Running, cancelling and resuming

**Starting:**

1. Pick the document and the languages, and make sure the engine is configured.
2. Press **Start translation** or `Ctrl + Enter`.
3. The app reads the whole book first, then pauses and opens **Book review** so you can approve the
   names and the style guide.
4. Check each name, its translation and gender, then press **Approve and continue**.
5. It translates a sample chapter and pauses again. Correct it the way you like: the rest of the book
   learns from your corrections. Then press **Approve and continue**.

To run without pauses, turn the approval option off in the **Options** card.

**The Book review page:**

- **Names & style**: synopsis, style guide and names. When you change a name, the app offers to update
  the text that is already translated.
- **Text**: source beside translation. **Accept** approves a paragraph, and the app never changes it
  again; **Translate again** produces a new version with your note; **Use suggestion** puts the checker's
  correction in the editor; it is kept once you press Accept.
- **Flagged paragraphs**: everything in the book that is worth a look.
- **Export** writes the files again after your edits; **Quality report** opens the report.
- **Start over** sets the current work aside in a folder ending in `_old` and begins again.

`<i>` and `<b>` mark italic and bold text, and `{{fn1}}` marks a note. Leave them in place.

**Cancelling and resuming:** press **Cancel** or `Esc`. Every finished paragraph is kept and
`<name>_PARTIAL.docx` is written. To resume, run the same file or press **Continue translation**.

**If a paragraph cannot be translated:** the run stops and names it. Run again, or type its
translation in Book review and continue.

**Quality:** in **Settings** → **Quality and memory** you can turn off the literary edit or the final
check for speed, change the passage size and choose a different model for each stage.

### 8. Reading the activity log

- The **Activity** card on the Translation tab shows the live log with a timestamp per line.
- **Copy** puts the log on the clipboard; **Clear** empties the view only.
- The full log is also written to `data\logs\app.log` (rotating, 5 MB × 3). Its path is shown on the
  **About** tab.

### 9. Changing the theme

- From the sidebar: the **Light mode** / **Dark mode** button, or `Ctrl + Shift + L`.
- From **Settings** → **Appearance**: choose Light or Dark, then **Save settings**.
- **Interface size**: Compact, Default or Large. It takes effect on the next launch.

### 10. Checking for updates

1. Open **About**.
2. Press **Check for updates**.
3. The app reads the latest published GitHub release:
   - "You are running the latest release." when you are up to date.
   - "Version vX.Y.Z is available." with a button to open the release page.
   - "Could not reach GitHub. Check your connection." when the network is unavailable.

### 11. Output and folders

| Item | Default location |
|---|---|
| Translated document | `data\translated\<name>_translated.docx` |
| Plain-text copy (optional) | `data\translated\<name>_translated.txt` |
| Partial document on cancel/failure | `data\translated\<name>_PARTIAL.docx` |
| E-book | `data\translated\<name>_translated.epub` |
| Book project and quality report | `data\translated\<name>_<source>-<target>_project\` |
| Copy of the source | `data\archived\` |
| Settings | `data\config.json` |
| Glossary | `data\glossary.db` |
| Logs | `data\logs\app.log` |

In an installed build, replace `data\` with `%LOCALAPPDATA%\SecureTranslatorPro\data\`. Both the
output and archive folders can be changed in **Settings** → **Workspace folders**.

Two options live on the Translation tab: **Open the translated document when finished** and
**Also save a plain-text copy**. When a run completes, **Open document** and **Open output folder**
appear.

### 12. Troubleshooting common errors

| What you see | Meaning | What to do |
|---|---|---|
| `Cannot connect to LLM server` | LM Studio is not running, or the URL is wrong | Start the server, check port 1234, then **Test connection** |
| `Local LLM Error (401)` | The local server requires authentication | Fill **Password / API key** in the **Local server connection** panel |
| `LLM request timed out` | The model is slower than the timeout | Raise **Timeout** or use a smaller model |
| `Cloud API key is missing` | No key in the cloud settings | Add the key, or switch to the local engine |
| `Cloud translation needs the Gemini SDK` | The Gemini package is not installed | `pip install google-genai`, then restart |
| `Model output was cut off` | Token limit reached | Raise **Max output tokens** or the model context in LM Studio |
| `Paragraph N could not be translated` | Validation failed or the model refused | Run again, or type its translation in Book review and continue |
| `model_access_denied` | The key has no access to that model | Choose a model your account can use in Settings |
| `Could not read the document` | Unsupported encoding or damaged file | Re-save the file as UTF-8 |
| `The selected file no longer exists.` | The file moved or was deleted after selection | Pick it again (or use the Recent list) |
| The app will not start | A corrupt `config.json` | The app usually repairs it; otherwise delete the file to fall back to defaults |

### 13. Keyboard shortcuts

| Shortcut | Action |
|---|---|
| `Ctrl + 1` … `Ctrl + 5` | Translation / Book review / House glossary / Settings / About |
| `Ctrl + O` | Choose a document |
| `Ctrl + Enter` | Start the translation |
| `Esc` | Cancel the run or close a dialog |
| `Ctrl + S` | Save settings or the persona |
| `Ctrl + Shift + L` | Toggle light/dark mode |
| `F1` | Shortcut sheet |

### 14. Privacy and where your data lives

- **Local mode:** the text never leaves your machine; requests go to `localhost` only.
- **Cloud mode:** the document text is sent to the provider you configure (Google Gemini, or an
  OpenAI-compatible service at the URL you enter) using your key.
- Settings, glossaries and logs are all local. Both API keys (the optional local one and the cloud one)
  are kept in the Windows Credential Manager. On a system without a credential store they are plain text in
  `config.json` inside your data folder; do not share that file then.
