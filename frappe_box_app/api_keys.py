from __future__ import annotations

import frappe
from frappe.utils.password import get_decrypted_password, set_encrypted_password


def get_or_create(user: str) -> dict:
	"""Idempotent so re-pairing never revokes an issued key; writes fields directly to skip User save side effects."""
	api_key = frappe.db.get_value("User", user, "api_key")
	if not api_key:
		api_key = frappe.generate_hash(length=15)
		frappe.db.set_value("User", user, "api_key", api_key)

	api_secret = get_decrypted_password("User", user, "api_secret", raise_exception=False)
	if not api_secret:
		api_secret = frappe.generate_hash(length=15)
		set_encrypted_password("User", user, api_secret, fieldname="api_secret")

	return {"api_key": api_key, "api_secret": api_secret}
