"""Compatibility entry point for the tested selective-turn generator."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent/"src"))
from saarathi.signal_plan import split_turn
