#!/usr/bin/env bash
# Run on the HOST, in the same directory as this script.
set -Eeuo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
case "${1:-}" in
  up)
    vagrant up
    python3 tools/lab.py bootstrap
    python3 tools/lab.py audit
    ;;
  bootstrap)
    python3 tools/lab.py bootstrap
    ;;
  audit)
    python3 tools/lab.py audit
    ;;
  security-test)
    bash tests/run-stage1.sh
    ;;
  security-remote)
    cd sg-module00-controller-agent-v0.1
    ../.controller-venv/bin/python ../tools/remote_security.py
    ;;
  security-reboot)
    cd sg-module00-controller-agent-v0.1
    ../.controller-venv/bin/python ../tools/reboot_replay.py
    ;;
  security-concurrency)
    cd sg-module00-controller-agent-v0.1
    ../.controller-venv/bin/python ../tools/concurrency_security.py
    ;;
  security-transport)
    cd sg-module00-controller-agent-v0.1
    ../.controller-venv/bin/python ../tools/transport_evidence.py
    ;;
  security-governance)
    cd sg-module00-controller-agent-v0.1
    ../.controller-venv/bin/python ../tools/governance_security.py
    ;;
  security-keys)
    cd sg-module00-controller-agent-v0.1
    ../.controller-venv/bin/python ../tools/key_governance.py
    ;;
  security-keys-verify)
    cd sg-module00-controller-agent-v0.1
    ../.controller-venv/bin/python ../tools/key_governance.py --verify-only
    ;;
  security-manifest)
    cd sg-module00-controller-agent-v0.1
    ../.controller-venv/bin/python ../tools/manifest_security.py
    ;;
  security-orchestration)
    cd sg-module00-controller-agent-v0.1
    ../.controller-venv/bin/python ../tools/stage9_10_lab.py
    ;;
  orchestration-unresolved)
    cd sg-module00-controller-agent-v0.1
    ../.controller-venv/bin/python ../tools/stage9_10_lab.py --unresolved
    ;;
  security-transactions)
    python3 tools/stage11_12_lab.py
    ;;
  security-boundaries)
    .controller-venv/bin/python tools/stage13_14_lab.py
    ;;
  acceptance)
    .controller-venv/bin/python tools/stage15_acceptance.py
    ;;
  acceptance-verify)
    .controller-venv/bin/python tools/stage15_acceptance.py --verify
    ;;
  p1-bootstrap)
    .controller-venv/bin/python tools/p1_lab.py bootstrap
    ;;
  p1-verify)
    .controller-venv/bin/python tools/p1_lab.py verify
    ;;
  p2-fixture-test)
    .controller-venv/bin/python tools/p2_remote_acceptance.py
    ;;
  p2-crash-unit)
    .controller-venv/bin/python -m pytest -q tests/test_p2_crash.py
    ;;
  p2-crash-test)
    vagrant rsync
    vagrant ssh -c 'sudo install -o root -g root -m 0600 /vagrant/tools/p2_crash_worker.py /opt/server-guardian/p2-broker/p2_crash_worker.py'
    .controller-venv/bin/python tools/p2_crash_acceptance.py
    ;;
  p2-contract-test)
    .controller-venv/bin/python -m pytest -q tests/test_p2_contract_gate.py
    ;;
  p2-recovery-test)
    .controller-venv/bin/python tools/p2_recovery_acceptance.py
    ;;
  p2-recovery-reboot)
    .controller-venv/bin/python tools/p2_recovery_acceptance.py --reboot
    ;;
  p2-agent-test)
    .controller-venv/bin/python tools/p2_agent_acceptance.py
    ;;
  p2-socket-test)
    .controller-venv/bin/python tools/p2_socket_acceptance.py
    ;;
  p2-signed-test)
    .controller-venv/bin/python tools/p2_signed_acceptance.py
    ;;
  p2-broker-test)
    .controller-venv/bin/python tools/p2_broker_acceptance.py
    ;;
  provision)
    vagrant provision
    python3 tools/lab.py bootstrap
    python3 tools/lab.py audit
    ;;
  *)
    printf 'Usage: %s {up|bootstrap|audit|provision|security-test|security-remote|security-reboot|security-concurrency|security-transport|security-governance|security-keys|security-keys-verify|security-manifest|security-orchestration|orchestration-unresolved|security-transactions|security-boundaries|acceptance|acceptance-verify|p1-bootstrap|p1-verify|p2-fixture-test|p2-broker-test|p2-signed-test|p2-socket-test|p2-agent-test|p2-recovery-test|p2-recovery-reboot|p2-contract-test|p2-crash-unit|p2-crash-test}\n' "$0" >&2
    exit 2
    ;;
esac
