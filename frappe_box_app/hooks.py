app_name = "frappe_box_app"
app_title = "Frappe Box"
app_publisher = "Clint George"
app_description = "Frappe Application for provisioning Frappe Box"
app_email = "clint@frappe.io"
app_license = "mit"

add_to_apps_screen = [
	{
		"name": "frappe_box_app",
		"logo": "/assets/frappe_box_app/images/frappe-box-logo.png",
		"title": "Frappe Box",
		"route": "/desk/box-dashboard",
	}
]

app_include_css = "box_pages.bundle.css"

after_install = "frappe_box_app.install.set_default_favicon"

setup_wizard_success = ["frappe_box_app.setup.on_setup_wizard_success"]

scheduler_events = {
	"cron": {
		"*/15 * * * *": ["frappe_box_app.storage.check"],
	},
}
