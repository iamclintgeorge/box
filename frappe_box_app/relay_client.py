"""HTTP client for the Remote Access relay's registration API (Phase 14,
`box-scripts/relay/`). Its base URL differs per environment, so it's read
from `site_config.json`'s `frappe_box_relay_url` rather than hardcoded.
"""

from __future__ import annotations

import requests

import frappe


def register(public_key: str) -> dict:
	"""Returns `{token, subdomain, address, relay_address, relay_public_key,
	endpoint}`. The relay is idempotent for the same key, so a retry after a
	failed save here is safe."""
	return _post("/register", {"box_name": _box_name(), "public_key": public_key})


def set_custom_domain(token: str, domain: str | None) -> dict:
	"""Returns `{"status": "pending"}` once issuance has started, or
	`{"status": "none"}` when `domain` is None."""
	return _post("/domains", {"domain": domain}, token=token)


def _box_name() -> str:
	return frappe.db.get_single_value("Frappe Box Settings", "box_name") or frappe.local.site


def _base_url() -> str:
	base_url = frappe.conf.get("frappe_box_relay_url")
	if not base_url:
		frappe.throw("frappe_box_relay_url is not set in site_config.json.")
	return base_url


def _post(path: str, payload: dict, token: str | None = None) -> dict:
	headers = {"Authorization": f"Bearer {token}"} if token else {}
	response = requests.post(f"{_base_url()}{path}", json=payload, headers=headers, timeout=10)
	response.raise_for_status()
	return response.json()
