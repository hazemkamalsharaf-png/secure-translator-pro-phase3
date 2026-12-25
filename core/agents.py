"""Prompts of the publishing team and the transport to local / cloud models."""

import json
import queue
import re
import threading

import requests

from core.logging_helper import AppLogger
from core.memory import ContextPacket
from core.text_utils import extract_translation, parse_json_object, strip_thinking
from data.config import DEFAULT_GEMINI_MODEL

logger = AppLogger.get_instance()


class OutputTruncatedError(Exception):
    """Raised when an LLM output is cut off due to token limits."""

    def __init__(self, message: str, partial: str = ""):
        super().__init__(message)
        self.partial = partial


class TransportError(RuntimeError):
    """The model could not be reached or refused the request.

    Re-translating or splitting the text cannot fix this, so the engine stops
    and lets the user resume.
    """


class BlockedError(RuntimeError):
    """A safety filter returned no text; a retry or a smaller passage may pass."""


def _load_gemini():
    """Import the Gemini SDK lazily so the app starts without cloud packages."""
    try:
        from google import genai  # type: ignore

        return genai
    except Exception as exc:  # noqa: BLE001
        raise TransportError(
            "Cloud translation needs the Gemini SDK. Install it with: pip install google-genai"
        ) from exc


_STOPPED = "Translation stopped by the user."


class _StreamedReply:
    """A finished stream in the shape of an ordinary chat-completions response."""

    def __init__(self, status_code, headers, payload):
        self.status_code = status_code
        self.headers = headers
        self.text = ""
        self._payload = payload

    def json(self):
        return self._payload


def _read_stream(response, stop_event) -> _StreamedReply:
    """Collect server-sent events; closing early makes the server stop generating."""
    content, reasoning, finish = [], [], None
    done = False
    try:
        for line in response.iter_lines():
            if stop_event.is_set():
                raise TransportError(_STOPPED)
            if not line.startswith(b"data:"):
                continue
            data = line[5:].strip()
            if data == b"[DONE]":
                done = True
                break
            try:
                event = json.loads(data)
            except ValueError:
                continue
            if event.get("error"):
                return _StreamedReply(response.status_code, response.headers, {"error": event["error"]})
            for choice in (event.get("choices") or [])[:1]:
                delta = choice.get("delta") or choice.get("message") or {}
                content.append(delta.get("content") or "")
                reasoning.append(delta.get("reasoning_content") or delta.get("reasoning") or "")
                finish = choice.get("finish_reason") or finish
    except requests.exceptions.ChunkedEncodingError as exc:
        raise requests.exceptions.ConnectionError(str(exc)) from exc
    except requests.exceptions.ConnectionError as exc:
        if "timed out" in str(exc).lower():
            raise requests.exceptions.Timeout(str(exc)) from exc
        raise
    finally:
        response.close()
    if not done and finish is None:
        # Half a chapter must never be taken for a whole one.
        raise requests.exceptions.ConnectionError("The stream ended before the answer was complete")
    message = {"content": "".join(content), "reasoning_content": "".join(reasoning)}
    return _StreamedReply(response.status_code, response.headers,
                          {"choices": [{"message": message, "finish_reason": finish}]})


LANG_NAMES = {
    "en": "English",
    "ar": "Arabic",
    "fr": "French",
    "de": "German",
    "es": "Spanish",
}




# ── Language-pair guidance (injected into every translation agent) ──────────
_GUIDANCE_AR_EN = (
    "ARABIC -> ENGLISH GUIDANCE\n"
    "- REGISTER: Write modern literary English: clear, natural, restrained. Match the intensity of the "
    "source; do NOT make it more ornate, solemn or archaic than the Arabic is. Do not use thee/thou/thy, "
    "hath/doth, unto, wroth, lo, behold, or capitalized pronouns for gods or narrator (He/Him/His/Himself), "
    "unless the source itself is deliberately archaic.\n"
    "- SYNTAX: Arabic chains clauses with و / ف / ثم and long participial phrases. Re-cut them into natural "
    "English sentences (split or merge as English needs) WITHOUT dropping any clause or detail. Do not copy "
    "Arabic repetition or rhetorical parallelism unless it is clearly deliberate.\n"
    "- AMBIGUOUS WORDS: Arabic is usually written without short vowels. Before choosing a reading, check "
    "grammar and context (e.g. نست = 'she forgot', never a name; برد = cold or hail depending on context). "
    "A verb is never a proper noun. NEVER invent a character, place or name: a word is a name only if the "
    "glossary lists it or the source clearly uses it as one.\n"
    "- NAMES: Well-known historical or mythological names use their standard English form. Every other name "
    "follows the glossary, otherwise one consistent transliteration used everywhere.\n"
    "- ADDRESS & TERMS: Render honorifics and forms of address consistently and plainly. Pick ONE English "
    "equivalent for each recurring term and keep it for the whole text; the glossary comes first.\n"
    "- DIALOGUE: Use straight double quotation marks for speech; do not start dialogue lines with dashes."
)

