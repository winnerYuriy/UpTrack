"""Запускає додаток як веб-сервер на 127.0.0.1:8550 (для знімків екрана в CI)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import flet as ft  # noqa: E402

import main  # noqa: E402

import os  # noqa: E402

ft.run(main.main, view=None, host="127.0.0.1", port=int(os.environ.get("PORT", "8550")))
