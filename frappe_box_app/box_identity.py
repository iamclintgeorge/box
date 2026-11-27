from __future__ import annotations

import frappe


def sync(box_name: str, serial_number: str) -> None:
	frappe.db.set_single_value("Frappe Box Settings", "box_name", box_name)
	frappe.db.set_single_value("Frappe Box Settings", "serial_number", serial_number)
