#!/usr/bin/env python
"""
Slusatelj Launcher
Jednostavan nacin pokretanja aplikacije
"""

import sys
from pathlib import Path

# Dodaj src u path
sys.path.insert(0, str(Path(__file__).parent))

from src.main import main

if __name__ == "__main__":
    sys.exit(main())
