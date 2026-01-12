"""
Whisper Engine modul za Slusatelj
Transkripcija govora korištenjem faster-whisper
"""

import time
from dataclasses import dataclass
from typing import Optional, Union

import numpy as np

from src.config import WhisperConfig
from src.utils.logger import LoggerMixin

try:
    from faster_whisper import WhisperModel
except ImportError:
    WhisperModel = None


@dataclass
class TranscriptionResult:
    """Rezultat transkripcije"""
    text: str
    language: str
    language_probability: float
    duration: float
    processing_time: float


class WhisperEngine(LoggerMixin):
    """
    Whisper engine za transkripciju govora

    Koristi faster-whisper za optimizirane performanse.
    Podrzava lazy loading modela i razlicite compute tipove.
    """

    AVAILABLE_MODELS = ["tiny", "base", "small", "medium", "large-v3"]
    SUPPORTED_LANGUAGES = ["hr", "en", "auto"]

    def __init__(self, config: Optional[WhisperConfig] = None):
        """
        Inicijaliziraj WhisperEngine

        Args:
            config: WhisperConfig objekt s postavkama
        """
        if WhisperModel is None:
            raise ImportError(
                "faster-whisper nije instaliran. "
                "Instaliraj ga s: pip install faster-whisper"
            )

        self.config = config or WhisperConfig()
        self._model: Optional[WhisperModel] = None
        self._model_loaded = False

        # Validiraj config
        self._validate_config()

    def _validate_config(self) -> None:
        """Validiraj konfiguraciju"""
        if self.config.model not in self.AVAILABLE_MODELS:
            self.logger.warning(
                f"Nepoznat model '{self.config.model}', "
                f"dostupni: {self.AVAILABLE_MODELS}"
            )

        if self.config.language not in self.SUPPORTED_LANGUAGES:
            self.logger.warning(
                f"Nepodrzani jezik '{self.config.language}', "
                f"koristi se 'auto'"
            )

    def _get_device(self) -> str:
        """
        Odredi uredaj za inferens

        Returns:
            'cuda' ako je GPU dostupan, inace 'cpu'
        """
        if self.config.device != "auto":
            return self.config.device

        # Pokusaj detektirati CUDA
        try:
            import torch
            if torch.cuda.is_available():
                self.logger.info("CUDA GPU detektiran, koristi se GPU akceleracija")
                return "cuda"
        except ImportError:
            pass

        self.logger.info("GPU nije dostupan, koristi se CPU")
        return "cpu"

    def _get_compute_type(self, device: str) -> str:
        """
        Odredi compute type na temelju uredaja

        Args:
            device: 'cuda' ili 'cpu'

        Returns:
            Odgovarajuci compute type
        """
        if self.config.compute_type != "float16":
            return self.config.compute_type

        # float16 radi samo na GPU-u
        if device == "cpu":
            self.logger.info("CPU ne podrzava float16, koristi se int8")
            return "int8"

        return "float16"

    def load_model(self) -> None:
        """
        Ucitaj Whisper model

        Model se ucitava lazy (tek kad je potreban).
        Prvi put moze potrajati jer se model downloada.
        """
        if self._model_loaded:
            return

        device = self._get_device()
        compute_type = self._get_compute_type(device)

        self.logger.info(
            f"Ucitavanje modela '{self.config.model}' "
            f"(device={device}, compute_type={compute_type})..."
        )

        start_time = time.time()

        try:
            self._model = WhisperModel(
                self.config.model,
                device=device,
                compute_type=compute_type,
            )
            self._model_loaded = True
            load_time = time.time() - start_time
            self.logger.info(f"Model ucitan za {load_time:.2f}s")
        except Exception as e:
            self.logger.error(f"Greska pri ucitavanju modela: {e}")
            raise

    def transcribe(
        self,
        audio: Union[np.ndarray, bytes, str],
        language: Optional[str] = None,
    ) -> TranscriptionResult:
        """
        Transkribiraj audio u tekst

        Args:
            audio: Audio podaci kao:
                - numpy array (float32, [-1, 1])
                - bytes (PCM 16-bit)
                - str (putanja do audio datoteke)
            language: Jezik za transkripciju (None = koristi config)

        Returns:
            TranscriptionResult s transkribiranim tekstom
        """
        # Osiguraj da je model ucitan
        if not self._model_loaded:
            self.load_model()

        # Odredi jezik
        lang = language or self.config.language
        if lang == "auto":
            lang = None  # faster-whisper ce detektirati

        # Konvertiraj bytes u numpy ako je potrebno
        if isinstance(audio, bytes):
            audio = np.frombuffer(audio, dtype=np.int16).astype(np.float32) / 32768.0

        self.logger.debug(f"Transkribiram audio (jezik={lang or 'auto'})...")
        start_time = time.time()

        try:
            segments, info = self._model.transcribe(
                audio,
                language=lang,
                beam_size=self.config.beam_size,
                temperature=self.config.temperature,
                vad_filter=True,  # Filtriraj tisinu
                vad_parameters=dict(
                    min_silence_duration_ms=500,
                    speech_pad_ms=400,
                ),
            )

            # Spoji sve segmente u jedan tekst
            text_parts = []
            for segment in segments:
                text_parts.append(segment.text.strip())

            full_text = " ".join(text_parts)
            processing_time = time.time() - start_time

            # Izracunaj trajanje audio-a
            if isinstance(audio, np.ndarray):
                duration = len(audio) / 16000  # Pretpostavljamo 16kHz
            else:
                duration = info.duration if hasattr(info, "duration") else 0

            result = TranscriptionResult(
                text=full_text,
                language=info.language or lang or "unknown",
                language_probability=info.language_probability or 0.0,
                duration=duration,
                processing_time=processing_time,
            )

            self.logger.info(
                f"Transkripcija zavrsena: {len(full_text)} znakova, "
                f"{processing_time:.2f}s obrada"
            )

            return result

        except Exception as e:
            self.logger.error(f"Greska pri transkripciji: {e}")
            raise

    def transcribe_file(self, file_path: str, language: Optional[str] = None) -> TranscriptionResult:
        """
        Transkribiraj audio datoteku

        Args:
            file_path: Putanja do audio datoteke (WAV, MP3, itd.)
            language: Jezik za transkripciju

        Returns:
            TranscriptionResult s transkribiranim tekstom
        """
        return self.transcribe(file_path, language)

    @property
    def is_loaded(self) -> bool:
        """Je li model ucitan"""
        return self._model_loaded

    def unload_model(self) -> None:
        """Oslobodi memoriju uklanjanjem modela"""
        if self._model:
            del self._model
            self._model = None
            self._model_loaded = False
            self.logger.info("Model uklonjen iz memorije")

            # Pokusaj ocistiti GPU memoriju
            try:
                import torch
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
            except ImportError:
                pass
