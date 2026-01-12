"""
Config Manager za Slusatelj
Upravljanje konfiguracijom aplikacije s YAML datotekama
"""

import logging
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

import yaml

logger = logging.getLogger(__name__)


@dataclass
class AudioConfig:
    """Konfiguracija za audio capture"""
    device: Optional[int] = None
    sample_rate: int = 16000
    channels: int = 1
    chunk_size: int = 1024


@dataclass
class WhisperConfig:
    """Konfiguracija za Whisper engine"""
    model: str = "large-v3"
    language: str = "hr"
    device: str = "auto"
    compute_type: str = "float16"
    beam_size: int = 5
    temperature: float = 0.0


@dataclass
class HotkeyConfig:
    """Konfiguracija za hotkey handler"""
    mode: str = "push_to_talk"
    key: str = "ctrl+shift+r"
    toggle_key: str = "ctrl+shift+t"


@dataclass
class ClipboardConfig:
    """Konfiguracija za clipboard manager"""
    auto_copy: bool = True
    append: bool = False
    separator: str = "\n"


@dataclass
class UIConfig:
    """Konfiguracija za UI (system tray)"""
    show_tray: bool = True
    notifications: bool = True
    start_minimized: bool = False


@dataclass
class LoggingConfig:
    """Konfiguracija za logging"""
    level: str = "INFO"
    file: Optional[str] = None
    format: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"


@dataclass
class Config:
    """Glavna konfiguracija aplikacije"""
    audio: AudioConfig = field(default_factory=AudioConfig)
    whisper: WhisperConfig = field(default_factory=WhisperConfig)
    hotkey: HotkeyConfig = field(default_factory=HotkeyConfig)
    clipboard: ClipboardConfig = field(default_factory=ClipboardConfig)
    ui: UIConfig = field(default_factory=UIConfig)
    logging: LoggingConfig = field(default_factory=LoggingConfig)


def get_default_config_path() -> Path:
    """Dohvati putanju do default config datoteke"""
    return Path(__file__).parent.parent / "config" / "default_config.yaml"


def get_user_config_path() -> Path:
    """Dohvati putanju do user config datoteke"""
    if os.name == "nt":  # Windows
        config_dir = Path(os.environ.get("APPDATA", "")) / "slusatelj"
    else:  # Linux/Mac
        config_dir = Path.home() / ".config" / "slusatelj"

    config_dir.mkdir(parents=True, exist_ok=True)
    return config_dir / "config.yaml"


def _dict_to_config(data: dict[str, Any]) -> Config:
    """Pretvori dictionary u Config objekt"""
    config = Config()

    if "audio" in data:
        config.audio = AudioConfig(**data["audio"])

    if "whisper" in data:
        config.whisper = WhisperConfig(**data["whisper"])

    if "hotkey" in data:
        config.hotkey = HotkeyConfig(**data["hotkey"])

    if "clipboard" in data:
        config.clipboard = ClipboardConfig(**data["clipboard"])

    if "ui" in data:
        config.ui = UIConfig(**data["ui"])

    if "logging" in data:
        config.logging = LoggingConfig(**data["logging"])

    return config


def _merge_dicts(base: dict, override: dict) -> dict:
    """Rekurzivno spoji dva dictionary-a"""
    result = base.copy()
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _merge_dicts(result[key], value)
        else:
            result[key] = value
    return result


def load_config(config_path: Optional[Path] = None) -> Config:
    """
    Ucitaj konfiguraciju iz YAML datoteke

    Prioritet:
    1. Eksplicitno navedena putanja
    2. User config (~/.config/slusatelj/config.yaml ili %APPDATA%/slusatelj/config.yaml)
    3. Default config (config/default_config.yaml)

    Args:
        config_path: Opcijska putanja do config datoteke

    Returns:
        Config objekt s ucitanim postavkama
    """
    default_path = get_default_config_path()
    user_path = get_user_config_path()

    # Ucitaj default config
    default_data = {}
    if default_path.exists():
        try:
            with open(default_path, "r", encoding="utf-8") as f:
                default_data = yaml.safe_load(f) or {}
            logger.debug(f"Ucitan default config: {default_path}")
        except Exception as e:
            logger.warning(f"Greska pri ucitavanju default config-a: {e}")

    # Ucitaj user config ako postoji
    user_data = {}
    if user_path.exists():
        try:
            with open(user_path, "r", encoding="utf-8") as f:
                user_data = yaml.safe_load(f) or {}
            logger.debug(f"Ucitan user config: {user_path}")
        except Exception as e:
            logger.warning(f"Greska pri ucitavanju user config-a: {e}")

    # Ucitaj eksplicitni config ako je naveden
    explicit_data = {}
    if config_path and config_path.exists():
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                explicit_data = yaml.safe_load(f) or {}
            logger.debug(f"Ucitan eksplicitni config: {config_path}")
        except Exception as e:
            logger.warning(f"Greska pri ucitavanju eksplicitnog config-a: {e}")

    # Spoji sve config-e (prioritet: explicit > user > default)
    merged_data = _merge_dicts(default_data, user_data)
    merged_data = _merge_dicts(merged_data, explicit_data)

    return _dict_to_config(merged_data)


def save_config(config: Config, config_path: Optional[Path] = None) -> None:
    """
    Spremi konfiguraciju u YAML datoteku

    Args:
        config: Config objekt za spremanje
        config_path: Putanja do datoteke (default: user config)
    """
    if config_path is None:
        config_path = get_user_config_path()

    # Pretvori Config u dictionary
    data = {
        "audio": {
            "device": config.audio.device,
            "sample_rate": config.audio.sample_rate,
            "channels": config.audio.channels,
            "chunk_size": config.audio.chunk_size,
        },
        "whisper": {
            "model": config.whisper.model,
            "language": config.whisper.language,
            "device": config.whisper.device,
            "compute_type": config.whisper.compute_type,
            "beam_size": config.whisper.beam_size,
            "temperature": config.whisper.temperature,
        },
        "hotkey": {
            "mode": config.hotkey.mode,
            "key": config.hotkey.key,
            "toggle_key": config.hotkey.toggle_key,
        },
        "clipboard": {
            "auto_copy": config.clipboard.auto_copy,
            "append": config.clipboard.append,
            "separator": config.clipboard.separator,
        },
        "ui": {
            "show_tray": config.ui.show_tray,
            "notifications": config.ui.notifications,
            "start_minimized": config.ui.start_minimized,
        },
        "logging": {
            "level": config.logging.level,
            "file": config.logging.file,
            "format": config.logging.format,
        },
    }

    # Osiguraj da direktorij postoji
    config_path.parent.mkdir(parents=True, exist_ok=True)

    # Spremi YAML
    with open(config_path, "w", encoding="utf-8") as f:
        yaml.dump(data, f, default_flow_style=False, allow_unicode=True, sort_keys=False)

    logger.info(f"Konfiguracija spremljena: {config_path}")


# Singleton instanca konfiguracije
_config_instance: Optional[Config] = None


def get_config() -> Config:
    """Dohvati singleton instancu konfiguracije"""
    global _config_instance
    if _config_instance is None:
        _config_instance = load_config()
    return _config_instance


def reload_config() -> Config:
    """Ponovno ucitaj konfiguraciju"""
    global _config_instance
    _config_instance = load_config()
    return _config_instance
