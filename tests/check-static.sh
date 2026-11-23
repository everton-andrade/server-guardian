#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname "$0")/.."
printf '[static] Bash syntax...\n'
for path in provisioning/*.sh provisioning/lib/*.sh; do
  bash -n "$path"
done
printf '[static] Ruby syntax...\n'
ruby -c Vagrantfile
printf '[static] Python syntax/tests...\n'
python3 -m py_compile provisioning/config_edit.py tests/test_config_edit.py
python3 -m unittest discover -s tests -v
printf '[static] Trust anchor manifest...\n'
(cd provisioning/assets && sha256sum -c root.ds.sha256)
printf '[static] PASS\n'
