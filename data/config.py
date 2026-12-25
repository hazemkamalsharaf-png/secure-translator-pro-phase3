"""Configuration manager with defaults, validation and atomic saves."""

from __future__ import annotations

import copy
import json
import os
import threading

LANGUAGES = {"en", "ar", "fr", "de", "es"}
THEME_MODES = {"light", "dark"}
ENGINE_MODES = {"local", "cloud"}

DEFAULT_GEMINI_MODEL = "gemini-3.8-flash"
# Shut down by Google: a saved choice is replaced by the default.
_RETIRED_MODELS = ("gemini-1.0", "gemini-1.5", "gemini-2.0")

# Settings kept in the operating system's credential store.
_SECRETS = {"local_api_key": "local_settings", "cloud_api_key": "cloud_settings"}

DEFAULT_CONFIG: dict = {
    "engine_mode": "local",
    "theme_mode": "dark",
    "ui_scale": 1.0,
    "source_lang": "en",
    "target_lang": "ar",
    "output_dir": "",
    "archive_dir": "",
    "open_when_done": False,
    "save_txt_copy": False,
    "translator_persona": "",
    # Publishing workflow
    "approve_first": True,       # pause to approve names, then a sample chapter
    "export_epub": True,
    "literary_edit": True,       # chapter-level edit without looking at the source
    "final_check": True,         # compare the finished chapter with the source
    "chunk_words": 0,            # 0 = automatic (depends on the engine)
    "context_words": 0,          # 0 = automatic
    # Optional model name per stage; empty = the model of the active engine.
    "stage_models": {"analysis": "", "draft": "", "review": "", "edit": "", "check": ""},
    "recent_files": [],
    "window_geometry": "",
    "window_maximized": False,
    "local_settings": {
        "base_url": "http://localhost:1234/v1/chat/completions",
        "api_key": "",
        "model_name": "local-model",
        "timeout": 300,
        "max_retries": 2,
        "max_tokens": 12000,
    },
    "cloud_settings": {
        "provider": "gemini",
        "base_url": "",
        "model_name": DEFAULT_GEMINI_MODEL,
        "api_key": "",
        "max_retries": 2,
        "max_output_tokens": 0,
    },
}


