import frappe
from frappe import _
from frappe.model.document import Document


class FrappeBoxSettings(Document):
	def validate(self):
		if self.storage_email_alerts and not outgoing_email_ready():
			frappe.throw(_("Set up an outgoing Email Account before turning on storage email alerts."))


def outgoing_email_ready() -> bool:
	return bool(frappe.db.exists("Email Account", {"enable_outgoing": 1}))
