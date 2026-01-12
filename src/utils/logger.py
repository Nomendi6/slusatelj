"""
Logging sustav za Slusatelj
Centralizirano upravljanje logovima
"""

import logging
import sys
from pathlib import Path
from typing import Optional


def setup_logging(
    level: str = "INFO",
    log_file: Optional[str] = None,
    log_format: Optional[str] = None,
) -> logging.Logger:
    """
    Postavi logging sustav za aplikaciju

    Args:
        level: Razina logiranja (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_file: Putanja do log datoteke (None = samo konzola)
        log_format: Format log poruka

    Returns:
        Root logger konfiguriran za aplikaciju
    """
    if log_format is None:
        log_format = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"

    # Konvertiraj string level u logging konstante
    numeric_level = getattr(logging, level.upper(), logging.INFO)

    # Dohvati root logger za aplikaciju
    root_logger = logging.getLogger("slusatelj")
    root_logger.setLevel(numeric_level)

    # Ukloni postojece handlere
    root_logger.handlers.clear()

    # Kreiraj formatter
    formatter = logging.Formatter(log_format)

    # Konzolni handler (uvijek aktivan)
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(numeric_level)
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)

    # File handler (opcijski)
    if log_file:
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)

        file_handler = logging.FileHandler(log_path, encoding="utf-8")
        file_handler.setLevel(numeric_level)
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)
        root_logger.info(f"Logiranje u datoteku: {log_path}")

    return root_logger


def get_logger(name: str) -> logging.Logger:
    """
    Dohvati logger za specificni modul

    Args:
        name: Ime modula (obicno __name__)

    Returns:
        Logger instanca
    """
    return logging.getLogger(f"slusatelj.{name}")


class LoggerMixin:
    """
    Mixin klasa za jednostavno dodavanje loggera u klase

    Korištenje:
        class MyClass(LoggerMixin):
            def some_method(self):
                self.logger.info("Poruka")
    """

    @property
    def logger(self) -> logging.Logger:
        """Dohvati logger za ovu klasu"""
        if not hasattr(self, "_logger"):
            self._logger = get_logger(self.__class__.__name__)
        return self._logger
