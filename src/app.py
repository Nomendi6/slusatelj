"""
App Controller za Slusatelj
Glavni kontroler koji koordinira sve module
"""

import threading
from enum import Enum
from typing import Callable, Optional

from src.audio_capture import AudioCapture
from src.clipboard_manager import ClipboardManager
from src.config import Config, get_config
from src.hotkey_handler import HotkeyHandler
from src.utils.logger import LoggerMixin, setup_logging
from src.whisper_engine import TranscriptionResult, WhisperEngine


class AppState(Enum):
    """Stanja aplikacije"""
    IDLE = "idle"
    RECORDING = "recording"
    TRANSCRIBING = "transcribing"
    ERROR = "error"


class SlusateljApp(LoggerMixin):
    """
    Glavni kontroler aplikacije Slusatelj

    Koordinira:
    - Audio snimanje
    - Transkripciju s Whisperom
    - Kopiranje u clipboard
    - Hotkey handling
    - UI notifikacije
    """

    def __init__(self, config: Optional[Config] = None):
        """
        Inicijaliziraj aplikaciju

        Args:
            config: Config objekt (None = ucitaj default)
        """
        self.config = config or get_config()

        # Postavi logging
        setup_logging(
            level=self.config.logging.level,
            log_file=self.config.logging.file,
            log_format=self.config.logging.format,
        )

        # Stanje aplikacije
        self._state = AppState.IDLE
        self._lock = threading.Lock()

        # Callbacks za UI
        self._on_state_change: Optional[Callable[[AppState], None]] = None
        self._on_transcription: Optional[Callable[[TranscriptionResult], None]] = None
        self._on_error: Optional[Callable[[str], None]] = None

        # Inicijaliziraj module
        self._audio = AudioCapture(self.config.audio)
        self._whisper = WhisperEngine(self.config.whisper)
        self._clipboard = ClipboardManager(self.config.clipboard)
        self._hotkey = HotkeyHandler(self.config.hotkey)

        # Postavi hotkey callbacks
        self._hotkey.set_callbacks(
            on_start=self._on_recording_start,
            on_stop=self._on_recording_stop,
        )

        self.logger.info("Slusatelj aplikacija inicijalizirana")

    def _set_state(self, state: AppState) -> None:
        """Promijeni stanje aplikacije"""
        with self._lock:
            old_state = self._state
            self._state = state

        if old_state != state:
            self.logger.debug(f"Stanje: {old_state.value} -> {state.value}")
            if self._on_state_change:
                try:
                    self._on_state_change(state)
                except Exception as e:
                    self.logger.error(f"Greska u state callback-u: {e}")

    def _on_recording_start(self) -> None:
        """Callback kad hotkey pokrene snimanje"""
        if self._state != AppState.IDLE:
            self.logger.warning(f"Ne mogu poceti snimanje u stanju {self._state.value}")
            return

        try:
            self._set_state(AppState.RECORDING)
            self._audio.start_recording()
        except Exception as e:
            self.logger.error(f"Greska pri pokretanju snimanja: {e}")
            self._set_state(AppState.ERROR)
            if self._on_error:
                self._on_error(str(e))

    def _on_recording_stop(self) -> None:
        """Callback kad hotkey zaustavi snimanje"""
        if self._state != AppState.RECORDING:
            return

        try:
            # Zaustavi snimanje i dohvati audio
            audio_data = self._audio.stop_recording()

            if not audio_data or len(audio_data) < 1000:  # ~30ms minimum
                self.logger.warning("Prekratko snimanje, preskacemo transkripciju")
                self._set_state(AppState.IDLE)
                return

            # Pokreni transkripciju u pozadini
            self._set_state(AppState.TRANSCRIBING)
            thread = threading.Thread(
                target=self._transcribe_audio,
                args=(audio_data,),
                daemon=True,
            )
            thread.start()

        except Exception as e:
            self.logger.error(f"Greska pri zaustavljanju snimanja: {e}")
            self._set_state(AppState.ERROR)
            if self._on_error:
                self._on_error(str(e))

    def _transcribe_audio(self, audio_data: bytes) -> None:
        """Transkribiraj audio u pozadinskom threadu"""
        try:
            # Transkribiraj
            result = self._whisper.transcribe(audio_data)

            if result.text:
                # Kopiraj u clipboard
                self._clipboard.copy_if_enabled(result.text)

                # Pozovi callback
                if self._on_transcription:
                    self._on_transcription(result)

                self.logger.info(f"Transkripcija: '{result.text[:50]}...'")
            else:
                self.logger.warning("Prazna transkripcija")

        except Exception as e:
            self.logger.error(f"Greska pri transkripciji: {e}")
            if self._on_error:
                self._on_error(str(e))

        finally:
            self._set_state(AppState.IDLE)

    def set_callbacks(
        self,
        on_state_change: Optional[Callable[[AppState], None]] = None,
        on_transcription: Optional[Callable[[TranscriptionResult], None]] = None,
        on_error: Optional[Callable[[str], None]] = None,
    ) -> None:
        """
        Postavi callback funkcije za UI

        Args:
            on_state_change: Callback za promjenu stanja
            on_transcription: Callback za novu transkripciju
            on_error: Callback za greske
        """
        self._on_state_change = on_state_change
        self._on_transcription = on_transcription
        self._on_error = on_error

    def preload_model(self) -> None:
        """Ucitaj Whisper model unaprijed"""
        self.logger.info("Ucitavam Whisper model...")
        self._whisper.load_model()
        self.logger.info("Model spreman")

    def start(self) -> None:
        """Pokreni aplikaciju"""
        self.logger.info("Pokrecem Slusatelj...")

        # Ucitaj model ako nije vec ucitan
        if not self._whisper.is_loaded:
            self.preload_model()

        # Pokreni hotkey listener
        self._hotkey.start()

        self.logger.info(
            f"Slusatelj pokrenut. "
            f"Pritisni {self.config.hotkey.key} za snimanje."
        )

    def stop(self) -> None:
        """Zaustavi aplikaciju"""
        self.logger.info("Zaustavljam Slusatelj...")

        # Zaustavi hotkey listener
        self._hotkey.stop()

        # Zaustavi snimanje ako je u tijeku
        if self._state == AppState.RECORDING:
            self._audio.stop_recording()

        # Zatvori audio resurse
        self._audio.close()

        self._set_state(AppState.IDLE)
        self.logger.info("Slusatelj zaustavljen")

    def set_language(self, language: str) -> None:
        """
        Promijeni jezik transkripcije

        Args:
            language: "hr", "en", ili "auto"
        """
        self.config.whisper.language = language
        self._whisper.config.language = language
        self.logger.info(f"Jezik promijenjen: {language}")

    def set_hotkey_mode(self, mode: str) -> None:
        """
        Promijeni nacin rada hotkeya

        Args:
            mode: "push_to_talk" ili "toggle"
        """
        self._hotkey.set_mode(mode)

    def list_audio_devices(self) -> list[dict]:
        """Dohvati listu dostupnih mikrofona"""
        return self._audio.list_devices()

    @property
    def state(self) -> AppState:
        """Trenutno stanje aplikacije"""
        return self._state

    @property
    def is_recording(self) -> bool:
        """Je li snimanje u tijeku"""
        return self._state == AppState.RECORDING

    def __enter__(self):
        """Context manager ulaz"""
        self.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager izlaz"""
        self.stop()
        return False
