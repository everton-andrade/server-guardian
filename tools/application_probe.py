"""Bounded, authenticated JSON probes. Credential values never enter reports."""

import ipaddress
import json
import os
import stat
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def private_headers(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077:
            raise ValueError("Probe headers must be a private regular file (0600)")
        raw = stream.read(8193)
    if len(raw) > 8192:
        raise ValueError("Probe headers file too large")
    headers = json.loads(raw)
    if not isinstance(headers, dict) or any(
        not isinstance(k, str)
        or not isinstance(v, str)
        or "\n" in k + v
        or "\r" in k + v
        for k, v in headers.items()
    ):
        raise ValueError("Invalid probe headers")
    return headers


def contains(actual, expected):
    if isinstance(expected, dict):
        return isinstance(actual, dict) and all(
            k in actual and contains(actual[k], v) for k, v in expected.items()
        )
    return type(actual) is type(expected) and actual == expected


def json_probe(spec):
    parsed = urlparse(spec["target"])
    if parsed.scheme not in ("http", "https") or parsed.username or parsed.password:
        raise ValueError("Invalid probe URL")
    expected = spec.get("expect")
    if not isinstance(expected, dict) or not expected:
        raise ValueError("JSON probe requires a nonempty expected object")
    handlers = [NoRedirect()]
    if parsed.scheme == "http" and spec.get("headers_file"):
        try:
            local = ipaddress.ip_address(parsed.hostname or "").is_loopback
        except ValueError:
            local = False
        if not local:
            raise ValueError("Private headers require HTTPS or a numeric loopback tunnel")
        # A local tunnel must never inherit an outbound HTTP proxy.
        handlers.append(ProxyHandler({}))
    headers = private_headers(spec["headers_file"]) if spec.get("headers_file") else {}
    request = Request(spec["target"], headers=headers)
    with build_opener(*handlers).open(request, timeout=5) as response:
        if response.status != 200:
            return False
        raw = response.read(65537)
    if len(raw) > 65536:
        return False
    return contains(json.loads(raw), expected)
