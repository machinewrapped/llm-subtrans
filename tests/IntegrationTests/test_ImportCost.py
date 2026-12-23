import os
import subprocess
import sys

import PySubtrans
from PySubtrans.Helpers.TestCases import LoggedTestCase


class TestImportCost(LoggedTestCase):
    """Common imports must not pull in heavy modules, checked in a fresh interpreter."""

    def test_provider_imports_stay_light(self):
        """Registering providers must not pull heavy optional SDKs."""
        repo_root = os.path.dirname(os.path.dirname(os.path.abspath(PySubtrans.__file__)))
        script = (
            "import sys; "
            "from PySubtrans.Transcription.TranscriptionProvider import TranscriptionProvider; "
            "names = sorted(TranscriptionProvider.get_providers()); "
            "heavy = [m for m in ('torch', 'qwen_asr', 'google', 'google.genai') if m in sys.modules]; "
            "assert not heavy, heavy; "
            "print('light ok: ' + ','.join(names))"
        )
        result = subprocess.run([sys.executable, '-c', script], cwd=repo_root,
                                capture_output=True, text=True, timeout=180)

        self.assertLoggedEqual("light imports", 0, result.returncode,
                               input_value=(result.stderr or "")[-2000:])

    def test_display_names_avoid_heavy_babel_import(self):
        """Resolving display names must not import babel.dates/localtime/pytz.

        Also enforces that every shipped locale has an explicit endonym.
        A missing entry falls back to Babel and imports the heavy modules.
        """
        repo_root = os.path.dirname(os.path.dirname(os.path.abspath(PySubtrans.__file__)))
        script = (
            "import sys; "
            "from PySubtrans.Helpers.Localization import get_locale_display_items; "
            "items = get_locale_display_items(); "
            "heavy = [m for m in ('babel.dates', 'babel.localtime', 'pytz') if m in sys.modules]; "
            "assert not heavy, heavy; "
            "print(len(items))"
        )
        result = subprocess.run([sys.executable, '-c', script], cwd=repo_root,
                                capture_output=True, text=True, timeout=120)

        self.assertLoggedEqual("light locale imports", 0, result.returncode,
                               input_value=(result.stderr or "")[-2000:])
