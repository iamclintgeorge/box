import inspect
from unittest.mock import MagicMock, patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils.password import update_password

from frappe_box_app.api import pair

_TEST_PASSWORD = "correct-horse-battery-staple"


class TestPair(IntegrationTestCase):
	def setUp(self):
		update_password("Administrator", _TEST_PASSWORD)
		frappe.db.set_single_value("Frappe Box Settings", "box_name", None)
		frappe.db.set_single_value("Frappe Box Settings", "serial_number", None)

	def test_correct_password_returns_key_and_syncs_identity(self):
		result = pair(_TEST_PASSWORD, box_name="FrappeBox-4F2A", serial_number="SN-001")

		self.assertTrue(result["api_key"])
		self.assertTrue(result["api_secret"])
		self.assertEqual(result["box_name"], "FrappeBox-4F2A")
		self.assertEqual(result["serial_number"], "SN-001")
		self.assertEqual(frappe.db.get_single_value("Frappe Box Settings", "box_name"), "FrappeBox-4F2A")
		self.assertEqual(frappe.db.get_single_value("Frappe Box Settings", "serial_number"), "SN-001")

	def test_reuses_existing_key_pair(self):
		first = pair(_TEST_PASSWORD, box_name="FrappeBox-4F2A", serial_number="SN-001")
		second = pair(_TEST_PASSWORD, box_name="FrappeBox-4F2A", serial_number="SN-001")

		self.assertEqual(first["api_key"], second["api_key"])
		self.assertEqual(first["api_secret"], second["api_secret"])

	def test_wrong_password_is_rejected_and_identity_is_not_synced(self):
		with self.assertRaises(frappe.AuthenticationError):
			pair("not-the-password", box_name="FrappeBox-4F2A", serial_number="SN-001")

		self.assertFalse(frappe.db.get_single_value("Frappe Box Settings", "box_name"))


class TestPairOnlyFromTheBox(IntegrationTestCase):
	"""Pairing hands out the Administrator's API key, so over HTTP it's only
	for the box's own BLE daemon: the box's nginx marks those requests with
	X-Frappe-Box-Local and strips the header from every other request."""

	def setUp(self):
		update_password("Administrator", _TEST_PASSWORD)

	def _pair_over_http(self, header_value):
		headers = {} if header_value is None else {"X-Frappe-Box-Local": header_value}
		with (
			patch.object(frappe, "request", MagicMock()),
			patch.object(frappe, "get_request_header", side_effect=lambda key, default=None: headers.get(key, default)),
		):
			# Under the rate limiter (Frappe's own, which needs Redis and a client IP).
			return inspect.unwrap(pair)(_TEST_PASSWORD, box_name="FrappeBox-4F2A", serial_number="SN-001")

	def test_a_request_without_the_box_header_is_rejected_even_with_the_right_password(self):
		for header_value in (None, "", "0", "true"):
			with self.subTest(header=header_value), self.assertRaises(frappe.PermissionError):
				self._pair_over_http(header_value)

	def test_a_request_marked_by_the_box_pairs(self):
		self.assertTrue(self._pair_over_http("1")["api_key"])
