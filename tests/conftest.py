"""The package is installed (pip install -e .), so it is imported as
ovos_skill_language_teacher."""
import atexit
import os
import shutil
import sys
import tempfile
from pathlib import Path

# the tests import their helpers from here (pytest runs in importlib mode)
sys.path.insert(0, str(Path(__file__).resolve().parent))

# keep the tests' learners, lists and settings out of the user's folders
_TMP = tempfile.mkdtemp(prefix="language-teacher-tests-")
atexit.register(shutil.rmtree, _TMP, ignore_errors=True)       # and leave nothing behind
os.environ["XDG_CONFIG_HOME"] = os.path.join(_TMP, "config")
os.environ["XDG_DATA_HOME"] = os.path.join(_TMP, "data")
