from __future__ import annotations

import socket


def collect() -> dict:
	return {"ip_address": _ip_address()}


def _ip_address() -> str:
	"""A UDP connect sends no packet; it only resolves the outbound interface, so it works offline."""
	sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
	try:
		sock.connect(("10.255.255.255", 1))
		return sock.getsockname()[0]
	except OSError:
		return "127.0.0.1"
	finally:
		sock.close()
