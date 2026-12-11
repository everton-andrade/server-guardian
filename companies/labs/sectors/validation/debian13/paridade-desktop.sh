#!/usr/bin/env bash
set -eu
[[ $# == 1 && $1 == --lab ]]
exec bash "$(dirname "$0")/../../../../../guardian-iniciar.sh" --laboratorio xfce aplicar
