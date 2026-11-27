import json
from types import SimpleNamespace
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from frappe_box_app.api import (
	remote_access_status,
	set_remote_access_custom_domain,
	set_remote_access_enabled,
)

_CLI_PATH = "/usr/local/bin/frappe-box-remote-access"
_BOX_PUBLIC_KEY = "Ym94LXB1YmxpYy1rZXktZm9yLXRlc3RzLW9ubHktMTI="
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

	def test_includes_custom_domain_fields(self):
		with _patch_cli():
			result = remote_access_status()

		self.assertIsNone(result["custom_domain"])
		self.assertEqual(result["custom_domain_status"], "none")

	def test_guest_requests_are_rejected(self):
		_assert_guest_rejected(self, remote_access_status)


class TestSetRemoteAccessEnabled(IntegrationTestCase):
	def test_first_enable_registers_the_box_public_key_and_brings_up_the_tunnel(self):
		with (
			patch(
				"frappe_box_app.remote_access.relay_client.register", return_value=_REGISTRATION
			) as mock_register,
			_patch_cli() as mock_run,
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
		):
			set_remote_access_enabled(True)

		mock_register.assert_not_called()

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


class TestSetRemoteAccessCustomDomain(IntegrationTestCase):
	def test_valid_domain_is_sent_to_the_relay_with_the_box_token(self):
		_seed_registration()
		with (
			patch(
				"frappe_box_app.remote_access.relay_client.set_custom_domain",
				return_value={"status": "pending"},
			) as mock_set_domain,
			_patch_cli(),
		):
			result = set_remote_access_custom_domain("box.example.com")

		mock_set_domain.assert_called_once_with("sekret", "box.example.com")
		self.assertEqual(result["custom_domain"], "box.example.com")
		self.assertEqual(result["custom_domain_status"], "pending")

	def test_invalid_domain_is_rejected(self):
		with self.assertRaises(frappe.ValidationError):
			set_remote_access_custom_domain("not a domain")

	def test_clearing_the_domain_also_clears_it_on_the_relay(self):
		_seed_registration()
		frappe.db.set_single_value("Frappe Box Settings", "custom_domain", "box.example.com")
		frappe.db.set_single_value("Frappe Box Settings", "custom_domain_status", "live")
		with (
			patch(
				"frappe_box_app.remote_access.relay_client.set_custom_domain",
				return_value={"status": "none"},
			) as mock_set_domain,
			_patch_cli(),
		):
			result = set_remote_access_custom_domain(None)

		mock_set_domain.assert_called_once_with("sekret", None)
		self.assertFalse(result["custom_domain"])
		self.assertEqual(result["custom_domain_status"], "none")

	def test_guest_requests_are_rejected(self):
		_assert_guest_rejected(self, set_remote_access_custom_domain)
