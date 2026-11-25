"""Read-only observations sized for the signed SG00 audit envelope."""
import hashlib
import json
import subprocess


def records(command):
    result = subprocess.run(command, capture_output=True, text=True, timeout=4,
                            check=True, env={"LC_ALL": "C", "PATH": "/usr/bin:/bin"})
    return sorted(set(line.strip() for line in result.stdout.splitlines() if line.strip()))


def observe():
    commands = {
        "packages": ["dpkg-query", "-W", "-f=${db:Status-Abbrev}\t${binary:Package}=${Version}\n"],
        "services": ["systemctl", "list-units", "--type=service", "--state=running",
                     "--no-legend", "--no-pager", "--plain"],
        "ports": ["ss", "-H", "-lntu"],
    }
    sections = {}
    for name, command in commands.items():
        try:
            lines = records(command)
            if name == "packages":
                lines = [line.split("\t", 1)[1] for line in lines if line.startswith("ii ")]
            elif name == "services":
                lines = [line.split()[0] for line in lines]
            else:
                lines = [f"{parts[0]} {parts[4]}" for parts in map(str.split, lines)]
            items = sorted(set(lines))
            encoded = json.dumps(items, ensure_ascii=True).encode()
            section = {"count": len(items), "sha256": hashlib.sha256(encoded).hexdigest()}
            if len(encoded) <= {"packages": 40000, "services": 6000, "ports": 6000}[name]:
                section["items"] = items
            sections[name] = section
        except (OSError, subprocess.SubprocessError, IndexError, UnicodeError):
            sections[name] = {"status": "unavailable"}
    return sections
