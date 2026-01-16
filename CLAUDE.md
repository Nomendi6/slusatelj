# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Slusatelj is a local (offline) speech-to-text application for Windows (primary) and Linux (secondary). It uses OpenAI Whisper via faster-whisper to transcribe Croatian and English speech from microphone input, automatically copying the result to clipboard.

## Commands

### Setup
```bash
python -m venv venv
venv\Scripts\activate      # Windows
source venv/bin/activate   # Linux
pip install -r requirements.txt
pip install -e ".[dev]"    # For development with pytest, black, mypy
```

### Run Application
```bash
python run.py                    # Default settings
python run.py --language en      # English transcription
python run.py --model base       # Smaller/faster model
python run.py --mode toggle      # Toggle mode instead of push-to-talk
python run.py --list-devices     # List available microphones
python run.py -v                 # Verbose logging (DEBUG)
python run.py -c config.yaml     # Custom config file
```

### Development
```bash
pytest                           # Run all tests
pytest tests/test_foo.py         # Run single test file
pytest -k "test_name"            # Run specific test
black src tests                  # Format code
isort src tests                  # Sort imports
mypy src                         # Type checking
```

## Architecture

The application follows a modular architecture with a central `SlusateljApp` controller coordinating all components:

```
SlusateljMain (main.py)
    └── SlusateljApp (app.py) - Central controller with AppState enum (IDLE/RECORDING/TRANSCRIBING/ERROR)
            ├── AudioCapture - PyAudio microphone recording with buffer management
            ├── WhisperEngine - faster-whisper wrapper with lazy model loading, VAD integration
            ├── ClipboardManager - pyperclip wrapper for cross-platform clipboard
            ├── HotkeyHandler - pynput global hotkey listener (push-to-talk or toggle mode)
            └── TrayManager - pystray system tray with state visualization
```

### Key Design Patterns
- **Callbacks**: Components communicate via callbacks (on_state_change, on_transcription, on_error)
- **Lazy loading**: Whisper model loads on first use (~30s for large-v3)
- **Background processing**: Transcription runs in daemon threads
- **Context managers**: AudioCapture and SlusateljApp support `with` statement
- **Singleton config**: `get_config()` returns shared Config instance

### Configuration
Default config at `config/default_config.yaml`. User overrides via `-c` flag or `~/.slusatelj/config.yaml`.

Key config sections: `audio`, `whisper`, `hotkey`, `clipboard`, `ui`, `logging`

## Language Notes

- Code comments and logging are in Croatian
- API names and variable names are in English
- Default transcription language is Croatian (`hr`), configurable to English (`en`) or auto-detect

## Hardware Requirements

- **Minimum**: 4GB RAM, CPU with AVX support (for base model)
- **Recommended**: 8GB+ RAM, NVIDIA GPU with 6GB+ VRAM (for large-v3 model)
- Model auto-downloads on first run (~3GB for large-v3)
