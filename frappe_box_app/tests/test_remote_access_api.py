import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import frappe
from frappe.tests import IntegrationTestCase

from frappe_box_app.api import (
	remote_access_status,
	set_remote_access_enabled,
)

_CLI_PATH = "/usr/local/bin/frappe-box-remote-access"
_BOX_PUBLIC_KEY = "Ym94LXB1YmxpYy1rZXktZm9yLXRlc3RzLW9ubHktMTI="
_RELAY_URL = "https://relay.example.com"
_REGISTRATION = {
	"token": "sekret",
	"subdomain": "frappebox-1234.example.com",
	"address": "10.88.0.2",
	"relay_address": "10.88.0.1",
	"relay_public_key": "cmVsYXkta2V5LWZvci10ZXN0cy1vbmx5LTEyMzQ1Njc=",
	"endpoint": "relay.example.com:51820",
}


def _assert_guest_rejected(test_case, fn):
	original_user = frappe.session.user
	frappe.set_user("Guest")
	try:
		with test_case.assertRaises(frappe.PermissionError):
			frappe.is_whitelisted(fn)
	finally:
		frappe.set_user(original_user)


def _fake_cli(enabled=True):
	def run(cmd, **kwargs):
		command = cmd[3]
		if command == "public-key":
			return SimpleNamespace(stdout=_BOX_PUBLIC_KEY + "\n")
		if command == "status":
			return SimpleNamespace(stdout=json.dumps({"enabled": enabled, "address": None}))
		return SimpleNamespace(stdout="")

	return run


def _patch_cli(**kwargs):
	return patch("frappe_box_app.remote_access.subprocess.run", side_effect=_fake_cli(**kwargs))


def _patch_relay_url():
	return patch("frappe_box_app.remote_access.relay_client.base_url", return_value=_RELAY_URL)


def _patch_pilot(attached=("test_site",)):
	"""Frappe's PilotClient, answering the site's domain list."""
	client = MagicMock()
	client.site_path.side_effect = lambda path: f"sites/test_site/{path}"
	client.get.return_value = {"domains": [{"domain": domain} for domain in attached]}
	return patch("frappe.integrations.frappe_providers.cloud_settings.PilotClient", return_value=client), client


def _seed_registration():
	frappe.db.set_single_value("Frappe Box Settings", "relay_token", "sekret")
	frappe.db.set_single_value("Frappe Box Settings", "relay_subdomain", _REGISTRATION["subdomain"])
	frappe.db.set_single_value("Frappe Box Settings", "relay_tunnel_address", _REGISTRATION["address"])
	frappe.db.set_single_value("Frappe Box Settings", "relay_address", _REGISTRATION["relay_address"])
	frappe.db.set_single_value("Frappe Box Settings", "relay_public_key", _REGISTRATION["relay_public_key"])
	frappe.db.set_single_value("Frappe Box Settings", "relay_endpoint", _REGISTRATION["endpoint"])


class TestRemoteAccessStatus(IntegrationTestCase):
	def test_reports_the_subdomain_only_while_the_tunnel_is_up(self):
		_seed_registration()
		with _patch_cli(enabled=True):
			self.assertEqual(remote_access_status()["subdomain"], _REGISTRATION["subdomain"])
		with _patch_cli(enabled=False):
			self.assertIsNone(remote_access_status()["subdomain"])

	def test_points_to_pilot_for_custom_domains(self):
		with _patch_cli():
			result = remote_access_status()

		self.assertEqual(result["domains_url"], f"http://pilot.local/sites/{frappe.local.site}/settings")
		self.assertNotIn("custom_domain", result)

	def test_guest_requests_are_rejected(self):
		_assert_guest_rejected(self, remote_access_status)


class TestSetRemoteAccessEnabled(IntegrationTestCase):
	def test_first_enable_registers_the_box_public_key_and_brings_up_the_tunnel(self):
		# Other tests seed a registration, and single values outlive a test.
		frappe.db.set_single_value("Frappe Box Settings", "relay_token", "")
		frappe.db.set_single_value("Frappe Box Settings", "relay_tunnel_address", "")
		pilot_patch, _client = _patch_pilot()
		with (
			patch(
				"frappe_box_app.remote_access.relay_client.register", return_value=_REGISTRATION
			) as mock_register,
			_patch_cli() as mock_run,
			_patch_relay_url(),
			pilot_patch,
		):
			result = set_remote_access_enabled(True)

		mock_register.assert_called_once_with(_BOX_PUBLIC_KEY)
		mock_run.assert_any_call(
			[
				"sudo",
				"-n",
				_CLI_PATH,
				"enable",
				"10.88.0.2",
				"10.88.0.1",
				_REGISTRATION["relay_public_key"],
				"relay.example.com:51820",
				# For Pilot's domain provider: relay URL, token, the relay's zone.
				_RELAY_URL,
				"sekret",
				"*.example.com",
			],
			check=True,
			capture_output=True,
			text=True,
		)
		self.assertEqual(result["subdomain"], _REGISTRATION["subdomain"])
		self.assertEqual(
			frappe.db.get_single_value("Frappe Box Settings", "relay_tunnel_address"), "10.88.0.2"
		)

	def test_later_enables_reuse_the_cached_registration(self):
		_seed_registration()
		with (
			patch("frappe_box_app.remote_access.relay_client.register") as mock_register,
			_patch_cli(),
			_patch_relay_url(),
			_patch_pilot()[0],
		):
			set_remote_access_enabled(True)

		mock_register.assert_not_called()

	def test_enable_adds_the_relay_subdomain_to_the_site_in_pilot(self):
		_seed_registration()
		pilot_patch, client = _patch_pilot(attached=("test_site",))
		with _patch_cli(), _patch_relay_url(), pilot_patch:
			set_remote_access_enabled(True)

		client.post.assert_called_once_with("sites/test_site/domains", {"domain": _REGISTRATION["subdomain"]})

	def test_enable_leaves_an_attached_relay_subdomain_alone(self):
		_seed_registration()
		pilot_patch, client = _patch_pilot(attached=("test_site", _REGISTRATION["subdomain"]))
		with _patch_cli(), _patch_relay_url(), pilot_patch:
			set_remote_access_enabled(True)

		client.post.assert_not_called()

	def test_false_invokes_disable(self):
		with _patch_cli(enabled=False) as mock_run:
			result = set_remote_access_enabled(False)

		self.assertFalse(result["enabled"])
		mock_run.assert_any_call(
			["sudo", "-n", _CLI_PATH, "disable"], check=True, capture_output=True, text=True
		)

	def test_string_booleans_from_desk_are_understood(self):
		# frappe.call sends JS booleans as "true"/"false"; cint("true") is 0.
		with (
			patch("frappe_box_app.api.remote_access_module.enable") as mock_enable,
			patch("frappe_box_app.api.remote_access_module.disable") as mock_disable,
			patch("frappe_box_app.api.remote_access_module.status"),
		):
			set_remote_access_enabled("true")
			set_remote_access_enabled("false")

		mock_enable.assert_called_once()
		mock_disable.assert_called_once()

	def test_guest_requests_are_rejected(self):
		_assert_guest_rejected(self, set_remote_access_enabled)
