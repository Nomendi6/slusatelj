"""
Slusatelj - Lokalna aplikacija za pretvaranje govora u tekst
Main entry point
"""

import argparse
import signal
import sys
import threading
from pathlib import Path
from typing import Optional

from src.app import AppState, SlusateljApp
from src.config import Config, load_config
from src.tray_manager import TrayManager
from src.utils.logger import setup_logging
from src.whisper_engine import TranscriptionResult


class SlusateljMain:
    """
    Glavna klasa aplikacije

    Integrira App kontroler s TrayManagerom i
    pruza graceful shutdown handling.
    """

    def __init__(self, config_path: Optional[Path] = None):
        """
        Inicijaliziraj aplikaciju

        Args:
            config_path: Opcijska putanja do config datoteke
        """
        # Ucitaj konfiguraciju
        self.config = load_config(config_path)

        # Postavi logging
        setup_logging(
            level=self.config.logging.level,
            log_file=self.config.logging.file,
            log_format=self.config.logging.format,
        )

        # Kreiraj komponente
        self.app = SlusateljApp(self.config)
        self.tray = TrayManager(
            config=self.config.ui,
            hotkey_config=self.config.hotkey,
            whisper_config=self.config.whisper,
        ) if self.config.ui.show_tray else None

        # Event za koordinaciju zatvaranja
        self._shutdown_event = threading.Event()

        # Postavi callbacks
        self._setup_callbacks()

    def _setup_callbacks(self) -> None:
        """Postavi callbacks za sve komponente"""
        # App callbacks
        self.app.set_callbacks(
            on_state_change=self._on_state_change,
            on_transcription=self._on_transcription,
            on_error=self._on_error,
        )

        # Tray callbacks
        if self.tray:
            self.tray.set_callbacks(
                on_quit=self._shutdown,
                on_toggle_mode=self.app.set_hotkey_mode,
                on_change_language=self.app.set_language,
            )

    def _on_state_change(self, state: AppState) -> None:
        """Callback za promjenu stanja"""
        if self.tray:
            self.tray.update_state(state)

    def _on_transcription(self, result: TranscriptionResult) -> None:
        """Callback za novu transkripciju"""
        if self.tray and self.config.ui.notifications:
            # Skrati tekst za notifikaciju
            preview = result.text[:50] + "..." if len(result.text) > 50 else result.text
            self.tray.show_notification(
                "Tekst kopiran",
                preview,
            )

    def _on_error(self, error: str) -> None:
        """Callback za greske"""
        if self.tray and self.config.ui.notifications:
            self.tray.show_notification(
                "Greska",
                error,
            )

    def _shutdown(self) -> None:
        """Graceful shutdown"""
        self._shutdown_event.set()

    def _setup_signal_handlers(self) -> None:
        """Postavi handlere za sistemske signale"""
        def signal_handler(signum, frame):
            print("\nZatvaranje...")
            self._shutdown()

        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)

    def run(self) -> int:
        """
        Pokreni aplikaciju

        Returns:
            Exit code (0 = uspjeh)
        """
        self._setup_signal_handlers()

        try:
            # Pokreni app
            self.app.start()

            # Pokreni tray (non-blocking)
            if self.tray:
                self.tray.start(blocking=False)

                # Prikazi pocetnu notifikaciju
                if self.config.ui.notifications:
                    self.tray.show_notification(
                        "Slusatelj pokrenut",
                        f"Pritisni {self.config.hotkey.key} za snimanje",
                    )

            # Cekaj shutdown signal
            print(f"Slusatelj pokrenut. Pritisni {self.config.hotkey.key} za snimanje.")
            print("Pritisni Ctrl+C za izlaz.")

            # Cekaj u beskonacnoj petlji dok ne dobijemo shutdown signal
            while not self._shutdown_event.wait(timeout=1.0):
                pass

            return 0

        except KeyboardInterrupt:
            print("\nPrekid...")
            return 0

        except Exception as e:
            print(f"Greska: {e}")
            return 1

        finally:
            # Cleanup
            self.app.stop()
            if self.tray:
                self.tray.stop()


def main() -> int:
    """
    CLI entry point

    Returns:
        Exit code
    """
    parser = argparse.ArgumentParser(
        description="Slusatelj - Lokalna aplikacija za pretvaranje govora u tekst",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Primjeri:
  slusatelj                    # Pokreni s default postavkama
  slusatelj -c config.yaml     # Koristi custom config
  slusatelj --language en      # Postavi engleski jezik
  slusatelj --model base       # Koristi manji model
  slusatelj --list-devices     # Prikazi dostupne mikrofone
        """,
    )

    parser.add_argument(
        "-c", "--config",
        type=Path,
        help="Putanja do config datoteke",
    )
    parser.add_argument(
        "-l", "--language",
        choices=["hr", "en", "auto"],
        help="Jezik za transkripciju",
    )
    parser.add_argument(
        "-m", "--model",
        choices=["tiny", "base", "small", "medium", "large-v3"],
        help="Whisper model",
    )
    parser.add_argument(
        "--mode",
        choices=["push_to_talk", "toggle"],
        help="Nacin rada hotkeya",
    )
    parser.add_argument(
        "--no-tray",
        action="store_true",
        help="Bez system tray ikone",
    )
    parser.add_argument(
        "--list-devices",
        action="store_true",
        help="Prikazi dostupne audio uredaje i izadi",
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Detaljni ispis (DEBUG)",
    )

    args = parser.parse_args()

    # List devices mode
    if args.list_devices:
        from src.audio_capture import AudioCapture
        setup_logging(level="INFO")
        with AudioCapture() as audio:
            devices = audio.list_devices()
            if devices:
                print("Dostupni mikrofoni:")
                for d in devices:
                    print(f"  [{d['index']}] {d['name']} ({d['channels']}ch, {d['sample_rate']}Hz)")
            else:
                print("Nema dostupnih mikrofona")
        return 0

    # Ucitaj config
    config = load_config(args.config)

    # Override s CLI argumentima
    if args.language:
        config.whisper.language = args.language
    if args.model:
        config.whisper.model = args.model
    if args.mode:
        config.hotkey.mode = args.mode
    if args.no_tray:
        config.ui.show_tray = False
    if args.verbose:
        config.logging.level = "DEBUG"

    # Pokreni aplikaciju
    app = SlusateljMain()
    app.config = config
    return app.run()


if __name__ == "__main__":
    sys.exit(main())
