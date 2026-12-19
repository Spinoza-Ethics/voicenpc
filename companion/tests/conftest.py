import sys
from pathlib import Path

# Make the companion modules importable as top-level names, as main.py does.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
