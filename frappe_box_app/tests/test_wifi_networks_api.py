import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import frappe
from frappe.tests import IntegrationTestCase

from frappe_box_app import wifi_networks
from frappe_box_app.box_cli import BoxServiceUnavailable
from frappe_box_app.api import add_wifi_network, list_wifi_networks, remove_wifi_network

_CLI_PATH = "/usr/local/bin/frappe-box-wifi-networks"


def _assert_guest_rejected(test_case, fn):
	original_user = frappe.session.user
	frappe.set_user("Guest")
	try:
		with test_case.assertRaises(frappe.PermissionError):
			frappe.is_whitelisted(fn)
	finally:
		frappe.set_user(original_user)


class TestListWifiNetworks(IntegrationTestCase):
	def test_returns_the_daemon_reported_networks(self):
		completed = MagicMock(stdout=json.dumps(["Frappe_Home_5G", "Spam"]))
		with (
			patch("frappe_box_app.wifi_networks.subprocess.run", return_value=completed),
			patch("frappe_box_app.wifi_networks.connected_ssid", return_value="Spam"),
		):
			result = list_wifi_networks()

		self.assertEqual(result, {"networks": ["Frappe_Home_5G", "Spam"], "connected": "Spam"})


class TestConnectedSsid(IntegrationTestCase):
	def setUp(self):
		self.net = Path(tempfile.mkdtemp())
		(self.net / "wlp2s0" / "wireless").mkdir(parents=True)
		(self.net / "eth0").mkdir()
		self.addCleanup(shutil.rmtree, self.net)

	def connected(self, **status_patch):
		with (
			patch("frappe_box_app.wifi_networks._NET_PATH", self.net),
			patch("frappe_box_app.wifi_networks._networkctl_status", **status_patch) as status,
		):
			return wifi_networks.connected_ssid(), status

	def test_reads_ssid_of_the_wireless_interface(self):
		ssid, status = self.connected(return_value=json.dumps({"SSID": "Spam"}))

		self.assertEqual(ssid, "Spam")
		status.assert_called_once_with("wlp2s0")

	def test_none_when_not_associated(self):
		ssid, _ = self.connected(return_value=json.dumps({"OperationalState": "no-carrier"}))

		self.assertIsNone(ssid)

	def test_none_when_networkctl_fails(self):
		ssid, _ = self.connected(side_effect=subprocess.CalledProcessError(1, "networkctl"))

		self.assertIsNone(ssid)

	def test_daemon_failure_is_a_handled_error_not_a_server_error(self):
		failure = subprocess.CalledProcessError(1, "frappe-box-wifi-networks")
		with patch("frappe_box_app.wifi_networks.subprocess.run", side_effect=failure):
			with self.assertRaises(BoxServiceUnavailable):
				list_wifi_networks()

	def test_guest_requests_are_rejected(self):
		_assert_guest_rejected(self, list_wifi_networks)


class TestAddWifiNetwork(IntegrationTestCase):
	def test_invokes_the_daemon_cli_with_ssid_and_password(self):
		with patch("frappe_box_app.wifi_networks.subprocess.run") as mock_run:
			result = add_wifi_network("Frappe_Home_5G", "letmein123")

		self.assertEqual(result, {"status": "ok"})
		mock_run.assert_called_once_with(
			["sudo", "-n", _CLI_PATH, "add", "Frappe_Home_5G", "letmein123"],
			check=True,
			capture_output=True,
			text=True,
		)

	def test_guest_requests_are_rejected(self):
		_assert_guest_rejected(self, add_wifi_network)


class TestRemoveWifiNetwork(IntegrationTestCase):
	def test_invokes_the_daemon_cli_with_ssid(self):
		with patch("frappe_box_app.wifi_networks.subprocess.run") as mock_run:
			result = remove_wifi_network("Frappe_Home_5G")

		self.assertEqual(result, {"status": "ok"})
		mock_run.assert_called_once_with(
			["sudo", "-n", _CLI_PATH, "remove", "Frappe_Home_5G"],
			check=True,
			capture_output=True,
			text=True,
		)

	def test_guest_requests_are_rejected(self):
		_assert_guest_rejected(self, remove_wifi_network)