class ConfigManager:
    """Loads, validates and saves the JSON configuration."""

    def __init__(self, config_path: str, secret_store=None):
        """``secret_store`` (see ``data.secret_store``) keeps the API keys out of the JSON file."""
        self.config_path = config_path
        self._secrets = secret_store
        self._stored: dict[str, str] = {}       # what the store is known to hold
        self._unreadable: set[str] = set()      # never overwrite what could not be read
        self._lock = threading.RLock()
        self.defaults = copy.deepcopy(DEFAULT_CONFIG)
        self.config = self.load()
        plain = {name: self.config[section]["api_key"] for name, section in _SECRETS.items()
                 if self.config[section]["api_key"]}
        self._load_secrets()
        if plain and self._secrets is not None:
            self.save()   # move keys written by an earlier version out of the file

    # ------------------------------------------------------------------
    def load(self) -> dict:
        base = copy.deepcopy(self.defaults)
        if not os.path.exists(self.config_path):
            return base
        try:
            with open(self.config_path, "r", encoding="utf-8") as handle:
                user_config = json.load(handle)
            if not isinstance(user_config, dict):
                return base
            merged = self._deep_merge(base, user_config)
            return self.validate(merged, save=False)
        except (OSError, ValueError):
            return base

    def _load_secrets(self) -> None:
        for name, section in _SECRETS.items() if self._secrets is not None else ():
            try:
                self._stored[name] = self._secrets.get(name)
            except Exception:  # noqa: BLE001 - e.g. a locked store
                self._unreadable.add(name)
                continue
            settings = self.config[section]
            settings["api_key"] = settings["api_key"] or self._stored[name]

    def _without_secrets(self, config: dict) -> dict:
        """The configuration for the file; a key stays in it only if the store fails."""
        if self._secrets is None:
            return config
        written = copy.deepcopy(config)
        for name, section in _SECRETS.items():
            value = config[section]["api_key"]
            if not value and name in self._unreadable:
                continue
            try:
                if self._stored.get(name) != value:
                    self._secrets.set(name, value)
                    self._stored[name] = value
                    self._unreadable.discard(name)
                written[section]["api_key"] = ""
            except Exception:  # noqa: BLE001
                pass
        return written

    def save(self, new_config: dict | None = None) -> bool:
        """Atomically write the configuration (UTF-8, never a half-written file)."""
        with self._lock:
            config = self.validate(copy.deepcopy(new_config if new_config is not None else self.config),
                                   save=False)
            directory = os.path.dirname(os.path.abspath(self.config_path))
            temporary = self.config_path + ".tmp"
            try:
                os.makedirs(directory, exist_ok=True)
                with open(temporary, "w", encoding="utf-8") as handle:
                    json.dump(self._without_secrets(config), handle, indent=4, ensure_ascii=False)
                    handle.flush()
                    os.fsync(handle.fileno())
                os.replace(temporary, self.config_path)
                self.config = config
                return True
            except OSError:
                try:
                    if os.path.exists(temporary):
                        os.remove(temporary)
                except OSError:
                    pass
                return False

    # ------------------------------------------------------------------
    def _deep_merge(self, base: dict, update: dict) -> dict:
        for key, value in update.items():
            if isinstance(value, dict) and isinstance(base.get(key), dict):
                base[key] = self._deep_merge(base[key], value)
            else:
                base[key] = value
        return base

    @staticmethod
    def _as_int(value, fallback: int, minimum: int = 0, maximum: int | None = None) -> int:
        try:
            number = int(str(value).strip())
        except (TypeError, ValueError):
            return fallback
        number = max(minimum, number)
        if maximum is not None:
            number = min(maximum, number)
        return number

    def validate(self, config: dict, save: bool = True) -> dict:
        """Clamp and repair values so a bad config can never crash the app."""
        config = self._deep_merge(copy.deepcopy(self.defaults), config if isinstance(config, dict) else {})

        if config.get("engine_mode") not in ENGINE_MODES:
            config["engine_mode"] = "local"
        if config.get("theme_mode") not in THEME_MODES:
            config["theme_mode"] = "dark"
        if config.get("source_lang") not in LANGUAGES:
            config["source_lang"] = "en"
        if config.get("target_lang") not in LANGUAGES:
            config["target_lang"] = "ar"
        if config["source_lang"] == config["target_lang"]:
            config["target_lang"] = "ar" if config["source_lang"] != "ar" else "en"

        try:
            config["ui_scale"] = min(1.35, max(0.85, float(config.get("ui_scale", 1.0))))
        except (TypeError, ValueError):
            config["ui_scale"] = 1.0

        for key in ("output_dir", "archive_dir", "translator_persona", "window_geometry"):
            value = config.get(key)
            config[key] = value.strip() if isinstance(value, str) else ""

        for key in ("open_when_done", "save_txt_copy", "window_maximized",
                    "approve_first", "export_epub", "literary_edit", "final_check"):
            config[key] = bool(config.get(key))

        for key, low, high in (("chunk_words", 150, 3000), ("context_words", 50, 2000)):
            number = self._as_int(config.get(key), 0, minimum=0, maximum=high)
            config[key] = max(low, number) if number else 0
        stages = config.get("stage_models")
        config["stage_models"] = {
            name: str(stages.get(name) or "").strip() if isinstance(stages, dict) else ""
            for name in DEFAULT_CONFIG["stage_models"]
        }

        recent = config.get("recent_files")
        if not isinstance(recent, list):
            recent = []
        config["recent_files"] = [path for path in recent if isinstance(path, str) and path][:8]

        local = config.get("local_settings")
        if not isinstance(local, dict):
            local = {}
        local.setdefault("base_url", DEFAULT_CONFIG["local_settings"]["base_url"])
        local["base_url"] = (local.get("base_url") or DEFAULT_CONFIG["local_settings"]["base_url"]).strip()
        local["api_key"] = local.get("api_key") or ""
        local["model_name"] = (local.get("model_name") or DEFAULT_CONFIG["local_settings"]["model_name"]).strip()
        local["timeout"] = self._as_int(local.get("timeout"), 300, minimum=5, maximum=3600)
        local["max_retries"] = self._as_int(local.get("max_retries"), 2, minimum=0, maximum=10)
        local["max_tokens"] = self._as_int(local.get("max_tokens"), 12000, minimum=0, maximum=200000)
        config["local_settings"] = local

        cloud = config.get("cloud_settings")
        if not isinstance(cloud, dict):
            cloud = {}
        cloud["provider"] = (cloud.get("provider") or "gemini").strip()
        cloud["base_url"] = (cloud.get("base_url") or "").strip()
        cloud["model_name"] = (cloud.get("model_name") or DEFAULT_GEMINI_MODEL).strip()
        if cloud["model_name"].startswith(_RETIRED_MODELS) and "/" not in cloud["model_name"]:
            cloud["model_name"] = DEFAULT_GEMINI_MODEL
        cloud["api_key"] = cloud.get("api_key") or ""
        cloud["max_retries"] = self._as_int(cloud.get("max_retries"), 2, minimum=0, maximum=10)
        cloud["max_output_tokens"] = self._as_int(cloud.get("max_output_tokens"), 0, minimum=0)
        config["cloud_settings"] = cloud

        if save:
            self.save(config)
        return config

    # ------------------------------------------------------------------
    def get(self, key: str, subkey: str | None = None):
        if subkey is not None:
            value = self.config.get(key)
            return value.get(subkey) if isinstance(value, dict) else None
        return self.config.get(key)

    def get_config(self) -> dict:
        """Return the live configuration dictionary."""
        return self.config

    def update(self, **values) -> bool:
        config = copy.deepcopy(self.config)
        config.update(values)
        return self.save(config)


__all__ = ["ConfigManager", "DEFAULT_CONFIG", "DEFAULT_GEMINI_MODEL", "LANGUAGES"]
