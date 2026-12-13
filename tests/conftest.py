"""The scripts live inside the skills, so put their folders on the import path."""

import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
for folder in ROOT.glob("skills/*/scripts"):
    sys.path.insert(0, str(folder))
