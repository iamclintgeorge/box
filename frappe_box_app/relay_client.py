from __future__ import annotations

import frappe
import requests
from frappe import _


def register(public_key: str) -> dict:
	"""The relay is idempotent per key, so retrying is safe."""
	return _post("/register", {"box_name": _box_name(), "public_key": public_key})


def set_custom_domain(token: str, domain: str | None) -> dict:
	return _post("/domains", {"domain": domain}, token=token)


def _box_name() -> str:
	return frappe.db.get_single_value("Frappe Box Settings", "box_name") or frappe.local.site


def _base_url() -> str:
	base_url = frappe.conf.get("frappe_box_relay_url")
	if not base_url:
		frappe.throw(_("frappe_box_relay_url is not set in site_config.json."))
	return base_url


def _post(path: str, payload: dict, token: str | None = None) -> dict:
	headers = {"Authorization": f"Bearer {token}"} if token else {}
	response = requests.post(f"{_base_url()}{path}", json=payload, headers=headers, timeout=10)
	response.raise_for_status()
	return response.json()
