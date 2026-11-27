import frappe
from frappe.utils.synchronization import filelock


def on_setup_wizard_success(setup_args: dict) -> None:
	"""The filelock makes concurrent calls write `provisioned_on` only once."""
	with filelock("frappe_box_provisioning_complete", timeout=5):
		if frappe.db.get_single_value("Frappe Box Settings", "provisioning_complete"):
			return

		frappe.db.set_single_value("Frappe Box Settings", "provisioning_complete", 1)
		frappe.db.set_single_value("Frappe Box Settings", "provisioned_on", frappe.utils.now())
