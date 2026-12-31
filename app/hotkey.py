"""Global hotkey manager built on `pynput` running off the Qt main thread."""

from __future__ import annotations

from typing import Callable, Optional

from pynput import keyboard


class GlobalHotkeyManager:
    """Registers global hotkeys for fixed-region translate, re-select, and quick snip."""

    def __init__(
        self,
        hotkey_fixed: str,
        hotkey_reselect: str,
        hotkey_quick: str,
        on_fixed: Callable[[], None],
        on_reselect: Callable[[], None],
        on_quick: Callable[[], None],
    ) -> None:
        self.hotkey_fixed = hotkey_fixed
        self.hotkey_reselect = hotkey_reselect
        self.hotkey_quick = hotkey_quick
        self.on_fixed = on_fixed
        self.on_reselect = on_reselect
        self.on_quick = on_quick
        self._listener: Optional[keyboard.GlobalHotKeys] = None

    def start(self) -> None:
        self.stop()
        mapping = {
            self.hotkey_fixed: self.on_fixed,
            self.hotkey_reselect: self.on_reselect,
            self.hotkey_quick: self.on_quick,
        }
        self._listener = keyboard.GlobalHotKeys(mapping)
        self._listener.daemon = True
        self._listener.start()

    def update(
        self,
        hotkey_fixed: str,
        hotkey_reselect: str,
        hotkey_quick: str,
    ) -> None:
        self.hotkey_fixed = hotkey_fixed
        self.hotkey_reselect = hotkey_reselect
        self.hotkey_quick = hotkey_quick
        self.start()

    def stop(self) -> None:
        if self._listener is not None:
            try:
                self._listener.stop()
            except Exception:
                pass
            self._listener = None
