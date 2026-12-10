# Debian 13 GNOME — homologação funcional 0.4.0-dev.6

**Resultado: aprovado no escopo desta VM, com limitações documentadas.** Execução iniciada em 09/12/2026 e finalizada em 10/12/2026 UTC. Uma única VM Debian foi reutilizada e desligada ao concluir. Nenhuma VM Ubuntu foi restaurada.

O código do produto não precisou ser alterado nesta rodada. A instalação, os testes e os relatórios usaram o runtime `68e1e42d8a78046d609ff6a795c87c85b2e15e50e28e468636087650cf621bba`, versão **0.4.0-dev.6**, catálogo **1.2.0**, fonte `b3d7b558a8379ed1a47d5978f311fdfc7f8454dc`. Os documentos desta homologação não alteram essa identidade de runtime.

## O que passou

| Verificação | Resultado observado |
|---|---|
| Plataforma | Debian 13.8, GNOME Shell 48.7, Wayland, kernel 6.12.118+deb13-amd64, `graphical.target` |
| Instalação e atualização | Controller e Agent atualizados; ativação do rollback do programa e reinstalação da candidata em ambos os papéis; broker com o runtime esperado |
| Identidades | Os cinco arquivos privados de identidade/política selecionados pelo ensaio conservaram seus hashes; não foram publicados |
| Hardening | Cinco controles aplicados, revertidos e reaplicados por SSH com broker privilegiado e recibos assinados |
| Reinicialização | Três reboots reais, quatro boot IDs distintos; persistência após atualização/reaplicação e restauração após rollback confirmadas |
| Recibos | 35 recibos de controle conferidos novamente, incluindo assinatura do broker, assinatura do Controller e vínculos de requisição/controle |
| API de referência | 28 verificações HTTP/PostgreSQL: sete antes do ciclo e sete após cada reboot |
| SaaS CLI | 25 verificações em 66 comandos, executadas no Python 3.13.5 da VM; contas, isolamento, grupos, relatórios e restauração isolada do estado |
| Desktop | Duas rodadas com usuário comum UID 1001: editor aberto pela sessão GNOME, digitação, salvamento e leitura exata do arquivo |
| Painel | Login real como leitor, painel de frota e navegação para a central de eventos no Epiphany, com perfil isolado e sandbox padrão |
| Aplicações | Ambiente Python, git, compilador C, gdb em processo do próprio usuário, arquivos, hardlinks/FIFOs próprios, NetworkManager, DNS e API local |
| Impressão e áudio | Trabalho CUPS convertido em PDF; duas capturas de saída emulada com tom de 1 kHz confirmado após desligar a VM |
| Relatório humano | HTML atual gerado sem sudo e aberto no navegador GNOME; título, situação da máquina e avisos conferidos visualmente |
| Agent real | Nova conexão sem multiplexação, host key fixada, resposta e manifesto verificados; inventário ampliado retornado pelo Agent instalado |
| Diagnóstico administrativo | `sshd -t` válido e `sshd -T -C` com contexto explícito; journal de boot anterior visível após os reboots |
| Encerramento | Desligamento normal; `qemu-img check` com zero erros; checkpoint privado preservado e leitores de arquivos da bancada encerrados |

Os cinco controles são `SG-03-DMESG`, `SG-03-FIFOS`, `SG-03-HARDLINKS`, `SG-03-KPTR` e `SG-03-SUID-DUMPS`. A VM inicial já continha esses controles aprovados pela versão anterior. Este ensaio verifica a atualização e o ciclo agregado de restauração/reaplicação sobre essa máquina avançada; não equivale a testar cada controle isoladamente numa máquina limpa.

Os testes da API cobrem disponibilidade, dados e idempotência, isolamento, pagamentos concorrentes, falhas/timeout/nova tentativa, webhook/estorno e invariantes SQL. São uma aplicação de referência com PostgreSQL real e pagamentos simulados, sem banco ou API de cliente.

Os testes SaaS de grupos usam Agents em processos locais separados dentro da VM. O teste adicional de SSH real usa uma máquina. Isso não transforma a rodada em homologação de uma frota distribuída ou de um SaaS público.

## Ajustes da bancada e problemas encontrados

