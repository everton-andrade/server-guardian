#!/usr/bin/env bash
# Historical evidence only. Does not approve the current runtime or boot a VM.
set -euo pipefail
archive=${1:?Informe a pasta de arquivo com release/artifacts e release/downloads}
archive=$(realpath "$archive")
root=$(cd "$(dirname "$0")/.." && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$root"
export PYTHONPATH="$root:$root/tools:$root/sg-module00-controller-agent-v0.1${PYTHONPATH:+:$PYTHONPATH}"
(cd "$archive/release/artifacts" && sha256sum --check --quiet SHA256SUMS)
(cd "$archive/release/downloads" && sha256sum --check --quiet SHA256SUMS)
source1="$archive/release/artifacts/server-guardian-sg-base-20261201-01.zip"
source3="$archive/release/artifacts/server-guardian-sg-base-20261203-docs1.zip"
python docs/qualifications/debian13-desktop-20261202/verificar-evidencias.py docs/qualifications/debian13-desktop-20261202/evidencias --project-root . --source "$source1"
python docs/qualifications/debian13-cli-20261130/verificar-evidencias.py docs/qualifications/debian13-cli-20261130/evidencias --project-root .
python docs/qualifications/debian13-cli-20261202/verificar-evidencias.py docs/qualifications/debian13-cli-20261202/evidencias --project-root . --source "$source1"
python docs/qualifications/debian13-cli-20261202/testar-adulteracoes.py --project-root . --source "$source1" --output "$work/debian-cli-negative.json"
python docs/qualifications/ubuntu2404-server-20261203/verificar-evidencias.py docs/qualifications/ubuntu2404-server-20261203/evidencias --source "$source3" --project .
python docs/qualifications/ubuntu2404-desktop-20261203/verificar-evidencias.py docs/qualifications/ubuntu2404-desktop-20261203/evidencias --source "$source3" --project .
python -m lab.verify_parity release/acceptance-results/evidence --source "$archive/release/artifacts/server-guardian-sg-base-20261203-parity1.zip" --allow-pending
