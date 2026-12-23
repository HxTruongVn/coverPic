"""Exercise the CLI functions without starting Tk or Photoshop."""
import ast
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from PIL import Image


class SilentTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "ảnh.png"
        self.request = self.path.with_suffix(".json")
        self.request.write_text(json.dumps({"options": {"save_path": str(self.path)}}))
        source = Path(__file__).with_name("pipeline_app.py").read_text(encoding="utf-8-sig")
        tree = ast.parse(source)
        tree.body = [n for n in tree.body if isinstance(n, ast.FunctionDef)
                     and n.name in {"run_silent_mode", "_parse_silent_args"}]
        self.dispatcher = Mock()
        scope = dict(globals(), Request=SimpleNamespace, DISPATCHER=self.dispatcher,
                     _SRGB_ICC_BYTES=None)
        exec(compile(tree, "pipeline_app.py", "exec"), scope)
        self.run_cli = scope["run_silent_mode"]

    def invoke(self, output):
        self.dispatcher.dispatch.return_value = SimpleNamespace(success=True, output=output)
        with patch.object(sys, "argv", ["app", "--silent", "--request=" + str(self.request)]):
            with self.assertRaises(SystemExit) as result:
                self.run_cli()
        return result.exception.code

    def test_missing(self):
        for output in (None, SimpleNamespace(image=None)):
            self.assertEqual(self.invoke(output), 1)
            self.assertFalse(self.path.exists())

    def test_replace_failure(self):
        self.path.write_bytes(b"original")
        with patch("os.replace", side_effect=OSError("locked")):
            self.assertEqual(self.invoke(SimpleNamespace(image=Image.new("RGB", (2, 2)))), 1)
        self.assertEqual(self.path.read_bytes(), b"original")
        self.assertEqual(len(list(self.path.parent.iterdir())), 2)

    def test_saved(self):
        self.assertEqual(self.invoke(SimpleNamespace(image=Image.new("RGB", (2, 2)))), 0)
        with Image.open(self.path) as image:
            image.verify()