1. **Lançador do Agent antigo:** a chave usa comando SSH fixo. O `export SG_FLEET_INVENTORY=1` enviado pelo cliente não era executado e retornava somente inventário básico. O lançador privado existente recebeu a variável estática antes do mesmo `exec`; a cópia anterior foi guardada. O novo teste real retornou as seis seções ampliadas. Chaves, identidade, `restrict` e verificação de host foram preservados. Consulte [a orientação para comandos fixos](../../saas/OPERACOES.md#agent-com-comando-ssh-fixo).
2. **Sessão inicial bloqueada por inatividade:** o auxiliar esperava a tela GDM, mas a imagem retomou uma sessão já bloqueada. A tela foi inspecionada e a conta descartável da bancada foi desbloqueada pelo formulário real. A falha original foi preservada; somente a etapa gráfica foi retomada. O bloqueio de tela permaneceu habilitado. A alteração temporária de repetição de teclas do teclado virtual foi revertida nas duas rodadas.
3. **P3 — apresentação de dado ausente:** o HTML mostra `None` nas contagens de atualizações indisponíveis. A página continua indicando atenção e dados não confirmados. Recomenda-se trocar por “não confirmado” em um bloco posterior, com teste de renderização. Esta rodada não alterou o runtime para corrigir apresentação.
4. **Alerta conservador de PAM:** o inventário recusou seguir o symlink de `/etc/pam.d/gdm-smartcard`. Isso gerou cobertura parcial/alerta de arquivo crítico. Não foi comprovada uma permissão insegura; o destino do link precisa de análise específica antes de mudar a regra.
5. **Empacotamento das evidências:** a primeira conferência arquivada omitiu a identidade pública do Controller exigida pelo verificador e foi recusada. A exportação foi corrigida para usar a identidade e o vínculo da requisição, mantendo o verificador existente; os 35 recibos passaram. Não houve mudança na autorização ou criptografia do produto.

## Diagnóstico correto não significa sistema sem pendências

O usuário comum não consegue ler todas as configurações de SSH/sudo. O relatório mantém esses resultados parciais. Com acesso administrativo, a configuração efetiva de SSH foi observada, mas ainda apontou login root permitido por chave e sudo sem senha na bancada cloud. Não alteramos SSH ou sudoers durante esta homologação.

No transporte do Agent, os inventários de acesso e integridade indicaram truncamento e estado parcial. As portas foram observadas, enquanto a contagem de atualizações ficou indisponível. Ausência de contagem, de vínculo de processo ou de dados completos não é aprovação de segurança. O journal de boot anterior estava visível; isso não comprova que todos os logs ou aplicações foram preservados.

## Limites da aprovação

- Hardware emulado e imagem cloud com GNOME já instalada; não foi uma instalação nova pela ISO Desktop nem homologação do PC físico do proprietário.
- Não certifica GPU, Wi-Fi, Bluetooth, microfone, alto-falante ou impressora física. A captura de áudio contém somente o tom sintético da bancada.
- Perfil novo do Epiphany para o painel; estabilidade de sessões com várias abas restauradas continua fora do escopo.
- Os três modos de campanha e seus ensaios anteriores continuam históricos. Não repetimos três campanhas completas nem acrescentamos nova pontuação Lynis/CIS/USG.
- O rollback do programa ativou a versão anterior e reinstalou a candidata. Não houve nova campanha gráfica completa executada no código antigo.
- A restauração SaaS cobre SQLite e workspaces próprios em destino isolado; não é restauração de todos os bancos, arquivos e serviços de um cliente.
- O painel web existente e o relatório HTML funcionam; cadastro inicial de confiança e operações ainda exigem terminal/administração. Não existe instalador gráfico completo nem portal SaaS público implantado.
- Uma nova consulta assinada ao Agent não comprova console alternativo ou recuperação administrativa e não autoriza mudar SSH.

A regressão anterior de **1.878 testes aprovados e três skips** continua associada ao mesmo código: o fingerprint e o runtime foram conferidos sem mudanças. Ela foi reutilizada, não recontada como nova execução nativa. Os skips e limites permanecem no [relatório dessa regressão](../access-integrity-20261209/RESULTADOS.md).

## Arquivos e próximo passo

[Resultado para automação](resultado.json), [evidências públicas](evidencias/), [captura do relatório atual](evidencias/screenshots/dev6-current-human-report.png) e `SHA256SUMS` acompanham este documento. Chaves privadas, senhas, bancos, discos e dados completos de contas/arquivos da VM não fazem parte da entrega.

Para testar no PC, siga [o primeiro ciclo em uma máquina](../../TESTE-UMA-MAQUINA.md). A preparação de bancada não cria usuário ou senha padrão no produto.

**Próximo sistema: Debian 13 CLI mínimo com a mesma dev.6.** Os comandos CLI já passaram dentro desta VM gráfica, mas a homologação de uma imagem CLI mínima atual continua separada. Ubuntu permanece pausado. Não houve envio ao GitHub nesta rodada.
