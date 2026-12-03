"""Remote Access: this box's WireGuard tunnel to the relay.

Custom domains are not managed here. Pilot manages them (Site → Settings →
Domains), through the box's domain provider (`bench-domain-provider` in the
box image), the way Frappe Cloud does. `enable` passes the relay's URL and
this box's token down to the image for that provider.
"""

from __future__ import annotations

import json
import subprocess

import frappe

from frappe_box_app import box_cli, relay_client

_CLI_PATH = "/usr/local/bin/frappe-box-remote-access"
# Pilot's Admin on the box's LAN (nginx's pilot.local in the box image).
_PILOT_ADMIN_URL = "http://pilot.local"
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
		relay_client.base_url(),
		registration["token"],
		_wildcard_domain(registration["subdomain"]),
	)
	_attach_relay_subdomain(registration["subdomain"])
	return status()


def _attach_relay_subdomain(subdomain: str) -> None:
	"""Adds the box's relay name to the site in Pilot, as Frappe Cloud's
	in-app Cloud Settings adds a domain (Frappe's PilotClient, with the site's
	own Pilot token). Pilot registers it through the domain provider (the
	relay ends its TLS) and writes the nginx server that relayed requests for
	it reach. Idempotent: an attached name is left alone."""
	from frappe.integrations.frappe_providers.cloud_settings import PilotClient

	client = PilotClient()
	attached = {row["domain"] for row in client.get(client.site_path("domains")).get("domains", [])}
	if subdomain not in attached:
		client.post(client.site_path("domains"), {"domain": subdomain})


def disable() -> None:
	_run("disable")


def status() -> dict:
	tunnel = json.loads(_run("status").stdout)
	settings = frappe.get_single("Frappe Box Settings")
	return {
		"enabled": tunnel["enabled"],
		"subdomain": settings.relay_subdomain if tunnel["enabled"] else None,
		# Where custom domains are added: Pilot's domain settings for this site.
		"domains_url": f"{_PILOT_ADMIN_URL}/sites/{frappe.local.site}/settings",
	}


def _wildcard_domain(subdomain: str) -> str:
	"""`*.box.example.com` for `frappebox-1234.box.example.com`: the relay's
	zone, under which Pilot may name sites without DNS records."""
	return "*." + subdomain.split(".", 1)[1]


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
