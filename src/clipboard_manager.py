"""
Clipboard Manager za Slusatelj
Cross-platform upravljanje clipboardom
"""

from typing import Optional

import pyperclip

from src.config import ClipboardConfig
from src.utils.logger import LoggerMixin


class ClipboardManager(LoggerMixin):
    """
    Upravljanje clipboardom

    Podrzava:
    - Kopiranje teksta u clipboard
    - Append na postojeci tekst
    - Cross-platform (Windows, Linux, macOS)
    """

    def __init__(self, config: Optional[ClipboardConfig] = None):
        """
        Inicijaliziraj ClipboardManager

        Args:
            config: ClipboardConfig objekt s postavkama
        """
        self.config = config or ClipboardConfig()

    def copy(self, text: str) -> bool:
        """
        Kopiraj tekst u clipboard

        Args:
            text: Tekst za kopiranje

        Returns:
            True ako je uspjesno, False inace
        """
        if not text:
            self.logger.warning("Prazan tekst, nista za kopirati")
            return False

        try:
            if self.config.append:
                # Append na postojeci tekst
                current = self.paste() or ""
                if current:
                    text = current + self.config.separator + text

            pyperclip.copy(text)
            self.logger.info(f"Tekst kopiran u clipboard ({len(text)} znakova)")
            return True

        except Exception as e:
            self.logger.error(f"Greska pri kopiranju u clipboard: {e}")
            return False

    def paste(self) -> Optional[str]:
        """
        Dohvati tekst iz clipboarda

        Returns:
            Tekst iz clipboarda ili None ako je prazan/greska
        """
        try:
            text = pyperclip.paste()
            return text if text else None
        except Exception as e:
            self.logger.error(f"Greska pri citanju clipboarda: {e}")
            return None

    def clear(self) -> bool:
        """
        Ocisti clipboard

        Returns:
            True ako je uspjesno, False inace
        """
        try:
            pyperclip.copy("")
            self.logger.debug("Clipboard obrisan")
            return True
        except Exception as e:
            self.logger.error(f"Greska pri brisanju clipboarda: {e}")
            return False

    def copy_if_enabled(self, text: str) -> bool:
        """
        Kopiraj tekst ako je auto_copy ukljucen

        Args:
            text: Tekst za kopiranje

        Returns:
            True ako je kopirano, False ako nije (ukljucujuci disabled)
        """
        if not self.config.auto_copy:
            self.logger.debug("Auto copy iskljucen, tekst nije kopiran")
            return False

        return self.copy(text)
