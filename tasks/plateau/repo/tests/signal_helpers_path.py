"""The repo module is called `signal`, like a stdlib module: put the repo root
first on sys.path and drop a cached stdlib import."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT in sys.path:
    sys.path.remove(ROOT)
sys.path.insert(0, ROOT)
sys.modules.pop("signal", None)
