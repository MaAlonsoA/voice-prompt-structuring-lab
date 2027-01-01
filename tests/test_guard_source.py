"""Verifica que los diagnósticos del piloto ejecutan exactamente las funciones originales."""
from hashlib import sha256
import inspect
from pathlib import Path
import unittest

from src.eval import pilot_guard_metrics


class FrozenSource(unittest.TestCase):
    def test_exact_pilot_source(self):
        # Cuerpo de ambas funciones, revisión 6b445d1 del piloto.
        s = Path(inspect.getsourcefile(pilot_guard_metrics)).read_text(encoding="utf-8")
        part = s[s.index("def _deterministic_liec_and_per"):].rstrip() + "\n"
        self.assertEqual(sha256(part.encode()).hexdigest(),
                         "69d43f5799ae06c585e06a23c6a5f2f45603b5f98ccc5d002fddc066db14dbfb")
