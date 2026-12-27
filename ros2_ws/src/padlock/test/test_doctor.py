"""Environment diagnostics must fail closed without requiring ROS in offline CI."""

import importlib.util
from pathlib import Path
import subprocess

DOCTOR = Path(__file__).resolve().parents[4] / "scripts/doctor.py"
spec = importlib.util.spec_from_file_location("doctor", DOCTOR)
doctor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(doctor)


def test_offline_never_calls_sitl(monkeypatch, capsys):
    monkeypatch.setattr(doctor, "offline", lambda _: None)
    monkeypatch.setattr(
        doctor, "sitl", lambda _: (_ for _ in ()).throw(AssertionError())
    )
    assert doctor.main(["--offline"]) == 0
    assert "offline prerequisites: PASS" in capsys.readouterr().out


def test_missing_and_timeout(monkeypatch, capsys):
    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired(args[0], 15)

    monkeypatch.setattr(doctor.subprocess, "run", timeout)
    d = doctor.Diagnostics()
    assert not d.command("missing")[0]
    d.check("test", False, "missing", "fix")
    assert d.finish("SITL") == 1
    assert "fix" in capsys.readouterr().out


def test_revision_rejects_parent_checkout(monkeypatch, tmp_path, capsys):
    d = doctor.Diagnostics()
    monkeypatch.setattr(d, "command", lambda *args: (True, str(tmp_path)))
    d.revision("PX4", tmp_path / "nested", "expected")
    assert d.finish("SITL") == 1
    assert "no checkout" in capsys.readouterr().out