_GUIDANCE_EN_AR = (
    "ENGLISH -> ARABIC GUIDANCE\n"
    "- REGISTER: Fluent literary Modern Standard Arabic matching the intensity of the source. Avoid calques "
    "of English syntax (long passive chains, literal prepositions); use natural Arabic word order and connectors.\n"
    "- PUNCTUATION: Arabic punctuation (، ؛ ؟) and one consistent quotation style.\n"
    "- NAMES & TERMS: Follow the glossary; otherwise one consistent Arabic spelling per name and one Arabic "
    "equivalent per recurring term.\n"
    "- IDIOMS: Render meaning and tone, not word-for-word.\n"
    "- Add tashkeel only where it prevents real ambiguity."
)

_GUIDANCE_GENERIC = (
    "GENERAL GUIDANCE\n"
    "- Translate for meaning, tone and register; the result must read like prose originally written in the "
    "target language, never like a literal rendering.\n"
    "- One consistent rendering per recurring term and per name; the glossary comes first.\n"
    "- Match the intensity of the source; do not embellish."
)

_OUTPUT_CONTRACT = (
    "OUTPUT CONTRACT: Put the complete translation inside <translation> and </translation> tags and write "
    "nothing outside them. No markdown, no asterisks, no '#' headings, no bullet lists, no notes."
)

_MARKER_RULES = (
    "- Paragraphs are numbered [[1]], [[2]]... Return every number exactly once, in order, followed by that "
    "paragraph. Never merge, split or skip paragraphs.\n"
    "- Keep <i>…</i> and <b>…</b> around the corresponding words, keep {{fn1}}-style note marks where they "
    "belong, and keep ' | ' between table cells."
)

_MAX_RATE_LIMIT_WAITS = 8


