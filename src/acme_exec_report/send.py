"""Delivery. Dry-run is the default: the message is written to out/ as .eml and nothing is
sent. A real send needs both dry_run=False (CLI: --send) and ACME_REPORT_SEND=1 in the
environment, plus ACME_SMTP_HOST (and optionally user, password, port). No credential is
ever stored in the repo."""

from __future__ import annotations

import os
import smtplib
import ssl
from collections.abc import Mapping
from email.message import EmailMessage
from pathlib import Path


class SendError(RuntimeError):
    pass


def deliver(
    msg: EmailMessage, *, out_dir: Path, dry_run: bool = True, env: Mapping[str, str] | None = None
) -> Path | None:
    """Return the .eml path in dry-run; None after a real send."""
    if dry_run:
        out_dir.mkdir(parents=True, exist_ok=True)
        stem = "weekly-report"
        path = out_dir / f"{stem}.eml"
        path.write_bytes(bytes(msg))
        return path
    env = os.environ if env is None else env
    if env.get("ACME_REPORT_SEND") != "1":
        raise SendError("real send is opt-in: set ACME_REPORT_SEND=1 (and ACME_SMTP_HOST)")
    host = env.get("ACME_SMTP_HOST")
    if not host:
        raise SendError("ACME_SMTP_HOST is not set")
    port = int(env.get("ACME_SMTP_PORT", "587"))
    with smtplib.SMTP(host, port, timeout=30) as smtp:
        smtp.starttls(context=ssl.create_default_context())
        user = env.get("ACME_SMTP_USER")
        if user:
            smtp.login(user, env.get("ACME_SMTP_PASSWORD", ""))
        smtp.send_message(msg)
    return None
