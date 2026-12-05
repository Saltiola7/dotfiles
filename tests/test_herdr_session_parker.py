"""Regression tests for the manual Session Parker shortcuts."""

import importlib.util
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture
def parker(tmp_path, monkeypatch):
    source = Path(__file__).resolve().parents[1] / "herdr-plugins/session-parker/session_parker.py"
    spec = importlib.util.spec_from_file_location("session_parker", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setenv("HERDR_PLUGIN_STATE_DIR", str(tmp_path))
    return module


def test_marker_displays_full_name_id_and_resume_hint(parker, monkeypatch):
    commands = []

    def herdr(*args):
        if args[:2] == ("pane", "split"):
            return {"result": {"pane": {"pane_id": "marker"}}}
        assert args[:3] == ("pane", "wait-output", "marker")
        return {}

    monkeypatch.setattr(parker, "run_herdr", herdr)
    monkeypatch.setattr(parker, "run_herdr_text", lambda *args: commands.append(args))
    record = {"session_title": "Friday's code review", "session_id": "ses_sample",
              "cwd": "/work", "resume_command": "opencode --session ses_sample"}
    assert parker.create_marker("original", [record]) == "marker"
    rename, banner = commands
    assert rename == ("pane", "rename", "marker", "Parked · Friday's code review")
    assert banner[:3] == ("pane", "run", "marker")
    command = banner[3]
    assert command.startswith("clear;") and "\n" not in command
    output = subprocess.check_output(["sh", "-c", "clear() { :; }; " + command], text=True)
    assert output.splitlines() == ["Parked session", "  Friday's code review",
                                   "  Session ID: ses_sample", "  Ctrl+B, then u to resume"]


def test_second_park_keeps_the_original_record(parker, monkeypatch):
    records = [{"session_id": "ses_sample", "status": "parked"}]
    parker.save_registry(records)
    monkeypatch.setattr(parker, "get_context", lambda _: {"pane": {"label": "Parked · Example"}})
    parker.park_current_pane(SimpleNamespace(pane="marker"))
    assert parker.load_registry() == records


def test_resume_uses_parked_id_and_directory_even_after_repeated_parks(parker, monkeypatch):
    ctx = {"pane": {"pane_id": "marker", "label": "Parked · Example"},
           "tab": {"tab_id": "t1"}, "workspace": {"workspace_id": "w1"}}
    monkeypatch.setattr(parker, "get_context", lambda _: ctx)
    commands = []
    monkeypatch.setattr(parker, "run_herdr_text", lambda *args: commands.append(args))
    command = parker.resume_command("opencode", "ses_sample", "/work/example project")
    record = {"session_id": "ses_sample", "status": "parked", "last_known_tab_id": "t1",
              "last_known_pane_id": "old", "resume_command": command}
    parker.save_registry([record, {**record, "last_known_pane_id": "new"},
                          {**record, "session_id": "ses_previous", "status": "resumed",
                           "resume_command": "opencode --session ses_previous"}])
    args = SimpleNamespace(pane="marker", current=True, session_id=None, workspace=None, tab=None, dry_run=False)
    parker.resume_current(args)
    ctx["pane"]["agent"] = "opencode"
    parker.resume_current(args)
    assert commands == [("pane", "run", "marker", "cd '/work/example project' && opencode --session ses_sample"),
                        ("pane", "rename", "marker", "--clear")]
    assert all(item["status"] == "resumed" for item in parker.load_registry())
