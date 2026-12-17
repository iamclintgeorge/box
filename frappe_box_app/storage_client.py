from __future__ import annotations

import json
import socket

import frappe
from frappe import _

from frappe_box_app.box_cli import BoxServiceUnavailable

SOCKET_PATH = "/run/frappe-box/storage.sock"


class StorageClient:
	def __init__(self, path: str | None = None, timeout: float = 120):
		self.path = path or frappe.conf.get("frappe_box_storage_socket") or SOCKET_PATH
		self.timeout = timeout

	def call(self, verb: str) -> dict:
		response = self._exchange(json.dumps({"verb": verb, "args": {}}).encode() + b"\n")
		if not response.get("ok"):
			error = response.get("error") or {}
			frappe.throw(error.get("message") or _("The storage service refused the request."), BoxServiceUnavailable)
		return response["data"]

	def _exchange(self, request: bytes) -> dict:
		try:
			with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
				client.settimeout(self.timeout)
				client.connect(self.path)
				client.sendall(request)
				return json.loads(self._read_line(client))
		except (OSError, ValueError):
			frappe.throw(_("Couldn't reach the box's storage service."), BoxServiceUnavailable)

	def _read_line(self, client: socket.socket) -> bytes:
		answer = b""
		while not answer.endswith(b"\n"):
			chunk = client.recv(65536)
			if not chunk:
				break
			answer += chunk
		return answer
