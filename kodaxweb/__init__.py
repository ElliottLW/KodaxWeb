"""KodaxWeb: local web app for Kodak Smart Home cameras."""
from pathlib import Path

__version__ = "1.1.1"  # bump for every release to main, then tag it v<version>

# Your files (cameras.json, public.pem): git-ignored, kept out of the code.
DEFAULT_DATA_DIR = Path(__file__).resolve().parent.parent / "data"
