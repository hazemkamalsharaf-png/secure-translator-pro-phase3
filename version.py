"""Single source of truth for the application identity and version.

Both the UI and the build scripts import from here, so the version shown in
the app always matches the tag of a published release.
"""

APP_NAME = "Secure Translator Pro"
APP_SHORT_NAME = "SecureTranslator"
APP_SLUG = "SecureTranslatorPro"
APP_VERSION = "3.0.0"
APP_VERSION_TAG = f"v{APP_VERSION}"

REPO_OWNER = "hazemkamalsharaf-png"
REPO_NAME = "secure-translator-pro-phase3"
REPO_URL = f"https://github.com/{REPO_OWNER}/{REPO_NAME}"
RELEASES_URL = f"{REPO_URL}/releases"
ISSUES_URL = f"{REPO_URL}/issues"

APP_DESCRIPTION = "Private, AI-powered literary translation for Arabic and English."
APP_AUTHOR = "Hazem Kamal Sharaf"

__all__ = [
    "APP_NAME",
    "APP_SHORT_NAME",
    "APP_SLUG",
    "APP_VERSION",
    "APP_VERSION_TAG",
    "REPO_OWNER",
    "REPO_NAME",
    "REPO_URL",
    "RELEASES_URL",
    "ISSUES_URL",
    "APP_DESCRIPTION",
    "APP_AUTHOR",
]
