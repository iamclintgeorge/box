import frappe

FAVICON_PATH = "/assets/frappe_box_app/images/frappe-box-logo.png"


def set_default_favicon() -> None:
	settings = frappe.get_single("Website Settings")
	if not settings.favicon:
		settings.favicon = FAVICON_PATH
		settings.save()
