"""
Hotkey Handler za Slusatelj
Globalni hotkey listener s podrškom za PTT i Toggle modove
"""

import threading
from enum import Enum
from typing import Callable, Optional, Set

from pynput import keyboard

from src.config import HotkeyConfig
from src.utils.logger import LoggerMixin


class HotkeyMode(Enum):
    """Nacini rada hotkeya"""
    PUSH_TO_TALK = "push_to_talk"
    TOGGLE = "toggle"


class HotkeyHandler(LoggerMixin):
    """
    Globalni hotkey handler

    Podrzava dva nacina rada:
    - Push-to-Talk (PTT): Drzi tipku za snimanje, pusti za zaustavljanje
    - Toggle: Pritisni za pocetak, pritisni opet za kraj
    """

    def __init__(self, config: Optional[HotkeyConfig] = None):
        """
        Inicijaliziraj HotkeyHandler

        Args:
            config: HotkeyConfig objekt s postavkama
        """
        self.config = config or HotkeyConfig()
        self._listener: Optional[keyboard.Listener] = None
        self._is_running = False
        self._is_recording = False

        # Callbacks
        self._on_recording_start: Optional[Callable[[], None]] = None
        self._on_recording_stop: Optional[Callable[[], None]] = None

        # Trenutno pritisnute tipke (normalizirane)
        self._pressed_modifiers: Set[keyboard.Key] = set()
        self._pressed_key: Optional[str] = None

        # Parsiraj hotkey kombinacije
        self._ptt_modifiers, self._ptt_key = self._parse_hotkey(self.config.key)
        self._toggle_modifiers, self._toggle_key = self._parse_hotkey(self.config.toggle_key)

        # Lock za thread-safe operacije
        self._lock = threading.Lock()

    def _parse_hotkey(self, hotkey_str: str) -> tuple[Set[keyboard.Key], str]:
        """
        Parsiraj string hotkey u modifikatore i tipku

        Args:
            hotkey_str: Hotkey string (npr. "ctrl+shift+r")

        Returns:
            Tuple (set modifikatora, tipka kao string)
        """
        modifiers = set()
        key = ""
        parts = hotkey_str.lower().replace(" ", "").split("+")

        modifier_map = {
            "ctrl": keyboard.Key.ctrl,
            "alt": keyboard.Key.alt,
            "shift": keyboard.Key.shift,
            "cmd": keyboard.Key.cmd,
            "win": keyboard.Key.cmd,
        }

        for part in parts:
            if part in modifier_map:
                modifiers.add(modifier_map[part])
            elif len(part) == 1:
                key = part
            else:
                self.logger.warning(f"Nepoznata tipka: {part}")

        self.logger.debug(f"Parsed hotkey '{hotkey_str}': modifiers={modifiers}, key='{key}'")
        return modifiers, key

    def _normalize_modifier(self, key) -> Optional[keyboard.Key]:
        """
        Normaliziraj modifier tipku (ctrl_l -> ctrl, itd.)

        Returns:
            Normalizirani modifier ili None ako nije modifier
        """
        normalize_map = {
            keyboard.Key.ctrl_l: keyboard.Key.ctrl,
            keyboard.Key.ctrl_r: keyboard.Key.ctrl,
            keyboard.Key.alt_l: keyboard.Key.alt,
            keyboard.Key.alt_r: keyboard.Key.alt,
            keyboard.Key.alt_gr: keyboard.Key.alt,
            keyboard.Key.shift_l: keyboard.Key.shift,
            keyboard.Key.shift_r: keyboard.Key.shift,
            keyboard.Key.cmd_l: keyboard.Key.cmd,
            keyboard.Key.cmd_r: keyboard.Key.cmd,
        }

        if key in normalize_map:
            return normalize_map[key]
        if key in [keyboard.Key.ctrl, keyboard.Key.alt, keyboard.Key.shift, keyboard.Key.cmd]:
            return key
        return None

    def _extract_char(self, key) -> Optional[str]:
        """
        Izvuci karakter iz tipke

        Rješava problem gdje Ctrl+R daje '\x12' umjesto 'r'
        """
        if isinstance(key, keyboard.KeyCode):
            if key.char:
                # Ctrl+slovo daje control character (1-26)
                # Pretvori nazad u slovo
                if len(key.char) == 1:
                    code = ord(key.char)
                    if 1 <= code <= 26:
                        # Control character -> slovo (a=1, b=2, ...)
                        return chr(code + ord('a') - 1)
                    else:
                        return key.char.lower()
            if key.vk:
                # Virtual key code za slova (65-90 = A-Z)
                if 65 <= key.vk <= 90:
                    return chr(key.vk).lower()
        return None

    def _check_hotkey(self, target_modifiers: Set[keyboard.Key], target_key: str) -> bool:
        """
        Provjeri je li hotkey kombinacija aktivna
        """
        # Provjeri modifikatore
        if self._pressed_modifiers != target_modifiers:
            return False

        # Provjeri tipku
        if self._pressed_key != target_key:
            return False

        return True

    def _on_press(self, key) -> None:
        """Callback za pritisak tipke"""
        with self._lock:
            # Provjeri je li modifier
            modifier = self._normalize_modifier(key)
            if modifier:
                self._pressed_modifiers.add(modifier)
            else:
                # Obična tipka
                char = self._extract_char(key)
                if char:
                    self._pressed_key = char

            self.logger.debug(
                f"Press: {key} -> modifiers={self._pressed_modifiers}, key='{self._pressed_key}'"
            )

            mode = HotkeyMode(self.config.mode)

            if mode == HotkeyMode.PUSH_TO_TALK:
                if not self._is_recording:
                    if self._check_hotkey(self._ptt_modifiers, self._ptt_key):
                        self._start_recording()

            elif mode == HotkeyMode.TOGGLE:
                if self._check_hotkey(self._toggle_modifiers, self._toggle_key):
                    if self._is_recording:
                        self._stop_recording()
                    else:
                        self._start_recording()

    def _on_release(self, key) -> None:
        """Callback za otpustanje tipke"""
        with self._lock:
            # Provjeri je li modifier
            modifier = self._normalize_modifier(key)
            if modifier:
                self._pressed_modifiers.discard(modifier)
            else:
                # Obična tipka
                char = self._extract_char(key)
                if char and self._pressed_key == char:
                    self._pressed_key = None

            self.logger.debug(
                f"Release: {key} -> modifiers={self._pressed_modifiers}, key='{self._pressed_key}'"
            )

            mode = HotkeyMode(self.config.mode)

            if mode == HotkeyMode.PUSH_TO_TALK:
                # PTT: Zaustavi kad se pusti bilo koja tipka iz kombinacije
                if self._is_recording:
                    # Ako više nemamo sve potrebne tipke, zaustavi
                    if not self._check_hotkey(self._ptt_modifiers, self._ptt_key):
                        self._stop_recording()

    def _start_recording(self) -> None:
        """Pokreni snimanje"""
        if self._is_recording:
            return

        self._is_recording = True
        self.logger.info("Snimanje pokrenuto (hotkey)")

        if self._on_recording_start:
            try:
                self._on_recording_start()
            except Exception as e:
                self.logger.error(f"Greska u on_recording_start callback-u: {e}")

    def _stop_recording(self) -> None:
        """Zaustavi snimanje"""
        if not self._is_recording:
            return

        self._is_recording = False
        self.logger.info("Snimanje zaustavljeno (hotkey)")

        if self._on_recording_stop:
            try:
                self._on_recording_stop()
            except Exception as e:
                self.logger.error(f"Greska u on_recording_stop callback-u: {e}")

    def set_callbacks(
        self,
        on_start: Optional[Callable[[], None]] = None,
        on_stop: Optional[Callable[[], None]] = None,
    ) -> None:
        """
        Postavi callback funkcije

        Args:
            on_start: Funkcija koja se poziva kad snimanje pocne
            on_stop: Funkcija koja se poziva kad snimanje zavrsi
        """
        self._on_recording_start = on_start
        self._on_recording_stop = on_stop

    def start(self) -> None:
        """Pokreni hotkey listener"""
        if self._is_running:
            self.logger.warning("Listener vec pokrenut")
            return

        self._listener = keyboard.Listener(
            on_press=self._on_press,
            on_release=self._on_release,
        )
        self._listener.start()
        self._is_running = True

        mode_name = "Push-to-Talk" if self.config.mode == "push_to_talk" else "Toggle"
        self.logger.info(f"Hotkey listener pokrenut (nacin: {mode_name}, tipka: {self.config.key})")

    def stop(self) -> None:
        """Zaustavi hotkey listener"""
        if not self._is_running:
            return

        if self._listener:
            self._listener.stop()
            self._listener = None

        self._is_running = False
        self._pressed_modifiers.clear()
        self._pressed_key = None
        self.logger.info("Hotkey listener zaustavljen")

    def set_mode(self, mode: str) -> None:
        """
        Promijeni nacin rada

        Args:
            mode: "push_to_talk" ili "toggle"
        """
        if mode not in ["push_to_talk", "toggle"]:
            self.logger.warning(f"Nepoznat nacin: {mode}")
            return

        self.config.mode = mode
        self.logger.info(f"Nacin rada promijenjen: {mode}")

    @property
    def is_running(self) -> bool:
        """Je li listener pokrenut"""
        return self._is_running

    @property
    def is_recording(self) -> bool:
        """Je li snimanje u tijeku"""
        return self._is_recording
