# Validação do controle de hardlinks

O Controller enviou por SSH requisições Ed25519 ao broker instalado em VMs x86_64 independentes. O controle altera fs.protected_hardlinks em tempo de execução.

| Máquina | Lynis antes | Aplicado | Após rollback | Valor observado |
| --- | ---: | ---: | ---: | --- |
| Ubuntu 22.04.5 LTS | 65 | 66 | 65 | 0 → 1 → 0 |
| Debian 13 | 66 | 66 | 66 | 0 → 1 → 0 |
| Ubuntu 24.04.5 LTS | — | — | — | 1 → 1 → 1 |

As imagens inicializaram com a proteção ativa. Nas duas primeiras VMs descartáveis, o laboratório definiu o valor inicial em 0 para exercitar a mudança real. O Lynis 3.1.6 confirmou a correção do item KRNL-6000 nos dois casos. O acesso aos espelhos APT falhou durante as auditorias, limitando a avaliação de atualizações disponíveis. No Ubuntu 24.04 o teste cobriu instalação, inscrição, operação já conforme e rollback.

## Recuperação e continuidade

No Ubuntu 22.04 e no Debian 13, uma interrupção injetada logo após a escrita no kernel deixou a transação em preparing. O broker recusou a repetição da mesma requisição assinada. Um rollback com nova autorização recuperou o valor 0. Após reiniciar a VM, o valor de fábrica voltou a 1 e o broker recusou o backup do boot anterior.

Em um segundo ciclo, uma API HTTP local consultou um registro de um banco SQLite. Antes da aplicação, depois da aplicação e depois da restauração, o endpoint retornou 200 com o registro esperado, o PID do serviço permaneceu o mesmo e PRAGMA integrity_check retornou ok. A cobertura é dessa aplicação de laboratório. Compatibilidade com aplicações de terceiros requer testes dos contratos de cada uma.

## Conferência independente

A pasta evidencias contém os recibos, as identidades públicas usadas nos testes, os extratos das auditorias e os hashes dos relatórios Lynis integrais. Os arquivos de texto são observações do laboratório. A assinatura de cada recibo autentica o pedido e o resultado registrado pelo broker.

Na raiz extraída e com o sg-hardlinks instalado, execute:

```bash
cd hardening/evidencias
sg-hardlinks verify ubuntu-recovered.json --pin ubuntu-pin.json --controller controller-public.json
sg-hardlinks verify debian-postboot.json --pin debian-pin.json --controller controller-public.json
```

A suíte de regressão passou em Python 3.10, 3.12 e 3.13 com 1.252 testes aprovados e um ignorado em cada execução. A verificação de atualização também passou com versões mistas, evidência anterior, proteção contra replay e recuperação de fixture. A medição do índice cobre as versões, imagens e perfil descritos na tabela.
