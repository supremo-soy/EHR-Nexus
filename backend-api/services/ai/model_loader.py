"""Compatibility import; clinical implementation lives in clinical_core."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from clinical_core.model_loader import *
