import pytest

from acme_exec_report import send
from acme_exec_report.cli import main
from acme_exec_report.send import SendError, deliver


@pytest.fixture
def msg():
    from email.message import EmailMessage

    m = EmailMessage()
    m["From"], m["To"], m["Subject"] = "a@example.test", "b@example.test", "hi"
    m.set_content("x")
    return m


def test_dry_run_is_default_and_writes_eml(msg, tmp_path, monkeypatch):
    monkeypatch.setattr(send.smtplib, "SMTP", lambda *a, **k: pytest.fail("SMTP used in dry run"))
    out = deliver(msg, out_dir=tmp_path)
    assert out.suffix == ".eml" and out.read_bytes().startswith(b"From:")


def test_real_send_needs_explicit_env_opt_in(msg, tmp_path):
    with pytest.raises(SendError, match="ACME_REPORT_SEND"):
        deliver(msg, out_dir=tmp_path, dry_run=False, env={})


def test_real_send_needs_host(msg, tmp_path):
    with pytest.raises(SendError, match="ACME_SMTP_HOST"):
        deliver(msg, out_dir=tmp_path, dry_run=False, env={"ACME_REPORT_SEND": "1"})


def test_real_send_uses_smtp_when_opted_in(msg, tmp_path, monkeypatch):
    calls = {}

    class FakeSMTP:
        def __init__(self, host, port, timeout=None):
            calls["host"] = (host, port)

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def starttls(self, context=None):
            calls["tls"] = True

        def login(self, u, p):
            calls["login"] = u

        def send_message(self, m):
            calls["sent"] = m["To"]

    monkeypatch.setattr(send.smtplib, "SMTP", FakeSMTP)
    env = {
        "ACME_REPORT_SEND": "1",
        "ACME_SMTP_HOST": "smtp.example.test",
        "ACME_SMTP_USER": "u",
        "ACME_SMTP_PASSWORD": "p",
    }
    deliver(msg, out_dir=tmp_path, dry_run=False, env=env)
    assert calls == {
        "host": ("smtp.example.test", 587),
        "tls": True,
        "login": "u",
        "sent": "b@example.test",
    }


def test_cli_defaults_to_dry_run(fixture_db, tmp_path, capsys):
    code = main(["--db", str(fixture_db), "--out", str(tmp_path)])
    assert code == 0
    assert list(tmp_path.rglob("*.eml"))
    assert "dry-run" in capsys.readouterr().out.lower()


def test_cli_send_without_opt_in_refuses(fixture_db, tmp_path, monkeypatch):
    monkeypatch.delenv("ACME_REPORT_SEND", raising=False)
    assert main(["--db", str(fixture_db), "--out", str(tmp_path), "--send"]) == 2
