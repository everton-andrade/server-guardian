#!/usr/bin/env bash
set -euo pipefail
raiz=$(cd -- "$(dirname -- "$0")" && pwd)
if [[ ${1:-} == --help || ${1:-} == -h ]]; then
    cat <<'HELP'
Server Guardian · Debian 13
Sem opções                          Abrir o assistente local
--diagnostico                       Conferir este computador
--campanha --help                   Consultar modos e aprovações da frota
--laboratorio cli aplicar           Executar as etapas da campanha na VM CLI preparada
--laboratorio cli restaurar         Reverter as etapas registradas no journal
--laboratorio xfce pacotes          Atualizar os pacotes da referência XFCE
--laboratorio xfce aplicar          Aplicar a extensão sobre o perfil XFCE preparado
No XFCE, o host do laboratório restaura o checkpoint para desfazer o bloco.
HELP
    exit 0
fi
if [[ ${1:-} == --campanha ]]; then
    shift
    exec python3 "$raiz/guardian-executar.py" "$@"
fi
if [[ ${1:-} != --laboratorio ]]; then
    exec python3 "$raiz/companies/platform/sectors/interface/primeiro_teste.py" "$@"
fi
if [[ $# != 3 ]]; then
    echo 'Uso na VM preparada: guardian-iniciar.sh --laboratorio cli aplicar|restaurar ou --laboratorio xfce pacotes|aplicar' >&2
    exit 2
fi
case "$2/$3" in
    cli/aplicar) acao=apply ;;
    cli/restaurar) acao=rollback ;;
    xfce/aplicar) acao=apply ;;
    xfce/pacotes) acao=packages ;;
    *) echo 'Perfil ou operação inválida. No XFCE, restaure o checkpoint pelo host.' >&2; exit 2 ;;
esac
cd "$raiz"
[[ $(id -u) == 0 ]]
. /etc/os-release
[[ $ID == debian && $VERSION_ID == 13 ]]
systemd-detect-virt --quiet --vm
if [[ $3 != restaurar ]]; then
    systemctl is-active --quiet guardian-fixture
fi
if [[ $2 == cli ]]; then
    if [[ $3 == aplicar ]] && systemctl is-active --quiet display-manager; then
        echo 'A VM tem sessão gráfica. Use o perfil xfce.' >&2
        exit 2
    fi
    exec python3 companies/labs/sectors/validation/debian13/campanha.py --lab "$acao"
fi
systemctl is-active --quiet display-manager
pgrep -u tester -x xfce4-session >/dev/null
if [[ $acao == packages ]]; then
    # Conjunto medido na VM. O APT resolve as versões disponíveis nas fontes da bancada.
    pacotes=(apt-show-versions rkhunter libpam-pwquality libc-bin libc-l10n libc6
             libssl3t64 locales openssl openssl-provider-legacy)
    apt-get update --error-on=any
    apt-get --no-remove --no-install-recommends -s install "${pacotes[@]}"
    DEBIAN_FRONTEND=noninteractive apt-get --no-remove --no-install-recommends -y install "${pacotes[@]}"
    pendencias=$(dpkg --audit)
    if [[ -n $pendencias ]]; then
        printf '%s\n' "$pendencias" >&2
        exit 1
    fi
    exit 0
fi
sshd -t
python3 companies/labs/sectors/validation/debian13/ssh_root.py --lab
if ! sshd -t || ! systemctl reload ssh; then
    python3 companies/labs/sectors/validation/debian13/ssh_root.py --lab --rollback
    sshd -t && systemctl reload ssh
    exit 1
fi
for step in FILE-7524 ACCT-9628 ACCT-BOOT ACCT-BACKLOG; do
    python3 lab/ubuntu_report_trial.py --lab "$step"
done
if [[ -f /etc/crontab ]]; then
    python3 lab/ubuntu_report_trial.py --lab FILE-7524-CRONTAB
fi
if command -v rkhunter >/dev/null; then
    python3 lab/ubuntu_report_trial.py --lab HRDN-7230
    systemctl daemon-reload
    systemctl enable --now sg-rkhunter-check.timer
fi
update-grub
