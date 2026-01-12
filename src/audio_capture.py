"""
Audio Capture modul za Slusatelj
Snimanje zvuka s mikrofona korištenjem PyAudio
"""

import io
import threading
import wave
from typing import Callable, Optional

import numpy as np
import pyaudio

from src.config import AudioConfig
from src.utils.logger import LoggerMixin


class AudioCapture(LoggerMixin):
    """
    Klasa za snimanje zvuka s mikrofona

    Podrzava:
    - Kontinuirano snimanje u buffer
    - Start/stop kontrolu
    - Detekciju dostupnih audio uredaja
    - Callback za nove audio podatke
    """

    FORMAT = pyaudio.paInt16
    DTYPE = np.int16

    def __init__(self, config: Optional[AudioConfig] = None):
        """
        Inicijaliziraj AudioCapture

        Args:
            config: AudioConfig objekt s postavkama
        """
        self.config = config or AudioConfig()
        self._pyaudio: Optional[pyaudio.PyAudio] = None
        self._stream: Optional[pyaudio.Stream] = None
        self._is_recording = False
        self._audio_buffer: list[bytes] = []
        self._lock = threading.Lock()
        self._callback: Optional[Callable[[bytes], None]] = None

    def _ensure_pyaudio(self) -> pyaudio.PyAudio:
        """Osiguraj da je PyAudio inicijaliziran"""
        if self._pyaudio is None:
            self._pyaudio = pyaudio.PyAudio()
        return self._pyaudio

    def list_devices(self) -> list[dict]:
        """
        Dohvati listu dostupnih audio input uredaja

        Returns:
            Lista dictionary-a s informacijama o uredajima
        """
        pa = self._ensure_pyaudio()
        devices = []

        for i in range(pa.get_device_count()):
            info = pa.get_device_info_by_index(i)
            # Samo input uredaji (mikrofoni)
            if info.get("maxInputChannels", 0) > 0:
                devices.append({
                    "index": i,
                    "name": info.get("name", "Unknown"),
                    "channels": info.get("maxInputChannels", 0),
                    "sample_rate": int(info.get("defaultSampleRate", 16000)),
                })

        return devices

    def get_default_device(self) -> Optional[int]:
        """
        Dohvati index default input uredaja

        Returns:
            Index uredaja ili None ako nije dostupan
        """
        try:
            pa = self._ensure_pyaudio()
            info = pa.get_default_input_device_info()
            return info.get("index")
        except Exception as e:
            self.logger.warning(f"Nije moguce dohvatiti default uredaj: {e}")
            return None

    def set_callback(self, callback: Optional[Callable[[bytes], None]]) -> None:
        """
        Postavi callback funkciju za nove audio podatke

        Args:
            callback: Funkcija koja prima bytes audio podataka
        """
        self._callback = callback

    def start_recording(self) -> None:
        """Pokreni snimanje"""
        if self._is_recording:
            self.logger.warning("Snimanje vec u tijeku")
            return

        pa = self._ensure_pyaudio()
        device_index = self.config.device

        # Ako nije naveden uredaj, koristi default
        if device_index is None:
            device_index = self.get_default_device()

        try:
            self._stream = pa.open(
                format=self.FORMAT,
                channels=self.config.channels,
                rate=self.config.sample_rate,
                input=True,
                input_device_index=device_index,
                frames_per_buffer=self.config.chunk_size,
                stream_callback=self._audio_callback,
            )
            self._is_recording = True
            self._audio_buffer.clear()
            self._stream.start_stream()
            self.logger.info("Snimanje pokrenuto")
        except Exception as e:
            self.logger.error(f"Greska pri pokretanju snimanja: {e}")
            raise

    def _audio_callback(
        self,
        in_data: bytes,
        frame_count: int,
        time_info: dict,
        status: int,
    ) -> tuple[None, int]:
        """PyAudio callback za primanje audio podataka"""
        if self._is_recording:
            with self._lock:
                self._audio_buffer.append(in_data)

            # Pozovi eksterni callback ako postoji
            if self._callback:
                try:
                    self._callback(in_data)
                except Exception as e:
                    self.logger.error(f"Greska u audio callback-u: {e}")

        return (None, pyaudio.paContinue)

    def stop_recording(self) -> bytes:
        """
        Zaustavi snimanje i vrati snimljene podatke

        Returns:
            Snimljeni audio kao bytes
        """
        if not self._is_recording:
            self.logger.warning("Snimanje nije u tijeku")
            return b""

        self._is_recording = False

        if self._stream:
            self._stream.stop_stream()
            self._stream.close()
            self._stream = None

        with self._lock:
            audio_data = b"".join(self._audio_buffer)
            self._audio_buffer.clear()

        self.logger.info(f"Snimanje zaustavljeno, {len(audio_data)} bajtova")
        return audio_data

    def get_audio_as_wav(self, audio_data: bytes) -> bytes:
        """
        Pretvori sirove audio podatke u WAV format

        Args:
            audio_data: Sirovi audio podaci (PCM)

        Returns:
            WAV datoteka kao bytes
        """
        wav_buffer = io.BytesIO()

        with wave.open(wav_buffer, "wb") as wav_file:
            wav_file.setnchannels(self.config.channels)
            wav_file.setsampwidth(2)  # 16-bit = 2 bytes
            wav_file.setframerate(self.config.sample_rate)
            wav_file.writeframes(audio_data)

        return wav_buffer.getvalue()

    def get_audio_as_numpy(self, audio_data: bytes) -> np.ndarray:
        """
        Pretvori sirove audio podatke u numpy array

        Args:
            audio_data: Sirovi audio podaci (PCM)

        Returns:
            Numpy array s audio podacima (float32, normalizirano)
        """
        # Pretvori bytes u numpy array
        audio_np = np.frombuffer(audio_data, dtype=self.DTYPE)

        # Normaliziraj u raspon [-1, 1]
        audio_float = audio_np.astype(np.float32) / 32768.0

        return audio_float

    @property
    def is_recording(self) -> bool:
        """Je li snimanje u tijeku"""
        return self._is_recording

    def close(self) -> None:
        """Zatvori resurse"""
        if self._stream:
            self._stream.stop_stream()
            self._stream.close()
            self._stream = None

        if self._pyaudio:
            self._pyaudio.terminate()
            self._pyaudio = None

        self.logger.debug("AudioCapture zatvoren")

    def __enter__(self):
        """Context manager ulaz"""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager izlaz"""
        self.close()
        return False
