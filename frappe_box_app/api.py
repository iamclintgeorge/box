import frappe
from frappe.utils.password import check_password

from frappe_box_app import api_keys, box_identity, wifi_networks
from frappe_box_app import box_info as box_info_module
from frappe_box_app import remote_access as remote_access_module
from frappe_box_app import system_stats as system_stats_module


@frappe.whitelist(allow_guest=True, methods=["GET"])  # nosemgrep
def ping():
	return {
		"status": "ok",
		"box_name": frappe.db.get_single_value("Frappe Box Settings", "box_name"),
		"provisioning_complete": bool(frappe.is_setup_complete()),
	}


@frappe.whitelist(allow_guest=True, methods=["POST"])  # nosemgrep
def pair(password: str, box_name: str, serial_number: str):
	"""Loopback-only (nginx-restricted); `check_password` is the gate since no session exists yet."""
	check_password("Administrator", password)
	box_identity.sync(box_name, serial_number)
	return {**api_keys.get_or_create("Administrator"), "box_name": box_name, "serial_number": serial_number}


@frappe.whitelist()
def system_stats():
	return system_stats_module.collect()


@frappe.whitelist()
def list_wifi_networks():
	return {"networks": wifi_networks.list_networks(), "connected": wifi_networks.connected_ssid()}


@frappe.whitelist()
def add_wifi_network(ssid: str, password: str):
	wifi_networks.add_network(ssid, password)
	return {"status": "ok"}


@frappe.whitelist()
def remove_wifi_network(ssid: str):
	wifi_networks.remove_network(ssid)
	return {"status": "ok"}


@frappe.whitelist()
def remote_access_status():
	return remote_access_module.status()


@frappe.whitelist()
def set_remote_access_enabled(enabled: bool):
	if enabled:
		return remote_access_module.enable()
	remote_access_module.disable()
	return remote_access_module.status()


@frappe.whitelist()
def set_remote_access_custom_domain(domain: str | None = None):
	return remote_access_module.set_custom_domain(domain or None)


@frappe.whitelist()
def box_info():
	settings = frappe.get_single("Frappe Box Settings")
	return {
		"box_name": settings.box_name,
		"serial_number": settings.serial_number,
		"provisioning_complete": bool(frappe.is_setup_complete()),
		"provisioned_on": settings.provisioned_on,
		**box_info_module.collect(),
	}
