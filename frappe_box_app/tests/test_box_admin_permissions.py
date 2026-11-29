from unittest.mock import MagicMock, patch

import frappe
from frappe.tests import IntegrationTestCase

from frappe_box_app.api import (
	add_wifi_network,
	list_wifi_networks,
	remote_access_status,
	remove_wifi_network,
	set_remote_access_custom_domain,
	set_remote_access_enabled,
)

class TestBoxSettingsNeedAnAdmin(IntegrationTestCase):
	"""Changing the box itself (its WiFi, Remote Access) is for System
	Managers, not every logged-in user."""

	def test_a_logged_in_user_without_the_role_is_rejected(self):
		calls = {
			"list_wifi_networks": lambda: list_wifi_networks(),
			"add_wifi_network": lambda: add_wifi_network("Home", "letmein123"),
			"remove_wifi_network": lambda: remove_wifi_network("Home"),
			"remote_access_status": lambda: remote_access_status(),
			"set_remote_access_enabled": lambda: set_remote_access_enabled(True),
			"set_remote_access_custom_domain": lambda: set_remote_access_custom_domain("box.example.com"),
		}
		# A logged-in desk user without System Manager. The box's CLI must
		# never be reached.
		with (
			patch.dict(frappe.local.session, {"user": "desk-user@example.com"}),
			patch.object(frappe, "get_roles", return_value=["All", "Guest", "Desk User"]),
			patch("frappe_box_app.box_cli.subprocess.run", MagicMock()) as run,
		):
			for name, call in calls.items():
				with self.subTest(endpoint=name), self.assertRaises(frappe.PermissionError):
					call()
		run.assert_not_called()
