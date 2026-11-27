import frappe
from frappe.tests import IntegrationTestCase

from frappe_box_app.install import FAVICON_PATH, set_default_favicon


class TestSetDefaultFavicon(IntegrationTestCase):
	def test_sets_box_logo_when_favicon_is_empty(self):
		frappe.db.set_single_value("Website Settings", "favicon", None)

		set_default_favicon()

		self.assertEqual(frappe.db.get_single_value("Website Settings", "favicon"), FAVICON_PATH)

	def test_keeps_favicon_an_admin_already_set(self):
		frappe.db.set_single_value("Website Settings", "favicon", "/files/custom-favicon.png")

		set_default_favicon()

		self.assertEqual(frappe.db.get_single_value("Website Settings", "favicon"), "/files/custom-favicon.png")
