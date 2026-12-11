"""Create/check/remove a public synthetic marker in the test login keyring."""
import argparse
from pathlib import Path
import dbus

SERVICE = "org.freedesktop.secrets"
ATTRS = {"application": "server-guardian-lab", "purpose": "rollback-qualification"}
MARKER = b"Public fixture for a disposable desktop"


def check(action):
    bus = dbus.SessionBus()

    def iface(path, kind):
        return dbus.Interface(bus.get_object(SERVICE, path), "org.freedesktop.Secret." + kind)

    service = iface("/org/freedesktop/secrets", "Service")
    _, session = service.OpenSession("plain", dbus.String("", variant_level=1))
    try:
        collection = service.ReadAlias("login")
        if collection == "/":
            raise RuntimeError("Login keyring unavailable")
        store = iface(collection, "Collection")
        hits = store.SearchItems(ATTRS)
        if action == "create":
            if hits:
                raise RuntimeError("Test marker already exists")
            props = dbus.Dictionary({"org.freedesktop.Secret.Item.Label": "Guardian lab marker",
                "org.freedesktop.Secret.Item.Attributes": dbus.Dictionary(ATTRS, signature="ss")}, signature="sv")
            _, prompt = store.CreateItem(props, (session, dbus.ByteArray(b""), dbus.ByteArray(MARKER),
                                                 "application/octet-stream"), False)
            if prompt != "/":
                raise RuntimeError("Login keyring requires unlock")
            hits = store.SearchItems(ATTRS)
        if len(hits) != 1 or bytes(iface(hits[0], "Item").GetSecret(session)[2]) != MARKER:
            raise RuntimeError("Persistent test marker mismatch")
        if action == "remove":
            if iface(hits[0], "Item").Delete() != "/" or store.SearchItems(ATTRS):
                raise RuntimeError("Test marker removal failed")
        print(action, "verified", Path("/proc/sys/kernel/random/boot_id").read_text().strip())
    finally:
        iface(session, "Session").Close()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("create", "read", "remove"))
    check(p.parse_args().action)
