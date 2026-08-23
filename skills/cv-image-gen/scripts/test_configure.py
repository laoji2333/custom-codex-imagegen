#!/usr/bin/env python3
"""Offline tests for CV Image Gen configuration flow."""

from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
import sys
from types import ModuleType
import unittest
from unittest.mock import Mock, patch


SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

import configure  # noqa: E402


class ConfigureTests(unittest.TestCase):
    def test_gui_prompt_uses_hidden_local_dialog(self) -> None:
        secret = "DUMMY_SECRET_FOR_TEST"
        root = Mock()
        tkinter = ModuleType("tkinter")
        simpledialog = ModuleType("tkinter.simpledialog")
        tkinter.Tk = Mock(return_value=root)
        tkinter.TclError = RuntimeError
        tkinter.simpledialog = simpledialog
        simpledialog.askstring = Mock(return_value=secret)

        with patch.dict(sys.modules, {"tkinter": tkinter, "tkinter.simpledialog": simpledialog}):
            result = configure.prompt_api_key(True)

        self.assertEqual(result, secret)
        simpledialog.askstring.assert_called_once_with(
            "CV Image Gen 配置",
            "请输入 CVAPI API Key：",
            show="*",
            parent=root,
        )
        root.destroy.assert_called_once_with()

    def test_gui_value_is_saved_without_being_printed(self) -> None:
        secret = "DUMMY_SECRET_FOR_TEST"
        output = StringIO()
        with (
            patch.object(configure, "prompt_api_key", return_value=secret) as prompt,
            patch.object(configure, "write_configuration", return_value=Path("config.json")) as write,
            redirect_stdout(output),
        ):
            result = configure.main(["--gui"])

        self.assertEqual(result, 0)
        prompt.assert_called_once_with(True)
        write.assert_called_once_with(secret)
        self.assertNotIn(secret, output.getvalue())

    def test_cancel_does_not_write_configuration(self) -> None:
        output = StringIO()
        with (
            patch.object(configure, "prompt_api_key", return_value=None),
            patch.object(configure, "write_configuration") as write,
            redirect_stdout(output),
            redirect_stderr(output),
        ):
            result = configure.main(["--gui"])

        self.assertEqual(result, 1)
        write.assert_not_called()


if __name__ == "__main__":
    unittest.main()
