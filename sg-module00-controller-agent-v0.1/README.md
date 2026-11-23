# Server Guardian — Module 00 Controller/Agent laboratory v0.1

This is a **read-only, lab-only proof of concept**, not a production-ready
hardening Agent. No firewall, SSH configuration, root permissions, backups,
rollback or module 01–07 source files are changed. It reuses an *unchanged copy*
of `server_guardian_core` contracts v0.2, alongside isolated `sg00` code.

## Security properties implemented

- Controller and Agent have distinct Ed25519 application keys.
- The Agent trusts one explicitly enrolled Controller (`audit` only).
- Authenticated, bounded JSON request/response envelopes, canonicalized using
  the existing contracts, checked request ID, signed response.
- Per-Agent SQLite replay registry persists across process restarts.
- Agent supports **only** `audit` with empty parameters and profile `general`.
- One-shot process through OpenSSH with pinned SSH host key and fixed command.
- Local state and private keys are outside `/vagrant`, mode 0700/0600.

## Important limitations

- The lab runs the Agent under the ordinary `vagrant` account, NOT a dedicated
  restricted service account or forced-command SSH key. Do not treat this as
  zero-trust remote code execution containment. SSH access to `vagrant` grants
  broader capabilities than this application API.
- Controller enrollment is explicit but does not yet support revocation,
  multiple Controllers, key rotation or permission scopes.
- The inventory collector is a read-only placeholder for Module 02.
- SQLite/JSON logs are not externally anchored. Authentication/replay are tested
  in unit tests; full integration must be verified in your Vagrant machine.
- No hardening, backup, transactional apply, rollback or service management.
- SSH public-host-key enrollment below is a **lab trust bootstrap**. Verify the
  fingerprint via Vagrant's existing local bootstrap before accepting it.

## Layout and installation (from the HOST running Vagrant)

Keep this folder NEXT TO `Vagrantfile` (under its rsync shared folder):

```
server-guardian-vagrant-v0.2.0/
  Vagrantfile
  provisioning/
  sg-module00-controller-agent-v0.1/
```

From the Vagrant project directory:

```bash
vagrant rsync
vagrant ssh -c 'python3 -m venv /home/vagrant/.sg00-venv'
vagrant ssh -c '/home/vagrant/.sg00-venv/bin/pip install /vagrant/sg-module00-controller-agent-v0.1'
```

On the HOST, create an isolated Controller environment (Python >=3.10):

```bash
cd sg-module00-controller-agent-v0.1
python3 -m venv .venv
.venv/bin/pip install -e '.[test]'
.venv/bin/python -m pytest -q
.venv/bin/python -m sg00.provision controller-init --state "$HOME/.local/state/sg00-controller"
mkdir -p bootstrap
cp "$HOME/.local/state/sg00-controller/identity.json" bootstrap/controller-public.json
cd ..
vagrant rsync
```

On the HOST, initialize Agent (never put private keys in `/vagrant`):

```bash
vagrant ssh -c '/home/vagrant/.sg00-venv/bin/python -m sg00.provision agent-init --state /home/vagrant/.local/state/server-guardian-agent --controller-public /vagrant/sg-module00-controller-agent-v0.1/bootstrap/controller-public.json'
```

Export Agent public identity (on HOST):

```bash
vagrant ssh -c 'cat /home/vagrant/.local/state/server-guardian-agent/identity.json' > sg-module00-controller-agent-v0.1/bootstrap/agent-public.json
```

**Pin the host SSH key**. From HOST, in Vagrant project directory:

```bash
vagrant ssh-config > sg-module00-controller-agent-v0.1/bootstrap/ssh_config
vagrant ssh -c 'ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub'
ssh-keyscan -t ed25519 -p 22 192.168.121.242 > sg-module00-controller-agent-v0.1/bootstrap/known_hosts
ssh-keygen -lf sg-module00-controller-agent-v0.1/bootstrap/known_hosts
```

Replace `192.168.121.242` and `22` with **HostName** and **Port** from the
newly generated `bootstrap/ssh_config`. Only proceed when the fingerprint from
`ssh-keyscan` matches the fingerprint obtained through the `vagrant ssh`
bootstrap channel. Do NOT skip the comparison. SSH will override Vagrant's
insecure default `StrictHostKeyChecking no` with `yes` and its `/dev/null`
known-hosts path with the pinned file.

**Run Controller from HOST** (inside the module folder):

```bash
.venv/bin/python -m sg00.controller \
  --state "$HOME/.local/state/sg00-controller" \
  --ssh-config bootstrap/ssh_config \
  --known-hosts bootstrap/known_hosts \
  --agent-public bootstrap/agent-public.json
```

The result is one signed JSON response with real distribution, version,
kernel, architecture, hostname and codename.

## Validation

```bash
.venv/bin/python -m pytest -q
vagrant reload --no-provision
# Run the Controller again after restart. Its replay database is persistent.
```

**Do not run `vagrant destroy` on your reference VM.** The identities here are
separate from the Vagrant SSH key and never shipped with the ZIP.
