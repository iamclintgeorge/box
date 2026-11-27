from __future__ import annotations

import subprocess

import frappe
from frappe import _


class BoxServiceUnavailable(frappe.ValidationError):
	"""A ValidationError so Desk shows it inline instead of a traceback dialog."""


def run(cli_path: str, *args: str) -> subprocess.CompletedProcess:
	try:
		return subprocess.run(["sudo", "-n", cli_path, *args], check=True, capture_output=True, text=True)
	except (subprocess.CalledProcessError, OSError):
		frappe.throw(_("Couldn't reach the box's service. Try again in a moment."), BoxServiceUnavailable)