class AgentOrchestrator:
    def __init__(self, config_manager, stop_event: threading.Event | None = None):
        """
        config_manager: An instance of ConfigManager
        stop_event: optional event used to abort between model calls
        """
        self.config_manager = config_manager
        self.config = config_manager.config
        self.engine_mode = self.config.get("engine_mode", "local")
        # Persistent HTTP session for local LLM connection pooling (Keep-Alive)
        self.session = requests.Session()
        self.session.headers.update({"Content-Type": "application/json"})
        self._configured_gemini_key = None
        self._new_client = None
        self.stop_event = stop_event or threading.Event()
        self._stage = ""
        # Fixed for the whole run, so changing Settings mid-book cannot switch the direction.
        self.languages = (self._configured("source_lang", "en"), self._configured("target_lang", "ar"))
        # Added to every call's temperature. The engine raises it on retries so a failing chunk is not
        # re-run with the exact same settings (which tends to fail the exact same way).
        self.temperature_offset = 0.0

    # ── Language helpers ────────────────────────────────────────────────────
    def _get_lang_code(self, key, default_code):
        return self.languages[0 if key == "source_lang" else 1] or default_code

    def _configured(self, key, default_code):
        return (self.config.get(key) or default_code).strip().lower()

    def _get_lang_name(self, key, default_code):
        code = self._get_lang_code(key, default_code)
        return LANG_NAMES.get(code, code)

    def _get_source_lang_name(self):
        return self._get_lang_name("source_lang", "en")

    def _get_target_lang_name(self):
        return self._get_lang_name("target_lang", "ar")

    def _pair_guidance(self):
        pair = (self._get_lang_code("source_lang", "en"), self._get_lang_code("target_lang", "ar"))
        if pair == ("ar", "en"):
            return _GUIDANCE_AR_EN
        if pair == ("en", "ar"):
            return _GUIDANCE_EN_AR
        return _GUIDANCE_GENERIC

    # ── LLM transport ───────────────────────────────────────────────────────
    def _wait(self, seconds):
        """Sleep between retries, but wake up at once when the user stops the run."""
        if self.stop_event.wait(seconds):
            raise TransportError(_STOPPED)

    def _interruptible(self, action):
        """Run a blocking request so that Stop takes effect at once."""
        results: queue.Queue = queue.Queue(1)

        def work():
            try:
                results.put((action(), None))
            except BaseException as exc:  # noqa: BLE001 - re-raised in the caller
                results.put((None, exc))

        threading.Thread(target=work, daemon=True, name="ModelRequest").start()
        while True:
            try:
                result, error = results.get(timeout=0.2)
            except queue.Empty:
                if self.stop_event.is_set():
                    raise TransportError(_STOPPED) from None
                continue
            if error is not None:
                raise error
            return result

    def _post(self, url, payload, timeout, headers):
        """Send a chat request as a stream, so ``timeout`` limits silence and not the whole answer."""
        def send():
            response = self.session.post(url, json={**payload, "stream": True}, timeout=timeout,
                                         headers=headers or None, stream=True)
            kind = (getattr(response, "headers", None) or {}).get("Content-Type", "")
            if response.status_code == 200 and "text/event-stream" in kind:
                return _read_stream(response, self.stop_event)
            getattr(response, "content", None)   # read the body here, off the caller's thread
            return response

        return self._interruptible(send)

    def _model_for_stage(self, configured):
        stage_models = self.config.get("stage_models") or {}
        return (stage_models.get(self._stage) or "").strip() or configured

    @staticmethod
    def _rate_limit_delay(response, attempt):
        """Seconds to wait after HTTP 429: the server's Retry-After, else 5, 10, 20, 40, 60."""
        try:
            return min(120.0, max(1.0, float((getattr(response, "headers", None) or {}).get("Retry-After"))))
        except (TypeError, ValueError):
            return min(60.0, 5.0 * 2 ** attempt)

    def _call_llm(self, system_prompt, user_prompt, temperature=0.3, stage=""):
        self._stage = stage
        if self.stop_event.is_set():
            raise TransportError(_STOPPED)
        temperature = min(1.0, temperature + self.temperature_offset)
        if hasattr(self.config_manager, "get_config"):
            self.config = self.config_manager.get_config()
        self.engine_mode = self.config.get("engine_mode", "local")
        if self.engine_mode == "cloud":
            provider = (self.config.get("cloud_settings", {}).get("provider") or "gemini").lower()
            if provider in ("gemini", "google"):
                return self._call_cloud_gemini(system_prompt, user_prompt, temperature=temperature)
            # Any other provider is treated as an OpenAI-compatible chat API.
            return self._call_cloud_openai(system_prompt, user_prompt, temperature=temperature)
        return self._call_local(system_prompt, user_prompt, temperature=temperature)

    def _call_local(self, system_prompt, user_prompt, temperature=0.3):
        # Verify response validity before processing
        settings = self.config.get("local_settings", {})

        base_url = settings.get("base_url", "http://localhost:1234/v1").strip().rstrip('/')
        url = base_url if base_url.endswith("/chat/completions") else f"{base_url}/chat/completions"
        model = self._model_for_stage(settings.get("model_name", "local-model"))
        local_api_key = (settings.get("api_key") or "").strip()
        request_headers = {}
        if local_api_key:
            # Optional bearer token: LM Studio ignores it, but authenticated
            # OpenAI-compatible servers (Ollama proxies, vLLM, LiteLLM) need it.
            request_headers["Authorization"] = f"Bearer {local_api_key}"

        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
            "top_p": 0.9,
        }
        # Hard cap on generated tokens: a 400-word chunk needs ~1,000 output tokens, so this leaves a wide
        # margin while stopping a runaway generation (repetition loop / endless reasoning). Set
        # "max_tokens" in local_settings to change it (0 disables the cap).
        max_tokens = settings.get("max_tokens", 12000)
        if max_tokens:
            payload["max_tokens"] = int(max_tokens)

        timeout = int(settings.get("timeout", 600))
        max_retries = int(settings.get("max_retries", 2))

        last_error = None
        for attempt in range(max_retries + 1):
            if self.stop_event.is_set():
                raise TransportError(_STOPPED)
            try:
                logger.debug(
                    f"LLM request attempt {attempt + 1}/{max_retries + 1} → {url} "
                    f"(model={model}, timeout={timeout}s)"
                )
                response = self._post(url, payload, timeout, request_headers)

                try:
                    data = response.json()
                except ValueError:
                    if response.status_code >= 500 and attempt < max_retries:
                        last_error = f"Non-JSON server response ({response.status_code})"
                        self._wait(2 * (attempt + 1))
                        continue
                    raise TransportError(f"Local LLM Error: Received non-JSON response. Status: {response.status_code}")

                if response.status_code == 200:
                    if 'choices' in data and data['choices']:
                        choice = data['choices'][0]
                        message = choice.get('message', {})
                        if choice.get('finish_reason') == 'length':
                            reasoning = message.get('reasoning_content') or ""
                            partial = (f"[REASONING]\n{reasoning}\n\n" if reasoning else "") + \
                                      f"[CONTENT]\n{message.get('content') or ''}"
                            raise OutputTruncatedError(
                                "Model output was cut off (token limit reached). Increase the context "
                                "length / max_tokens in LM Studio or reduce the chunk size.",
                                partial=partial,
                            )
                        return (message.get('content') or "").strip()
                    elif 'error' in data:
                        logger.error(f"LM Studio error detail: {data['error']}")
                        raise TransportError(f"LM Studio refused the prompt: {data['error']}")
                    else:
                        raise TransportError("Received a 200 OK, but no 'choices' or 'error' key found in JSON.")
                else:
                    error_msg = data.get('error', response.text)
                    if response.status_code >= 500 and attempt < max_retries:
                        last_error = f"Server error ({response.status_code}): {error_msg}"
                        logger.warning(f"Local server error — retrying ({attempt + 1}/{max_retries})…")
                        self._wait(2 * (attempt + 1))
                        continue
                    raise TransportError(f"Local LLM Error ({response.status_code}): {error_msg}")

            except requests.exceptions.Timeout:
                last_error = f"Request timed out after {timeout}s"
                if attempt < max_retries:
                    logger.warning(f"Timeout — retrying ({attempt + 1}/{max_retries})…")
                    continue
                raise TransportError(f"LLM request timed out: {last_error}. Try increasing the timeout in settings.")
            except requests.exceptions.ConnectionError:
                last_error = "Connection failed — is LM Studio running?"
                if attempt < max_retries:
                    # Give a server that is restarting or loading a model time to come back.
                    logger.warning(f"Connection error — retrying ({attempt + 1}/{max_retries})…")
                    self._wait(3 * (attempt + 1))
                    continue
                raise TransportError(f"Cannot connect to LLM server: {last_error}. Ensure LM Studio server is running.")
            except OutputTruncatedError:
                raise
            except RuntimeError:
                # Non-retryable (LM Studio refusal, truncated output, bad JSON)
                raise

        raise TransportError(f"LLM request failed after {max_retries + 1} attempts: {last_error}")

    def _call_cloud_openai(self, system_prompt, user_prompt, temperature=0.3):
        """Call any OpenAI-compatible cloud endpoint (OpenAI, OpenRouter, Groq…)."""
        settings = self.config.get("cloud_settings", {})
        api_key = (settings.get("api_key") or "").strip()
        base_url = (settings.get("base_url") or "").strip().rstrip("/")
        if not base_url:
            raise TransportError(
                "Cloud API URL is missing. Add the provider's chat-completions URL in "
                "Settings → Cloud API connection."
            )
        url = base_url if base_url.endswith("/chat/completions") else f"{base_url}/chat/completions"
        model_name = self._model_for_stage((settings.get("model_name") or "").strip())
        if not model_name:
            raise TransportError("Cloud model name is missing. Add it in Settings → Cloud API connection.")

        max_retries = int(settings.get("max_retries", 2))
        max_tokens = int(settings.get("max_output_tokens", 0) or 0)
        timeout = int(settings.get("timeout", 600) or 600)
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        logger.debug(f"Cloud OpenAI-compatible request → {url} (model={model_name})")

        payload = {
            "model": model_name,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
            "top_p": 0.9,
        }
        if max_tokens:
            payload["max_tokens"] = max_tokens

        last_error = None
        rate_limited = 0
        attempt = -1
        while attempt < max_retries:
            attempt += 1
            if self.stop_event.is_set():
                raise TransportError(_STOPPED)
            try:
                response = self._post(url, payload, timeout, headers)
                if response.status_code == 429 and rate_limited < _MAX_RATE_LIMIT_WAITS:
                    # Common on free models. Waiting does not use up the normal retries.
                    delay = self._rate_limit_delay(response, rate_limited)
                    rate_limited += 1
                    attempt -= 1
                    logger.warning(f"Cloud API rate limit reached; waiting {delay:.0f}s")
                    self._wait(delay)
                    continue
                try:
                    data = response.json()
                except ValueError:
                    if response.status_code >= 500 and attempt < max_retries:
                        last_error = f"Non-JSON server response ({response.status_code})"
                        self._wait(2 * (attempt + 1))
                        continue
                    raise TransportError(
                        f"Cloud API returned a non-JSON response (HTTP {response.status_code})."
                    )

                if response.status_code == 200:
                    choices = data.get("choices") or []
                    if not choices:
                        error = data.get("error") or "no choices in the response"
                        raise TransportError(f"Cloud API returned no translation: {error}")
                    choice = choices[0]
                    message = choice.get("message", {})
                    if choice.get("finish_reason") == "length":
                        reasoning = message.get("reasoning_content") or ""
                        partial = (f"[REASONING]\n{reasoning}\n\n" if reasoning else "") + \
                                  f"[CONTENT]\n{message.get('content') or ''}"
                        raise OutputTruncatedError(
                            "Cloud model output was cut off (token limit reached). "
                            "Increase max output tokens or reduce the chunk size.",
                            partial=partial,
                        )
                    return (message.get("content") or "").strip()

                error_detail = data.get("error", response.text)
                if response.status_code >= 500 and attempt < max_retries:
                    last_error = f"Server error ({response.status_code}): {error_detail}"
                    self._wait(2 * (attempt + 1))
                    continue
                if response.status_code in (401, 403):
                    raise TransportError(
                        f"Cloud API rejected the key (HTTP {response.status_code}). "
                        f"Check the Password / API key in Settings. Server said: {str(error_detail)[:200]}"
                    )
                raise TransportError(f"Cloud API error ({response.status_code}): {error_detail}")

            except OutputTruncatedError:
                raise
            except requests.exceptions.Timeout:
                last_error = f"Request timed out after {timeout}s"
                if attempt < max_retries:
                    continue
                raise TransportError(f"Cloud API request timed out: {last_error}")
            except requests.exceptions.ConnectionError:
                last_error = f"Could not connect to {url}"
                if attempt < max_retries:
                    self._wait(3 * (attempt + 1))
                    continue
                raise TransportError(f"Cloud API connection failed: {last_error}")
            except requests.exceptions.RequestException as exc:
                last_error = str(exc)
                if attempt < max_retries:
                    self._wait(3 * (attempt + 1))
                    continue
                raise TransportError(f"Cloud API request failed: {last_error}")
            except RuntimeError:
                raise

        raise TransportError(f"Cloud API request failed after {max_retries + 1} attempts: {last_error}")

    def _call_cloud_gemini(self, system_prompt, user_prompt, temperature=0.3):
        settings = self.config.get("cloud_settings", {})
        api_key = (settings.get("api_key") or "").strip()
        if not api_key:
            raise TransportError("Cloud API key is missing. Add it in Settings → Cloud model.")

        model_name = self._model_for_stage(settings.get("model_name") or DEFAULT_GEMINI_MODEL)
        max_retries = int(settings.get("max_retries", 2))
        max_output_tokens = int(settings.get("max_output_tokens", 0) or 0)
        timeout = int(settings.get("timeout", 600) or 600)
        sdk = _load_gemini()
        logger.debug(f"Cloud LLM request (model={model_name})")

        if self._configured_gemini_key != api_key or self._new_client is None:
            self._new_client = sdk.Client(api_key=api_key, http_options={"timeout": timeout * 1000})
            self._configured_gemini_key = api_key

        options = {"system_instruction": system_prompt}
        generation = re.match(r"gemini-(\d+)", model_name)
        if not generation or int(generation.group(1)) < 3:
            # Google advises against lowering the temperature of Gemini 3 and later.
            options["temperature"] = temperature
        if max_output_tokens:
            options["max_output_tokens"] = max_output_tokens

        for attempt in range(max_retries + 1):
            if self.stop_event.is_set():
                raise TransportError(_STOPPED)
            try:
                response = self._interruptible(lambda: self._new_client.models.generate_content(
                    model=model_name, contents=user_prompt, config=options))
                candidates = getattr(response, "candidates", None) or []
                if candidates and "MAX_TOKENS" in str(getattr(candidates[0], "finish_reason", "")):
                    raise OutputTruncatedError("Gemini output was cut off (MAX_TOKENS).")
                try:
                    text = response.text
                except Exception as exc:  # noqa: BLE001 - blocked or empty candidate
                    raise BlockedError(
                        f"Gemini returned no text (blocked by a safety filter or empty): {exc}") from exc
                if not (text or "").strip():
                    feedback = getattr(response, "prompt_feedback", None) or ""
                    raise BlockedError(f"Gemini returned no text (blocked by a safety filter or empty). {feedback}")

                logger.info(f"Cloud LLM response received (model={model_name})")
                return (text or "").strip()

            except OutputTruncatedError:
                raise
            except BlockedError:
                raise
            except TransportError:
                raise
            except Exception as exc:  # noqa: BLE001 - classify and retry
                message = str(exc)
                transient = any(
                    key in message
                    for key in ("429", "500", "502", "503", "504", "timed out", "Deadline",
                                "UNAVAILABLE", "ResourceExhausted")
                )
                if transient and attempt < max_retries:
                    wait = 2 * (attempt + 1)
                    logger.warning(
                        f"Gemini transient error, retrying in {wait}s "
                        f"({attempt + 1}/{max_retries}): {message[:120]}"
                    )
                    self._wait(wait)
                    continue
                if "404" in message or "NOT_FOUND" in message:
                    raise TransportError(
                        f"Gemini model '{model_name}' is not available to this API key. It may have been retired: "
                        "choose another model in Settings.") from exc
                raise TransportError(f"Gemini API error (model={model_name}): {message}") from exc

    # ── Prompt helpers ──────────────────────────────────────────────────────
    def _system(self, role, packet, persona, rules, contract=_OUTPUT_CONTRACT):
        """Book-level material first: identical across calls, so providers can cache it."""
        parts = [role]
        if persona:
            parts.append(f"PUBLISHER'S INSTRUCTIONS\n{persona}")
        parts.append(self._pair_guidance())
        if packet.book:
            parts.append(packet.book)
        parts += [rules, contract]
        return "\n\n".join(parts)

    @staticmethod
    def _context(packet):
        head = f"{packet.passage}\n\n" if packet.passage else ""
        return f"{head}[MANDATORY NAMES AND TERMS — use exactly these renderings]\n{packet.terms or 'None.'}\n\n"

    # ── Agent 1: Analyst (reads the whole book before translation starts) ───
    def run_analysis_agent(self, section_text, title="", known_terms=""):
        """Return ``{"summary", "characters", "places", "terms"}`` for one chapter."""
        src, tgt = self._get_source_lang_name(), self._get_target_lang_name()
        system_prompt = (
            f"You prepare a {src} book for translation into {tgt} at a publishing house. Read the chapter and "
            "record what the translators must remember. Reply with ONE JSON object and nothing else:\n"
            '{"summary": "4-7 English sentences: who does what to whom, where, and how it ends",\n'
            ' "characters": [{"source": "", "target": "", "gender": "male|female|plural|unknown", '
            '"note": "role, relations, way of speaking; max 15 words"}],\n'
            ' "places": [{"source": "", "target": "", "note": ""}],\n'
            ' "terms": [{"source": "", "target": "", "note": ""}]}\n\n'
            "RULES\n"
            f"- \"source\" is the exact {src} spelling found in the chapter, without attached prefixes or suffixes.\n"
            f"- \"target\" is the {tgt} form every translator will use. Famous names take their standard form.\n"
            "- List only real proper names and fixed nicknames under characters and places. Ordinary words "
            "(a woman, the house, a blue door) are never listed. A city is a place, not a character.\n"
            "- \"terms\": recurring titles, forms of address, invented or culture-specific words that need one "
            "fixed rendering. Never ordinary vocabulary. At most 15.\n"
            "- Decide gender only from evidence in the text; otherwise use \"unknown\".\n"
            "- Reuse the renderings of the names already recorded; do not record them again unless you learned "
            "their gender or role.\n\n"
            f"{self._pair_guidance()}"
        )
        user_prompt = (
            f"[ALREADY RECORDED]\n{known_terms or 'Nothing yet.'}\n\n"
            f"[CHAPTER{': ' + title if title else ''}]\n---\n{section_text}\n---\nReturn the JSON object now."
        )
        data = parse_json_object(self._call_llm(system_prompt, user_prompt, temperature=0.1, stage="analysis"))
        result = {"summary": str(data.get("summary") or "").strip()}
        for key in ("characters", "places", "terms"):
            items = data.get(key)
            result[key] = [item for item in items if isinstance(item, dict)] if isinstance(items, list) else []
        if not result["summary"]:
            raise ValueError("The analysis has no summary")
        return result

    def run_term_audit_agent(self, entries, summaries=""):
        """Judge recorded names against quotations from the whole book.

        One chapter is often not enough to read an unvocalized or ambiguous word,
        and a wrong rendering in the list would be repeated through the book.
        Returns ``{"fix": [...], "remove": [source, ...]}``.
        """
        src, tgt = self._get_source_lang_name(), self._get_target_lang_name()
        system_prompt = (
            f"You are the terminology editor of a publishing house ({src} into {tgt}). The list below was made "
            "chapter by chapter, before the whole story was known, and it contains mistakes. Every translator will "
            "be forced to use it, so a mistake would be repeated in the whole book. For EACH entry, read all its "
            "quotations and ask:\n"
            "1. Which meanings or readings can the word have (different vowels, homographs, figurative use)? Which "
            "one fits EVERY quotation and the plot? If the recorded translation follows another reading, fix it.\n"
            "2. Is it really a person, a place or a term? Is the gender right? Is the note true?\n"
            "3. Is it an ordinary word that needs no fixed rendering? Then remove it.\n"
            "The quotations are the evidence; summaries and notes may repeat the same mistakes.\n"
            "Reply with ONE JSON object and nothing else. List only entries that must change:\n"
            '{"fix": [{"source": "exactly as listed", "reason": "short", "target": "", '
            '"kind": "character|place|term", "gender": "male|female|plural|unknown", "note": "max 15 words"}],\n'
            ' "remove": ["source"]}'
        )
        user_prompt = f"[CHAPTER SUMMARIES]\n{summaries or 'Not available.'}\n\n[LIST WITH QUOTATIONS]\n{entries}"
        data = parse_json_object(self._call_llm(system_prompt, user_prompt, temperature=0.1, stage="analysis"))
        fixes, removed = data.get("fix"), data.get("remove")
        return {
            "fix": [item for item in fixes if isinstance(item, dict)] if isinstance(fixes, list) else [],
            "remove": [str(item) for item in removed] if isinstance(removed, list) else [],
        }

    # ── Agent 2: Editorial director (synopsis and style guide) ──────────────
    def run_brief_agent(self, summaries, sample_text, persona=""):
        """Return ``(synopsis, style_guide)`` for the whole book."""
        src, tgt = self._get_source_lang_name(), self._get_target_lang_name()
        system_prompt = (
            f"You are the editorial director of a publishing house. A {src} book will be translated into {tgt} by "
            "a team. From the chapter summaries and excerpts write, in English:\n"
            "<synopsis>150-250 words: premise, main characters and their relations, setting, arc, ending."
            "</synopsis>\n"
            "<style>Exactly 6 lines starting with '- ': (1) genre and register of the MAIN narrative; a solemn "
            "prologue must not define the whole book; (2) point of view, and ONE narrative tense for the "
            "translation: the tense the source narrates in; (3) rhythm and sentence length; (4) dialogue: how the main characters differ in speech; "
            f"(5) how the {tgt} should sound and what it must avoid; (6) one convention each for quotation marks, "
            "honorifics and numbers.</style>\n"
            "Do not translate the excerpts. Write nothing outside the two tags."
        )
        user_prompt = (
            f"[PUBLISHER'S INSTRUCTIONS]\n{persona or 'Standard literary fidelity.'}\n\n"
            f"[CHAPTER SUMMARIES]\n{summaries or 'Not available.'}\n\n[EXCERPTS]\n---\n{sample_text}\n---"
        )
        raw = strip_thinking(self._call_llm(system_prompt, user_prompt, temperature=0.2, stage="analysis"))
        found = {
            name: (match.group(1).strip() if match else "")
            for name in ("synopsis", "style")
            for match in [re.search(rf"<{name}>(.*?)(?:</|<(?:synopsis|style)>|$)", raw, re.S | re.I)]
        }
        if not found["style"]:
            raise ValueError("The style guide is missing")
        return found["synopsis"], found["style"]

    # ── Agent 3: Translator ─────────────────────────────────────────────────
    def run_drafting_agent(self, text, packet=None, persona="", note=""):
        packet = packet or ContextPacket()
        src, tgt = self._get_source_lang_name(), self._get_target_lang_name()
        system_prompt = self._system(
            f"You are a literary translator working on one book, {src} into {tgt}. You know the whole story.",
            packet, persona,
            "TRANSLATION PROTOCOL\n"
            "- Every sentence of the source must appear in the translation: no summarizing, omission, addition "
            "or commentary.\n"
            "- Use the context to resolve pronouns, omitted subjects, tense, irony and references to earlier events.\n"
            f"- The result must read as prose written in {tgt}; match the register and intensity of the source.\n"
            + _MARKER_RULES,
        )
        user_prompt = (
            self._context(packet)
            + (f"[THE EDITOR'S NOTE FOR THIS PASSAGE — obey it]\n{note}\n\n" if note else "")
            + f"[SOURCE TEXT ({src}) — TRANSLATE THIS]\n---\n{text}\n---\n"
            f"Translate every numbered paragraph into {tgt} now."
        )
        return extract_translation(self._call_llm(system_prompt, user_prompt, temperature=0.3, stage="draft"))

    # ── Agent 4: Bilingual reviser ──────────────────────────────────────────
    def run_review_agent(self, source_text, draft, packet=None, persona=""):
        """Return ``(corrected_text, new_terms)``."""
        packet = packet or ContextPacket()
        src, tgt = self._get_source_lang_name(), self._get_target_lang_name()
        system_prompt = self._system(
            f"You are a senior bilingual reviser ({src} into {tgt}). Compare the draft with the source sentence by "
            "sentence and correct it.",
            packet, persona,
            "CHECK, IN THIS ORDER\n"
            "1. MISTRANSLATION: ambiguous words, wrong subject or object, wrong tense, a common word taken for a name.\n"
            "2. CONTINUITY with the previous passage and the people listed: who is speaking, he/she, tense, names, "
            "forms of address, facts.\n"
            "3. OMISSION / ADDITION: every source sentence is present, nothing is added.\n"
            "4. MANDATORY NAMES AND TERMS are used exactly.\n"
            f"5. LITERAL idioms, metaphors and humour, and any {tgt} that sounds translated.\n"
            "Copy sentences that are already right unchanged. Do not shorten.\n" + _MARKER_RULES,
            contract=_OUTPUT_CONTRACT.replace("write nothing outside them", "write nothing else except the list below")
            + "\nAfter </translation> add <new_terms></new_terms>: one 'source => target' line for each proper name "
              "in the passage that is missing from the mandatory list. Leave it empty if there is none.",
        )
        user_prompt = (
            self._context(packet)
            + f"[SOURCE TEXT ({src})]\n---\n{source_text}\n---\n\n[DRAFT TRANSLATION ({tgt})]\n---\n{draft}\n---\n\n"
            f"Return the corrected {tgt} translation with the same paragraph numbers."
        )
        raw = strip_thinking(self._call_llm(system_prompt, user_prompt, temperature=0.2, stage="review"))
        terms = []
        listed = re.search(r"<new_terms>(.*?)(?:</new_terms>|$)", raw, re.S | re.I)
        if listed:
            raw = raw[:listed.start()] + raw[listed.end():]
            for line in listed.group(1).splitlines():
                source, arrow, target = line.partition("=>")
                source, target = source.strip(" -•\"'\t"), target.strip(" \"'\t")
                if arrow and source and target and len(source.split()) <= 5:
                    terms.append((source, target))
        return extract_translation(raw), terms

    # ── Agent 5: Literary editor (never sees the source) ────────────────────
    def run_literary_edit_agent(self, text, packet=None, persona=""):
        packet = packet or ContextPacket()
        tgt = self._get_target_lang_name()
        system_prompt = self._system(
            f"You are the literary editor of a {tgt} publishing house. The chapter below will be printed. You do not "
            f"have the original; judge it only as {tgt} prose.",
            packet, persona,
            "EDIT FOR\n"
            "- sentences that sound translated, stiff word order, needless repetition and connectors;\n"
            "- rhythm and flow across paragraphs, natural dialogue, a distinct voice for each speaker;\n"
            "- one narrative tense and one register through the whole chapter; correct punctuation.\n"
            "NEVER change facts, events, names, numbers, who speaks or what is implied. Never add imagery, explain, "
            "shorten or merge paragraphs. If a sentence is unclear, leave it as it is. Leave good sentences alone.\n"
            + _MARKER_RULES,
        )
        user_prompt = (
            self._context(packet)
            + f"[CHAPTER TEXT ({tgt}) — EDIT THIS]\n---\n{text}\n---\nReturn the full edited text, with every "
            f"sentence, as {max(1, text.count('[['))} numbered paragraph(s). Do not summarize."
        )
        return extract_translation(self._call_llm(system_prompt, user_prompt, temperature=0.3, stage="edit"))

    # ── Agent 6: Final checker ──────────────────────────────────────────────
    def run_check_agent(self, source_text, translation, packet=None):
        """Return a list of ``{"p", "severity", "type", "note", "fix"}``."""
        packet = packet or ContextPacket()
        src, tgt = self._get_source_lang_name(), self._get_target_lang_name()
        system_prompt = (
            f"You are the last proofreader before printing a {src} into {tgt} translation. Report only REAL errors, "
            "not matters of taste. Reply with ONE JSON object and nothing else:\n"
            '{"issues": [{"p": 3, "severity": "major|minor", "type": "meaning|omission|addition|name|pronoun|'
            'consistency|language", "note": "short English explanation", '
            f'"fix": "the complete corrected {tgt} paragraph"}}]}}\n'
            '- "p" is the paragraph number. "major" = the reader is told something wrong or loses content.\n'
            '- "fix" repeats the whole paragraph without its number, changing only the error and keeping <i>, <b> '
            "and {{fn}} marks.\n"
            '- The mandatory list can itself be wrong. If one of its renderings contradicts the source here, report '
            'it with type "name".\n'
            '- If everything is correct return {"issues": []}.\n\n' + self._pair_guidance()
        )
        user_prompt = (
            self._context(packet)
            + f"[SOURCE ({src})]\n---\n{source_text}\n---\n\n[TRANSLATION ({tgt})]\n---\n{translation}\n---"
        )
        data = parse_json_object(self._call_llm(system_prompt, user_prompt, temperature=0.1, stage="check"))
        issues = data.get("issues")
        return [issue for issue in issues if isinstance(issue, dict)] if isinstance(issues, list) else []

    def close(self):
        # Ensure all resources are properly closed to prevent memory leaks
        """Close the persistent HTTP session cleanly."""
        try:
            self.session.close()
        except Exception:
            pass
