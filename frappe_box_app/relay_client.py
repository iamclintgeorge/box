from __future__ import annotations

import frappe
import requests
from frappe import _


def register(public_key: str) -> dict:
	"""The relay is idempotent per key, so retrying is safe."""
	return _post("/register", {"box_name": _box_name(), "public_key": public_key})


def _box_name() -> str:
	return frappe.db.get_single_value("Frappe Box Settings", "box_name") or frappe.local.site


def base_url() -> str:
	url = frappe.conf.get("frappe_box_relay_url")
	if not url:
		frappe.throw(_("frappe_box_relay_url is not set in site_config.json."))
	return url


def _post(path: str, payload: dict) -> dict:
	response = requests.post(f"{base_url()}{path}", json=payload, timeout=10)
	response.raise_for_status()
	return response.json()
