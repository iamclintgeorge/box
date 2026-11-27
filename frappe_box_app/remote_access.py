"""Orchestrates Remote Access (Phase 14): registers the box's WireGuard
public key with the relay once (caching the answer in `Frappe Box
Settings`), then proxies enable/disable/status to the box daemon's local
command surface (`bin/frappe-box-remote-access`), the same narrowly-scoped
sudoers pattern `wifi_networks.py` uses.
"""

from __future__ import annotations

import json
import re
import subprocess

import frappe

from frappe_box_app import box_cli, relay_client

_CLI_PATH = "/usr/local/bin/frappe-box-remote-access"
_HOSTNAME_RE = re.compile(
	r"^[a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?(\.[a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)+$"
)
_REGISTRATION_FIELDS = {
	"subdomain": "relay_subdomain",
	"address": "relay_tunnel_address",
	"relay_address": "relay_address",
	"relay_public_key": "relay_public_key",
	"endpoint": "relay_endpoint",
}


def enable() -> dict:
	registration = _relay_registration()
	_run(
		"enable",
		registration["address"],
		registration["relay_address"],
		registration["relay_public_key"],
		registration["endpoint"],
	)
	return status()


def disable() -> None:
	_run("disable")


def status() -> dict:
	tunnel = json.loads(_run("status").stdout)
	settings = frappe.get_single("Frappe Box Settings")
	return {
		"enabled": tunnel["enabled"],
		"subdomain": settings.relay_subdomain if tunnel["enabled"] else None,
		"custom_domain": settings.custom_domain,
		"custom_domain_status": settings.custom_domain_status or "none",
	}


def set_custom_domain(domain: str | None) -> dict:
	if domain and not _HOSTNAME_RE.match(domain):
		frappe.throw(f"'{domain}' doesn't look like a valid domain name.")
	if domain:
		result = relay_client.set_custom_domain(_relay_registration()["token"], domain)
	else:
		result = _clear_custom_domain_on_relay()
	frappe.db.set_single_value("Frappe Box Settings", "custom_domain", domain or "")
	frappe.db.set_single_value("Frappe Box Settings", "custom_domain_status", result["status"])
	return status()


def _clear_custom_domain_on_relay() -> dict:
	settings = frappe.get_single("Frappe Box Settings")
	if settings.custom_domain and settings.relay_token:
		return relay_client.set_custom_domain(settings.get_password("relay_token"), None)
	return {"status": "none"}


def _relay_registration() -> dict:
	settings = frappe.get_single("Frappe Box Settings")
	if not (settings.relay_token and settings.relay_tunnel_address):
		return _register_with_relay()
	registration = {key: settings.get(fieldname) for key, fieldname in _REGISTRATION_FIELDS.items()}
	registration["token"] = settings.get_password("relay_token")
	return registration


def _register_with_relay() -> dict:
	public_key = _run("public-key").stdout.strip()
	registration = relay_client.register(public_key)
	frappe.db.set_single_value("Frappe Box Settings", "relay_token", registration["token"])
	for key, fieldname in _REGISTRATION_FIELDS.items():
		frappe.db.set_single_value("Frappe Box Settings", fieldname, registration[key])
	return registration


def _run(*args: str) -> subprocess.CompletedProcess:
	return box_cli.run(_CLI_PATH, *args)
