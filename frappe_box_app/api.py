import frappe
from frappe.rate_limiter import rate_limit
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


# The box's nginx sets this header to "1" only on the pairing location it
# serves to 127.0.0.1 alone (the BLE daemon), and clears it on every other
# request. An nginx path rule alone isn't enough: Frappe also routes this
# method through /api/v1/method/..., /api/v2/method/..., a trailing slash and
# /?cmd=..., all of which reached it from the LAN.
_FROM_BOX_HEADER = "X-Frappe-Box-Local"

# Who may change the box itself (its WiFi, Remote Access): admins only, not
# every logged-in user.
_BOX_ADMIN_ROLE = "System Manager"


@frappe.whitelist(allow_guest=True, methods=["POST"])  # nosemgrep
@rate_limit(limit=10, seconds=60)
def pair(password: str, box_name: str, serial_number: str):
	"""Only for the box's own BLE daemon (see _FROM_BOX_HEADER); then
	`check_password` is the gate, since no session exists yet. Success hands
	out the Administrator's API key, so it's also rate-limited."""
	_require_request_from_box()
	check_password("Administrator", password)
	box_identity.sync(box_name, serial_number)
	return {**api_keys.get_or_create("Administrator"), "box_name": box_name, "serial_number": serial_number}


def _require_request_from_box() -> None:
	# Calls without an HTTP request (bench console, tests) are already local.
	if frappe.request and frappe.get_request_header(_FROM_BOX_HEADER) != "1":
		raise frappe.PermissionError("Pairing is only available to the box itself")


@frappe.whitelist()
def system_stats():
	return system_stats_module.collect()


@frappe.whitelist()
def list_wifi_networks():
	frappe.only_for(_BOX_ADMIN_ROLE)
	return {"networks": wifi_networks.list_networks(), "connected": wifi_networks.connected_ssid()}


@frappe.whitelist()
def add_wifi_network(ssid: str, password: str):
	frappe.only_for(_BOX_ADMIN_ROLE)
	wifi_networks.add_network(ssid, password)
	return {"status": "ok"}


@frappe.whitelist()
def remove_wifi_network(ssid: str):
	frappe.only_for(_BOX_ADMIN_ROLE)
	wifi_networks.remove_network(ssid)
	return {"status": "ok"}


@frappe.whitelist()
def remote_access_status():
	frappe.only_for(_BOX_ADMIN_ROLE)
	return remote_access_module.status()


@frappe.whitelist()
def set_remote_access_enabled(enabled: bool):
	frappe.only_for(_BOX_ADMIN_ROLE)
	if enabled:
		return remote_access_module.enable()
	remote_access_module.disable()
	return remote_access_module.status()


@frappe.whitelist()
def set_remote_access_custom_domain(domain: str | None = None):
	frappe.only_for(_BOX_ADMIN_ROLE)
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
