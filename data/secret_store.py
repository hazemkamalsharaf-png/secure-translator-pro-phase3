"""API keys in the operating system's credential store.

On Windows that is the Credential Manager. When no store is available the
caller keeps the key in ``config.json``, as earlier versions did.
"""

from __future__ import annotations

from version import APP_SLUG


class SecretStoreError(RuntimeError):
    """The store exists but could not be used right now."""


class SecretStore:
    def __init__(self, service: str = APP_SLUG):
        import keyring
        from keyring.backends import fail

        if isinstance(keyring.get_keyring(), fail.Keyring):
            raise SecretStoreError("No credential store on this system.")
        self._keyring = keyring
        self._service = service

    def get(self, name: str) -> str:
        try:
            return self._keyring.get_password(self._service, name) or ""
        except Exception as exc:  # noqa: BLE001 - backends raise their own types
            raise SecretStoreError(str(exc)) from exc

    def set(self, name: str, value: str) -> None:
        """Store ``value``; an empty one removes the entry."""
        try:
            if value:
                self._keyring.set_password(self._service, name, value)
            elif self._keyring.get_password(self._service, name) is not None:
                self._keyring.delete_password(self._service, name)
        except Exception as exc:  # noqa: BLE001
            raise SecretStoreError(str(exc)) from exc


def open_store() -> SecretStore | None:
    try:
        return SecretStore()
    except Exception:  # noqa: BLE001 - keyring missing or no usable backend
        return None


__all__ = ["SecretStore", "SecretStoreError", "open_store"]
