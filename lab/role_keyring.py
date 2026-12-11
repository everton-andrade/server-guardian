"""Round-trip a synthetic secret in the graphical user's session keyring."""
from secrets import token_bytes

import dbus

SERVICE = "org.freedesktop.secrets"
ROOT = "/org/freedesktop/secrets"


def round_trip():
    bus = dbus.SessionBus()

    def secret(path, kind):
        return dbus.Interface(bus.get_object(SERVICE, path), "org.freedesktop.Secret." + kind)

    service = secret(ROOT, "Service")
    _, session = service.OpenSession("plain", dbus.String("", variant_level=1))
    try:
        collection = service.ReadAlias("session")
        if collection == "/":
            raise RuntimeError("Session collection unavailable")
        value = token_bytes(16)
        properties = dbus.Dictionary({
            "org.freedesktop.Secret.Item.Label": "Guardian lab",
            "org.freedesktop.Secret.Item.Attributes": dbus.Dictionary(
                {"application": "guardian-qualification"}, signature="ss"),
        }, signature="sv")
        item, prompt = secret(collection, "Collection").CreateItem(
            properties, (session, dbus.ByteArray(b""), dbus.ByteArray(value), "application/octet-stream"), False)
        if prompt != "/":
            raise RuntimeError("Collection requires a user prompt")
        entry = secret(item, "Item")
        try:
            if bytes(entry.GetSecret(session)[2]) != value:
                raise RuntimeError("Keyring value mismatch")
        finally:
            entry.Delete()
    finally:
        secret(session, "Session").Close()


if __name__ == "__main__":
    round_trip()
    print("Session keyring write, read and removal verified")
