"""
System Tray Manager za Slusatelj
Upravljanje ikonom u system tray-u i notifikacijama
"""

import threading
from pathlib import Path
from typing import Callable, Optional

from PIL import Image, ImageDraw

from src.app import AppState
from src.config import UIConfig, HotkeyConfig, WhisperConfig
from src.utils.logger import LoggerMixin

try:
    import pystray
    from pystray import Icon, Menu, MenuItem
except ImportError:
    pystray = None


class TrayManager(LoggerMixin):
    """
    System tray manager

    Funkcionalnosti:
    - Ikona u system tray-u
    - Kontekstni meni s prikazom trenutnih postavki
    - Vizualna indikacija stanja (boja ikone)
    - Windows toast notifikacije
    """

    # Boje za razlicita stanja
    COLORS = {
        AppState.IDLE: "#4CAF50",       # Zelena
        AppState.RECORDING: "#F44336",  # Crvena
        AppState.TRANSCRIBING: "#FF9800",  # Narancasta
        AppState.ERROR: "#9E9E9E",      # Siva
    }

    def __init__(
        self,
        config: Optional[UIConfig] = None,
        hotkey_config: Optional[HotkeyConfig] = None,
        whisper_config: Optional[WhisperConfig] = None,
    ):
        """
        Inicijaliziraj TrayManager

        Args:
            config: UIConfig objekt s postavkama
            hotkey_config: HotkeyConfig za prikaz načina rada
            whisper_config: WhisperConfig za prikaz jezika
        """
        if pystray is None:
            raise ImportError(
                "pystray nije instaliran. "
                "Instaliraj ga s: pip install pystray"
            )

        self.config = config or UIConfig()
        self.hotkey_config = hotkey_config or HotkeyConfig()
        self.whisper_config = whisper_config or WhisperConfig()

        self._icon: Optional[Icon] = None
        self._state = AppState.IDLE
        self._is_running = False

        # Callbacks
        self._on_quit: Optional[Callable[[], None]] = None
        self._on_toggle_mode: Optional[Callable[[str], None]] = None
        self._on_change_language: Optional[Callable[[str], None]] = None

    def _create_icon_image(self, color: str, size: int = 64) -> Image.Image:
        """
        Kreiraj ikonu programski

        Args:
            color: Hex boja ikone
            size: Velicina ikone u pikselima

        Returns:
            PIL Image objekt
        """
        image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)

        margin = size // 8
        draw.ellipse(
            [margin, margin, size - margin, size - margin],
            fill=color,
            outline="#FFFFFF",
            width=2,
        )

        center = size // 2
        inner_radius = size // 6
        draw.ellipse(
            [
                center - inner_radius,
                center - inner_radius,
                center + inner_radius,
                center + inner_radius,
            ],
            fill="#FFFFFF",
        )

        return image

    def _get_icon_for_state(self, state: AppState) -> Image.Image:
        """Dohvati ikonu za dano stanje"""
        color = self.COLORS.get(state, self.COLORS[AppState.IDLE])
        return self._create_icon_image(color)

    def _get_language_label(self, lang: str) -> str:
        """Dohvati naziv jezika"""
        labels = {
            "hr": "Hrvatski",
            "en": "English",
            "auto": "Auto",
        }
        return labels.get(lang, lang)

    def _get_mode_label(self, mode: str) -> str:
        """Dohvati naziv načina rada"""
        labels = {
            "push_to_talk": "Push-to-Talk",
            "toggle": "Toggle",
        }
        return labels.get(mode, mode)

    def _get_hotkey_for_mode(self, mode: str) -> str:
        """Dohvati hotkey za način rada"""
        if mode == "push_to_talk":
            return self.hotkey_config.key.upper()
        else:
            return self.hotkey_config.toggle_key.upper()

    def _is_mode_selected(self, mode: str) -> bool:
        """Provjeri je li način rada odabran"""
        return self.hotkey_config.mode == mode

    def _is_language_selected(self, lang: str) -> bool:
        """Provjeri je li jezik odabran"""
        return self.whisper_config.language == lang

    def _create_menu(self) -> Menu:
        """Kreiraj kontekstni meni"""
        current_mode = self._get_mode_label(self.hotkey_config.mode)
        current_hotkey = self._get_hotkey_for_mode(self.hotkey_config.mode)
        current_lang = self._get_language_label(self.whisper_config.language)

        return Menu(
            MenuItem(
                f"Slusatelj - {current_lang}",
                None,
                enabled=False,
            ),
            MenuItem(
                f"Hotkey: {current_hotkey}",
                None,
                enabled=False,
            ),
            Menu.SEPARATOR,
            MenuItem(
                "Nacin rada",
                Menu(
                    MenuItem(
                        f"Push-to-Talk ({self.hotkey_config.key.upper()})",
                        lambda: self._change_mode("push_to_talk"),
                        checked=lambda item: self._is_mode_selected("push_to_talk"),
                        radio=True,
                    ),
                    MenuItem(
                        f"Toggle ({self.hotkey_config.toggle_key.upper()})",
                        lambda: self._change_mode("toggle"),
                        checked=lambda item: self._is_mode_selected("toggle"),
                        radio=True,
                    ),
                ),
            ),
            MenuItem(
                "Jezik",
                Menu(
                    MenuItem(
                        "Hrvatski",
                        lambda: self._change_language("hr"),
                        checked=lambda item: self._is_language_selected("hr"),
                        radio=True,
                    ),
                    MenuItem(
                        "English",
                        lambda: self._change_language("en"),
                        checked=lambda item: self._is_language_selected("en"),
                        radio=True,
                    ),
                    MenuItem(
                        "Auto",
                        lambda: self._change_language("auto"),
                        checked=lambda item: self._is_language_selected("auto"),
                        radio=True,
                    ),
                ),
            ),
            Menu.SEPARATOR,
            MenuItem(
                "Izlaz",
                self._quit,
            ),
        )

    def _update_menu(self) -> None:
        """Ažuriraj meni s novim postavkama"""
        if self._icon:
            self._icon.menu = self._create_menu()
            self._update_tooltip()

    def _update_tooltip(self) -> None:
        """Ažuriraj tooltip s trenutnim postavkama"""
        if not self._icon:
            return

        state_labels = {
            AppState.IDLE: "Spreman",
            AppState.RECORDING: "Snimanje...",
            AppState.TRANSCRIBING: "Transkribiram...",
            AppState.ERROR: "Greska",
        }

        mode = self._get_mode_label(self.hotkey_config.mode)
        hotkey = self._get_hotkey_for_mode(self.hotkey_config.mode)
        lang = self._get_language_label(self.whisper_config.language)
        state = state_labels.get(self._state, "")

        self._icon.title = f"Slusatelj - {state}\n{mode}: {hotkey}\nJezik: {lang}"

    def _change_mode(self, mode: str) -> None:
        """Promijeni nacin rada"""
        self.logger.info(f"Mijenjam nacin rada: {mode}")
        self.hotkey_config.mode = mode
        if self._on_toggle_mode:
            self._on_toggle_mode(mode)
        self._update_menu()

        # Notifikacija
        hotkey = self._get_hotkey_for_mode(mode)
        mode_label = self._get_mode_label(mode)
        self.show_notification("Nacin rada", f"{mode_label} ({hotkey})")

    def _change_language(self, language: str) -> None:
        """Promijeni jezik"""
        self.logger.info(f"Mijenjam jezik: {language}")
        self.whisper_config.language = language
        if self._on_change_language:
            self._on_change_language(language)
        self._update_menu()

        # Notifikacija
        lang_label = self._get_language_label(language)
        self.show_notification("Jezik", lang_label)

    def _quit(self) -> None:
        """Zatvori aplikaciju"""
        self.logger.info("Zatvaranje aplikacije...")
        if self._on_quit:
            self._on_quit()
        self.stop()

    def set_callbacks(
        self,
        on_quit: Optional[Callable[[], None]] = None,
        on_toggle_mode: Optional[Callable[[str], None]] = None,
        on_change_language: Optional[Callable[[str], None]] = None,
    ) -> None:
        """
        Postavi callback funkcije

        Args:
            on_quit: Callback za zatvaranje
            on_toggle_mode: Callback za promjenu nacina rada
            on_change_language: Callback za promjenu jezika
        """
        self._on_quit = on_quit
        self._on_toggle_mode = on_toggle_mode
        self._on_change_language = on_change_language

    def update_state(self, state: AppState) -> None:
        """
        Azuriraj stanje i ikonu

        Args:
            state: Novo stanje aplikacije
        """
        self._state = state

        if self._icon:
            self._icon.icon = self._get_icon_for_state(state)
            self._update_tooltip()

    def show_notification(
        self,
        title: str,
        message: str,
        timeout: int = 3000,
    ) -> None:
        """
        Prikazi notifikaciju

        Args:
            title: Naslov notifikacije
            message: Tekst notifikacije
            timeout: Trajanje u milisekundama
        """
        if not self.config.notifications:
            return

        if self._icon:
            try:
                self._icon.notify(message, title)
            except Exception as e:
                self.logger.warning(f"Notifikacija nije moguca: {e}")

    def start(self, blocking: bool = True) -> None:
        """
        Pokreni system tray ikonu

        Args:
            blocking: Ako True, blokira trenutni thread
        """
        if self._is_running:
            return

        if not self.config.show_tray:
            self.logger.info("System tray iskljucen u konfiguraciji")
            return

        # Kreiraj ikonu
        self._icon = Icon(
            name="Slusatelj",
            icon=self._get_icon_for_state(AppState.IDLE),
            menu=self._create_menu(),
        )
        self._update_tooltip()

        self._is_running = True
        self.logger.info("System tray pokrenut")

        if blocking:
            self._icon.run()
        else:
            thread = threading.Thread(target=self._icon.run, daemon=True)
            thread.start()

    def stop(self) -> None:
        """Zaustavi system tray"""
        if not self._is_running:
            return

        if self._icon:
            self._icon.stop()
            self._icon = None

        self._is_running = False
        self.logger.info("System tray zaustavljen")

    @property
    def is_running(self) -> bool:
        """Je li tray pokrenut"""
        return self._is_running
