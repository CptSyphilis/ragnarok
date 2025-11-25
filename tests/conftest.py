"""
Pytest configuration to ensure backend package is importable.
"""
import sys
from pathlib import Path

# Add the repository root to sys.path so tests can import backend.scr
repo_root = Path(__file__).resolve().parents[1]
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))
