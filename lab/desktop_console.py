"""Private QMP console for repeatable tests of owned graphical lab guests."""

import json
from pathlib import Path
import socket
import time


class Console:
    def __init__(self, path):
        self.socket = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.socket.settimeout(20)
        self.socket.connect(str(path))
        self.stream = self.socket.makefile("rwb")
        greeting = self._read()
        if "QMP" not in greeting:
            self.close()
            raise ValueError("Not a QEMU monitor")
        self.execute("qmp_capabilities")

    def _read(self):
        line = self.stream.readline()
        if not line:
            raise ConnectionError("Guest monitor closed")
        return json.loads(line)

    def execute(self, command, arguments=None):
        message = dict(execute=command)
        if arguments is not None:
            message["arguments"] = arguments
        self.stream.write(json.dumps(message).encode() + b"\n")
        self.stream.flush()
        while True:
            reply = self._read()
            if "error" in reply:
                # Do not reproduce keypress payloads or passwords in diagnostics.
                raise RuntimeError("Guest monitor refused " + command)
            if "return" in reply:
                return reply["return"]

    def keys(self, *keys, delay=0.15):
        if not 0.05 <= delay <= 2:
            raise ValueError("Key delay must be between 0.05 and 2 seconds")
        def events(down):
            ordered = keys if down else reversed(keys)
            return dict(events=[dict(type="key", data=dict(
                down=down, key=dict(type="qcode", data=key))) for key in ordered])
        self.execute("input-send-event", events(True))
        try:
            time.sleep(delay)
        finally:
            # Timed send-key releases use the emulated clock and can merge
            # repeated characters when a TCG guest is busy. Release explicitly.
            self.execute("input-send-event", events(False))
        time.sleep(delay)

    def type_text(self, text, delay=0.15):
        plain = {" ": "spc", "-": "minus", ".": "dot", "/": "slash", "=": "equal",
                 ";": "semicolon", "'": "apostrophe", ",": "comma", "_": "minus",
                 ":": "semicolon", "!": "1", "@": "2", "?": "slash"}
        shifted = "_:!@?"
        for character in text:
            key = plain.get(character, character.lower())
            if not (character.isascii() and (character.isalnum() or character in plain)):
                raise ValueError("Console input requires a supported ASCII character")
            self.keys(*(["shift", key] if character.isupper() or character in shifted else [key]), delay=delay)

    def screenshot(self, path):
        path = Path(path).resolve()
        path.parent.mkdir(parents=True, exist_ok=True)
        self.execute("screendump", dict(filename=str(path), format="png"))
        return path

    def close(self):
        self.stream.close()
        self.socket.close()

    def __enter__(self):
        return self

    def __exit__(self, *unused):
        self.close()
