from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.desk.doctype.notification_log.notification_log import make_notification_logs

from frappe_box_app.box_cli import BoxServiceUnavailable
from frappe_box_app.frappe_box.doctype.frappe_box_settings.frappe_box_settings import outgoing_email_ready
from frappe_box_app.storage_client import StorageClient

SETTINGS = "Frappe Box Settings"
ADMIN_ROLE = "System Manager"


def problem_key(problem: dict) -> str:
	return f"{problem['level']}:{problem['code']}:{problem['message']}"


class StorageAlerts:
	def __init__(self, client: StorageClient | None = None):
		self.client = client or StorageClient()

	def check(self) -> list[dict]:
		problems = self.client.call("health").get("problems") or []
		new = [problem for problem in problems if problem_key(problem) not in self._alerted()]
		for problem in new:
			self._notify(problem)
		self._remember(problems)
		return new

	def _alerted(self) -> set[str]:
		stored = frappe.db.get_single_value(SETTINGS, "storage_alerted_problems")
		return set(json.loads(stored)) if stored else set()

	def _remember(self, problems: list[dict]) -> None:
		keys = sorted(problem_key(problem) for problem in problems)
		frappe.db.set_single_value(SETTINGS, "storage_alerted_problems", json.dumps(keys))

	def _notify(self, problem: dict) -> None:
		users = admin_users()
		make_notification_logs(
			frappe._dict(
				subject=_("Storage: {0}").format(problem["message"]),
				type="Alert",
				document_type=SETTINGS,
				document_name=SETTINGS,
				email_content=problem["message"],
			),
			users,
		)
		if problem["level"] == "critical" and frappe.db.get_single_value(SETTINGS, "storage_email_alerts"):
			self._email(problem, users)

	def _email(self, problem: dict, users: list[str]) -> None:
		recipients = [email for email in frappe.get_all("User", {"name": ("in", users)}, pluck="email") if email]
		if recipients:
			frappe.sendmail(recipients=recipients, subject=_("Frappe Box storage problem"), message=problem["message"])


def admin_users() -> list[str]:
	users = frappe.get_all("Has Role", {"role": ADMIN_ROLE, "parenttype": "User"}, pluck="parent", distinct=True)
	enabled = frappe.get_all("User", {"name": ("in", users), "enabled": 1, "user_type": "System User"}, pluck="name")
	return [user for user in enabled if user not in ("Administrator", "Guest")] or ["Administrator"]


def check() -> None:
	try:
		StorageAlerts().check()
	except BoxServiceUnavailable:
		frappe.logger("frappe_box_app").info("Storage service unreachable; skipping storage alerts")


def overview(client: StorageClient | None = None) -> dict:
	client = client or StorageClient()
	return {
		"disks": client.call("list")["disks"],
		"health": client.call("health"),
		**email_alert_state(),
	}


def email_alert_state() -> dict:
	return {
		"email_alerts": bool(frappe.db.get_single_value(SETTINGS, "storage_email_alerts")),
		"email_ready": outgoing_email_ready(),
	}


def set_email_alerts(enabled: bool) -> dict:
	settings = frappe.get_single(SETTINGS)
	settings.storage_email_alerts = 1 if enabled else 0
	settings.save(ignore_permissions=True)
	return email_alert_state()
