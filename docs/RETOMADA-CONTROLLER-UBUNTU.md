# Ponto de retomada — 23/11/2026

Operador preparando VM Ubuntu Server 24.04 amd64 para Controller no PC. Host informado: Debian 13; virtualizador recomendado KVM/libvirt/virt-manager. Sugestão: 2 CPUs, 4GB RAM, disco virtual 30GB, NAT sem encaminhamento de portas. Instalação ainda não confirmada.

Identificação combinada: nome Operador de Testes, hostname sg-controller, usuário sgoperador. Senha inicial fraca foi proposta apenas no laboratório; não registrar senha em documentação pública nem Git. Senha forte futura nunca deve ser enviada ao chat. Retomar confirmando cat /etc/os-release e ip -br address da VM; depois atualização, snapshot limpo, instalação do Controller e USG por fluxo privado Ubuntu Pro.

VM nova NÃO herda índice86. VM histórica noble86 permanece desligada no ambiente, não exportada ao PC; é baseline de SO com serviços de laboratório, não prova de Controller de produção instalado. USG oficial ainda NÃO executado: sem pacote/vínculoPro e falha de rede ao consultar Canonical na pré-auditoria. Conta Ubuntu criada; vínculo na VM não confirmado.

GitHub privado everton-andrade/server-guardian: PR1 branch import/qualified-ubuntu-baseline, commit remoto18e392f9afc62363d6d4c4dd0025964b835adbfa, base localc197d97d920afb62ca8f569839af3aeacdbd0980. Merge/Actions/Release não confirmados. Operador solicitou instalação e documentação muito mais simples, próxima a one-liner.

Cinco controles sysctl qualificados e25 experimentais bloqueados. Novo bloco: preparar recomendações gerais USG/CIS para Ubuntu Controller; não inventar falhas/IDs ou nota CIS antes de auditar perfil disponível. Preservar DNSSEC, Ed25519, autorização, replay, evidências, journal, rollback e confirmação após reboot. Não aplicar usg fix indiscriminado. Troca de senha e política de senhas são ensaios diferentes.
