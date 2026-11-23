"""Proxies saved-WiFi-network management to the box daemon's local command
surface (`box-scripts/bin/frappe-box-wifi-networks`), reached via a narrowly
scoped sudoers rule since the daemon's config lives outside what the Frappe
worker's own OS user can write.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from frappe_box_app import box_cli

_CLI_PATH = "/usr/local/bin/frappe-box-wifi-networks"
_NET_PATH = Path("/sys/class/net")


def list_networks() -> list[str]:
	result = _run("list")
	return json.loads(result.stdout)


def connected_ssid() -> str | None:
	"""The network the box is on right now, from systemd-networkd (readable without sudo)."""
	for interface in sorted(path.parent.name for path in _NET_PATH.glob("*/wireless")):
		try:
			status = json.loads(_networkctl_status(interface))
			ssid = status.get("SSID")
		except (OSError, ValueError, AttributeError, subprocess.SubprocessError):
			continue
		if ssid:
			return ssid
	return None


def add_network(ssid: str, password: str) -> None:
	_run("add", ssid, password)


def remove_network(ssid: str) -> None:
	_run("remove", ssid)


def _networkctl_status(interface: str) -> str:
	return subprocess.run(
		["networkctl", "status", interface, "--json=short"],
		check=True,
		capture_output=True,
		text=True,
		timeout=3,
	).stdout


def _run(*args: str) -> subprocess.CompletedProcess:
	return box_cli.run(_CLI_PATH, *args)
