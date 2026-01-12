"""
Audio utility funkcije za Slusatelj
"""

import numpy as np
from typing import Tuple


def calculate_rms(audio: np.ndarray) -> float:
    """
    Izracunaj RMS (Root Mean Square) audio signala

    Args:
        audio: Audio podaci kao numpy array

    Returns:
        RMS vrijednost (0.0 - 1.0 za normalizirani audio)
    """
    return float(np.sqrt(np.mean(np.square(audio))))


def calculate_db(audio: np.ndarray, ref: float = 1.0) -> float:
    """
    Izracunaj razinu u decibelima

    Args:
        audio: Audio podaci kao numpy array
        ref: Referentna vrijednost (default 1.0)

    Returns:
        Razina u dB
    """
    rms = calculate_rms(audio)
    if rms < 1e-10:
        return -100.0
    return 20 * np.log10(rms / ref)


def normalize_audio(audio: np.ndarray) -> np.ndarray:
    """
    Normaliziraj audio na raspon [-1, 1]

    Args:
        audio: Audio podaci kao numpy array

    Returns:
        Normalizirani audio
    """
    max_val = np.max(np.abs(audio))
    if max_val < 1e-10:
        return audio
    return audio / max_val


def resample(audio: np.ndarray, original_sr: int, target_sr: int) -> np.ndarray:
    """
    Jednostavan resample audio signala (linearnom interpolacijom)

    Za kvalitetniji resample koristi librosa ili scipy.

    Args:
        audio: Audio podaci
        original_sr: Originalni sample rate
        target_sr: Ciljni sample rate

    Returns:
        Resampled audio
    """
    if original_sr == target_sr:
        return audio

    # Izracunaj omjer
    ratio = target_sr / original_sr
    new_length = int(len(audio) * ratio)

    # Linearna interpolacija
    indices = np.linspace(0, len(audio) - 1, new_length)
    return np.interp(indices, np.arange(len(audio)), audio).astype(audio.dtype)


def split_into_chunks(
    audio: np.ndarray,
    chunk_size: int,
    overlap: int = 0,
) -> list[np.ndarray]:
    """
    Podijeli audio u chunks

    Args:
        audio: Audio podaci
        chunk_size: Velicina chunka u uzorcima
        overlap: Preklapanje izmedu chunkova

    Returns:
        Lista chunkova
    """
    chunks = []
    step = chunk_size - overlap
    for i in range(0, len(audio) - chunk_size + 1, step):
        chunks.append(audio[i:i + chunk_size])

    # Dodaj zadnji chunk ako ima ostatka
    if len(audio) % step != 0:
        last_chunk = audio[-chunk_size:]
        if len(last_chunk) == chunk_size:
            chunks.append(last_chunk)

    return chunks


def detect_silence(
    audio: np.ndarray,
    threshold_db: float = -40.0,
    min_silence_duration: float = 0.5,
    sample_rate: int = 16000,
) -> list[Tuple[int, int]]:
    """
    Detektiraj periode tisine u audio signalu

    Args:
        audio: Audio podaci (normalizirani, float32)
        threshold_db: Prag u dB ispod kojeg se smatra tisinom
        min_silence_duration: Minimalno trajanje tisine u sekundama
        sample_rate: Sample rate

    Returns:
        Lista tuple-ova (start, end) indeksa perioda tisine
    """
    # Velicina prozora za analizu (100ms)
    window_size = int(0.1 * sample_rate)
    min_silence_samples = int(min_silence_duration * sample_rate)

    silence_regions = []
    current_silence_start = None

    for i in range(0, len(audio) - window_size, window_size // 2):
        window = audio[i:i + window_size]
        db = calculate_db(window)

        if db < threshold_db:
            if current_silence_start is None:
                current_silence_start = i
        else:
            if current_silence_start is not None:
                silence_duration = i - current_silence_start
                if silence_duration >= min_silence_samples:
                    silence_regions.append((current_silence_start, i))
                current_silence_start = None

    # Provjeri zadnji region
    if current_silence_start is not None:
        silence_duration = len(audio) - current_silence_start
        if silence_duration >= min_silence_samples:
            silence_regions.append((current_silence_start, len(audio)))

    return silence_regions
