"""Read-only native platform checks; never install or weaken a DNS policy."""

import argparse
import json
import platform
from pathlib import Path
import shutil
import subprocess
import sys

SUPPORTED = frozenset({("ubuntu", "22.04"), ("ubuntu", "24.04"), ("debian", "13"),
                       ("rocky", "10.3")})


def rocky_security():
    """Read native policy without changing it; missing evidence is not a pass."""
    values = {}
    for name, command in (("selinux", ["getenforce"]),
                          ("crypto_policy", ["update-crypto-policies", "--show"])):
        try:
            result = subprocess.run(command, capture_output=True, text=True, timeout=5)
            values[name] = result.stdout.strip() if result.returncode == 0 else "unknown"
        except (OSError, subprocess.TimeoutExpired):
            values[name] = "unknown"
    values["requirements_met"] = (values["selinux"] == "Enforcing"
                                   and values["crypto_policy"] == "DEFAULT")
    values["changed"] = False
    values["scope"] = "Five sysctl controls only; FIPS and native firewall not qualified"
    return values


def inspect(verify_dns=False):
    release = platform.freedesktop_os_release()
    identity = (release.get("ID"), release.get("VERSION_ID"))
    result = dict(
        schema_version=1,
        distribution=identity[0], version=identity[1],
        python=platform.python_version(),
        runtime_compatible=sys.version_info >= (3, 10),
        declared_platform=identity in SUPPORTED,
        qualification="Requires real operation evidence; this check is not homologation",
        usg="ubuntu_only" if identity[0] == "ubuntu" else "not_applicable",
        dns=dict(status="not_verified", changed=False),
    )
    if identity[0] == "rocky":
        result["native_security"] = rocky_security()
    if verify_dns:
        if not shutil.which("resolvectl"):
            result["dns"].update(status="blocked", reason="No systemd-resolved/resolvectl; existing resolver preserved. Qualify a native resolver setup before applying DNSSEC/DoT.")
        else:
            helper = Path(__file__).resolve().parents[1] / "provisioning/lib/common.sh"
            try:
                check = subprocess.run(
                    ["bash", "-c", 'source "$1"; sg_tls_check && sg_dns_check', "guardian-dns-check", str(helper)],
                    capture_output=True, text=True, timeout=90,
                )
                result["dns"].update(status="passed" if check.returncode == 0 else "failed", checks="Existing strict TLS certificate, DNSSEC positive/negative and encrypted transport checks")
            except subprocess.TimeoutExpired:
                result["dns"].update(status="failed", reason="Strict DNS check timed out; policy was not changed")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-dns", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result = inspect(args.verify_dns)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"{result['distribution']} {result['version']} · Python {result['python']}")
        print("Plataforma declarada:", "sim" if result["declared_platform"] else "não")
        print("Python compatível:", "sim" if result["runtime_compatible"] else "não")
        print("DNSSEC/DoT:", result["dns"]["status"])
        if "native_security" in result:
            security = result["native_security"]
            print("SELinux:", security["selinux"], "· Política criptográfica:", security["crypto_policy"])
            print("Escopo Rocky: cinco controles sysctl; FIPS e firewall nativo ainda não qualificados.")
        if result["dns"].get("reason"):
            print(result["dns"]["reason"])
        print("Este diagnóstico não altera o sistema nem comprova homologação.")
    return 0 if result["declared_platform"] and result["runtime_compatible"] and result.get("native_security", {}).get("requirements_met", True) and (not args.verify_dns or result["dns"]["status"] == "passed") else 2
