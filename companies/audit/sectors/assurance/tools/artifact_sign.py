"""Sign release checksums using the existing SG00 identity implementation."""
import argparse
import hashlib
import json
from pathlib import Path

from p2_signed_policy import canonical
from sg00.identity import identity_create, read_public, sign, verify, write_new

DOMAIN = b"server-guardian/release-artifact/v1\0"


def attest(artifact, state, revision):
    document = dict(schema="sg.release-artifact.v1", artifact=artifact.name,
                    sha256=hashlib.sha256(artifact.read_bytes()).hexdigest(), revision=revision)
    return dict(document, signature=sign(DOMAIN + canonical(document), state))


def check(artifact, document, public):
    unsigned = dict(document)
    signature = unsigned.pop("signature")
    if (unsigned.get("schema") != "sg.release-artifact.v1" or unsigned.get("artifact") != artifact.name
            or unsigned.get("sha256") != hashlib.sha256(artifact.read_bytes()).hexdigest()
            or not verify(DOMAIN + canonical(unsigned), signature, public)):
        raise ValueError("Artifact signature, name or checksum mismatch")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init")
    init.add_argument("state", type=Path)
    s = sub.add_parser("sign")
    s.add_argument("artifact", type=Path)
    s.add_argument("--state", required=True, type=Path)
    s.add_argument("--revision", required=True)
    s.add_argument("--output", required=True, type=Path)
    v = sub.add_parser("verify")
    v.add_argument("artifact", type=Path)
    v.add_argument("--signature", required=True, type=Path)
    v.add_argument("--public", required=True, type=Path)
    args = p.parse_args()
    if args.command == "init":
        identity_create(args.state, "controller")
    elif args.command == "sign":
        write_new(args.output, json.dumps(attest(args.artifact,args.state,args.revision),indent=2).encode())
    else:
        check(args.artifact,json.loads(args.signature.read_text()),read_public(args.public,"controller"))
        print("Artifact verified")


if __name__ == "__main__":
    main()
