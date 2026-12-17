import json
import socket
import tempfile
import threading
from pathlib import Path
from unittest.mock import MagicMock, patch

import frappe
from frappe.tests import IntegrationTestCase

from frappe_box_app import storage
from frappe_box_app.api import set_storage_email_alerts, storage_overview
from frappe_box_app.box_cli import BoxServiceUnavailable
from frappe_box_app.storage_client import StorageClient

DISK_FAILING = {"level": "critical", "code": "smart_failed", "message": "/dev/sda reports a failing SMART self-assessment"}
HOT = {"level": "warning", "code": "hot", "message": "/dev/nvme0n1 is at 71 °C"}


def _serve_once(path: str, answer: dict) -> threading.Thread:
	server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
	server.bind(path)
	server.listen(1)

	def run():
		with server:
			connection, _ = server.accept()
			with connection:
				connection.recv(65536)
				connection.sendall(json.dumps(answer).encode() + b"\n")

	thread = threading.Thread(target=run, daemon=True)
	thread.start()
	return thread


class TestStorageClient(IntegrationTestCase):
	def setUp(self):
		self.directory = tempfile.TemporaryDirectory()
		self.path = str(Path(self.directory.name) / "storage.sock")

	def tearDown(self):
		self.directory.cleanup()

	def test_returns_the_data_of_an_ok_answer(self):
		_serve_once(self.path, {"ok": True, "data": {"api": 1}})
		self.assertEqual(StorageClient(self.path, timeout=5).call("ping"), {"api": 1})

	def test_an_error_answer_raises(self):
		_serve_once(self.path, {"ok": False, "error": {"code": "forbidden", "message": "Not allowed."}})
		with self.assertRaises(BoxServiceUnavailable):
			StorageClient(self.path, timeout=5).call("ping")

	def test_a_missing_socket_raises(self):
		with self.assertRaises(BoxServiceUnavailable):
			StorageClient(self.path, timeout=1).call("ping")


class TestStorageAlerts(IntegrationTestCase):
	def setUp(self):
		frappe.db.set_single_value("Frappe Box Settings", {"storage_alerted_problems": "", "storage_email_alerts": 0})

	def _check(self, problems):
		client = MagicMock()
		client.call.return_value = {"problems": problems}
		with (
			patch.object(storage, "make_notification_logs") as notify,
			patch.object(frappe, "sendmail") as sendmail,
			patch.object(storage, "admin_users", return_value=["Administrator"]),
		):
			new = storage.StorageAlerts(client).check()
		return new, notify, sendmail

	def test_a_new_problem_rings_the_bell_once(self):
		new, notify, _ = self._check([HOT])
		self.assertEqual(new, [HOT])
		notify.assert_called_once()
		new, notify, _ = self._check([HOT])
		self.assertEqual(new, [])
		notify.assert_not_called()

	def test_a_cleared_problem_alerts_again_when_it_returns(self):
		self._check([HOT])
		self._check([])
		new, _, _ = self._check([HOT])
		self.assertEqual(new, [HOT])

	def test_email_only_for_critical_and_only_when_enabled(self):
		_, _, sendmail = self._check([DISK_FAILING])
		sendmail.assert_not_called()
		frappe.db.set_single_value("Frappe Box Settings", {"storage_alerted_problems": "", "storage_email_alerts": 1})
		_, _, sendmail = self._check([DISK_FAILING, HOT])
		sendmail.assert_called_once()

	def test_unreachable_service_is_not_an_error(self):
		with patch.object(storage.StorageClient, "call", side_effect=BoxServiceUnavailable("down")):
			storage.check()


class TestStorageSettings(IntegrationTestCase):
	def test_email_alerts_need_an_outgoing_account(self):
		with patch(
			"frappe_box_app.frappe_box.doctype.frappe_box_settings.frappe_box_settings.outgoing_email_ready",
			return_value=False,
		):
			with self.assertRaises(frappe.ValidationError):
				set_storage_email_alerts(True)

	def test_turning_email_alerts_off_always_works(self):
		self.assertFalse(set_storage_email_alerts(False)["email_alerts"])

	def test_desk_can_post_to_the_overview(self):
		# frappe.call posts; a GET-only overview made the Storage section fail with 403.
		self.assertIn("POST", frappe.allowed_http_methods_for_whitelisted_func[storage_overview])

	def test_storage_endpoints_need_a_system_manager(self):
		with (
			patch.dict(frappe.local.session, {"user": "desk-user@example.com"}),
			patch.object(frappe, "get_roles", return_value=["All", "Guest", "Desk User"]),
		):
			for call in (storage_overview, lambda: set_storage_email_alerts(False)):
				with self.assertRaises(frappe.PermissionError):
					call()
