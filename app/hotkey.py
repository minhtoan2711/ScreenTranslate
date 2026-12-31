"""Global hotkey manager built on `pynput` running off the Qt main thread."""

from __future__ import annotations

from typing import Callable, Optional

from pynput import keyboard


class GlobalHotkeyManager:
    """Registers global hotkeys for snipping, quick game translation, and EN<->VI swap."""

    def __init__(
        self,
        hotkey_snip: str,
        hotkey_quick_translate: str,
        hotkey_swap: str,
        on_snip: Callable[[], None],
        on_quick_translate: Callable[[], None],
        on_swap: Callable[[], None],
    ) -> None:
        self.hotkey_snip = hotkey_snip
        self.hotkey_quick_translate = hotkey_quick_translate
        self.hotkey_swap = hotkey_swap
        self.on_snip = on_snip
        self.on_quick_translate = on_quick_translate
        self.on_swap = on_swap
        self._listener: Optional[keyboard.GlobalHotKeys] = None

    def start(self) -> None:
        self.stop()
        mapping = {
            self.hotkey_snip: self.on_snip,
            self.hotkey_quick_translate: self.on_quick_translate,
            self.hotkey_swap: self.on_swap,
        }
        self._listener = keyboard.GlobalHotKeys(mapping)
        self._listener.daemon = True
        self._listener.start()

    def update(
        self,
        hotkey_snip: str,
        hotkey_quick_translate: str,
        hotkey_swap: str,
    ) -> None:
        self.hotkey_snip = hotkey_snip
        self.hotkey_quick_translate = hotkey_quick_translate
        self.hotkey_swap = hotkey_swap
        self.start()

    def stop(self) -> None:
        if self._listener is not None:
            try:
                self._listener.stop()
            except Exception:
                pass
            self._listener = None
