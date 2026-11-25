"""Runs the box daemon's sudo-scoped command-line tools (`/usr/local/bin/frappe-box-*`)."""

from __future__ import annotations

import subprocess

import frappe
from frappe import _


class BoxServiceUnavailable(frappe.ValidationError):
	"""A handled error, so Desk shows it inline instead of a server-error traceback dialog."""


def run(cli_path: str, *args: str) -> subprocess.CompletedProcess:
	try:
		return subprocess.run(["sudo", "-n", cli_path, *args], check=True, capture_output=True, text=True)
	except (subprocess.CalledProcessError, OSError):
		frappe.throw(_("Couldn't reach the box's service. Try again in a moment."), BoxServiceUnavailable)
