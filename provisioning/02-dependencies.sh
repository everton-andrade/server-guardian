#!/usr/bin/env bash
set -Eeuo pipefail
umask 027
SG_STAGE=dependencies
# shellcheck source=provisioning/lib/common.sh
source /vagrant/provisioning/lib/common.sh
sg_require_root
sg_dns_check || sg_die 'Authenticated DNSSEC/DoT precondition failed.'
sg_tls_check || sg_die 'TLS endpoint verification failed.'
export DEBIAN_FRONTEND=noninteractive
apt-get update -o Acquire::Retries=1 \
  -o Acquire::http::Timeout=15 -o Acquire::https::Timeout=15
apt-get install -y --no-install-recommends \
  ca-certificates git python3 python3-venv python3-pip unzip dnsutils
sg_log 'PASS: dependencies installed.'
