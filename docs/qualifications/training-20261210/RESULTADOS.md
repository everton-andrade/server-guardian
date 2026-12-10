# Treinamento contínuo — validação local 0.4.0-dev.7

**Etapas 1–7 implementadas e validadas localmente. Etapa 8 preparada, aguardando o piloto real.** Não houve envio a funcionários, cadastro em provedor, publicação de serviço ou ativação de timer nesta rodada.

Runtime: `2e18aabed60c48cf23dd718168b28f6f1c945954a02d627b0d15673f3a96cb8a`. A versão é de desenvolvimento e não herda automaticamente a homologação nativa da dev.6.

## Resultado por etapa

| Etapa | Entrega e evidência |
|---|---|
| 1. Contrato e isolamento | Schema SQLite aditivo, participantes separados de máquinas/usuários, papéis SaaS existentes, limites por cliente e aprovação do público/modelo/transporte/agendamento |
| 2. Ciclo CLI | 13 verificações em 22 comandos reais: campanha, grupo selecionado, aprovação, captura, reforço, relato, atendimento, exportação e recuperação |
| 3. Confiabilidade | Reinício sem duplicar captura; recuperação de envio local interrompido; SMTP incerto sem reenvio automático; fila persistente, recorrência, janela, pausa, cancelamento e limites |
| 4. Métricas e privacidade | GET de scanner não vira interação; nonce de formulário de uso único; relatórios agregados; dados individuais restritos; exclusão de registros/capturas e retenção por comando |
| 5. Exercício e reforço | Mensagem educativa e triagem de alerta, explicação, questão de reforço, relato e registro de atendimento; nenhum incidente de produção fabricado |
| 6. Validação CLI e recuperação | Regressão completa antes da interface; restauração real em cópia isolada; ensaio posterior com código dev.6 → dev.7 → dev.6 → dev.7 sobre o mesmo estado |
| 7. Interface | 11 verificações no navegador: login, formulários, prévia, aprovação, caixa local, participante em contexto separado, aprendizado, relato, atendimento, relatório e pausa |
| 8. Piloto real | Adaptador SMTP STARTTLS/autenticado e contrato de proxy HTTPS preparados. Faltam domínio/provedor/caixas autorizadas, TLS público, regras de privacidade e piloto de entrega em infraestrutura real |

As treze camadas de pessoas/governança continuam no [roteiro](../../saas/PROXIMO-BLOCO-PESSOAS.md). O bloco entregue automatiza o MVP de treinamento; não implementa, por exemplo, contratação, desligamento em todos os provedores ou gestão completa de terceiros.

## Verificações finais

- **1.919 testes passaram, zero falhas e três skips conhecidos**, em 47,686 segundos no executor Python 3.12. Os 40 casos do novo módulo estão incluídos nessa contagem; não devem ser somados novamente.
- **CLI:** 13 verificações, 22 subprocessos reais, Python 3.13.5 do Debian userland.
- **Navegador:** 11 verificações, duas sessões isoladas de administrador/participante e capturas reais da interface. Exportação HTML/JSON sem tokens de exercício.
- **Atualização/retorno:** seis verificações em 11 comandos, executando o código anterior e atual em processos separados. Contas e mensagens foram preservadas; o novo worker não duplicou a captura. Não é ensaio do instalador de pacotes nem rollback do sistema operacional.
- **Python Debian:** o comando de demonstração criou credenciais privadas aleatórias; o servidor iniciou; login por formulário e painel autenticado passaram em processo Python 3.13.5.
- **SMTP:** teste de rede local com STARTTLS, certificado validado por CA de laboratório, autenticação e submissão real a uma fixture. Nenhuma caixa externa foi usada. O certificado/chave da fixture não foi exportado.
- **Timer:** calendário de 15 minutos interpretado pelo systemd-analyze. Os modelos não foram instalados, ativados ou testados após reboot.
- **Base preservada:** broker, sysctl persistente, Ed25519, identidades e código de autenticação/armazenamento de contas ficaram byte a byte iguais à base indicada em `evidencias/protected-code.json`.

Os três skips são os limites anteriores de coleção das dependências da API de laboratório e de propriedade root no ensaio de procfs. Os nomes e motivos exatos estão em [resultado.json](resultado.json). Não foram tratados como aprovação.

## Segurança e comportamento observado

A aprovação congela público, texto, modo local/SMTP e rodadas. Alterar o grupo antes de aprovar invalida o hash; incluir uma pessoa depois não expande a campanha. Um worker SMTP não transforma uma campanha local em envio real.

A captura padrão aceita somente `.test`/`.invalid`. SMTP exige arquivo privado explicitamente habilitado, remetente e lista de destinatários autorizados. As referências de autorização e DNS no arquivo são declarações: o comando de conferência não simula verificação externa nem envia mensagens.

Uma visita de link pode ser automática. Uma ação explícita não comprova identidade humana. A aceitação SMTP não confirma entrega ou leitura. Esses limites aparecem nos relatórios; não há ranking público ou nota universal. A comparação verifica público, modelo, tipo, transporte, janela e rodadas; se diferirem, não calcula deltas. Fila aberta gera comparação provisória. Condições externas continuam dependendo de análise humana.

O e-mail orienta a usar o canal de segurança já conhecido para suspeitas reais. O botão da página registra o exercício após a abertura; a integração com a caixa de relatos da empresa e com Gmail/Outlook ainda não existe. Não coletamos credenciais dos participantes. O login administrativo reutiliza a autenticação SaaS existente.

O portal fica em loopback. A origem pública opcional aceita somente exercícios do cliente e do domínio configurados; login, relatórios e administração são recusados nessa origem. Foi testado o contrato Host/Origin em loopback, sem comprovar um proxy/certificado público. Produção ainda precisa de TLS, disponibilidade, limites de requisições e operação do provedor devidamente validados.

## Falhas encontradas e corrigidas

1. A documentação gerada ficou desatualizada após mudanças no CLI; foi regenerada e conferida. Nenhum verificador foi removido.
2. A primeira automação leu o MIME bruto de uma mensagem com quoted-printable; passou a decodificar o conteúdo corretamente, mantendo a verificação do link.
3. O login real do navegador enviou `Origin: null` por interação com a política de referência inicial. A política passou a transmitir somente a origem, preservando a rejeição a POST de origem diferente e sem revelar o token no caminho da referência.
4. Rótulos de formulários apontavam para IDs repetidos. Os controles receberam IDs distintos; a navegação por rótulo e o ciclo com o nome exato da campanha passaram.
5. A expectativa de impacto transitivo do catálogo precisou incluir os dois novos componentes. Todos os componentes anteriores e os testes de segurança obrigatórios foram mantidos.

Os logs das tentativas anteriores permanecem no ambiente privado. As evidências públicas selecionadas correspondem ao runtime final aprovado, sem dumps de páginas contendo capacidades ou credenciais.

## Limites da entrega

Não iniciamos VMs. O teste de navegador foi headless, dentro do container, com sandbox próprio do Chromium desabilitado porque as tentativas com sandbox não estavam disponíveis nessa bancada. Essa configuração está registrada em `evidencias/browser.json`; nenhum parâmetro de hardening do host/produto foi alterado. Não equivale a navegador padrão no Debian GNOME ou certificação de hardware.

A restauração é um ensaio em cópia temporária, com limites explícitos, sem sobrescrever o estado ativo ou reenviar e-mails. Não substitui serviço de backup, recuperação de aplicações externas, armazenamento de longo prazo ou ensaio nativo de reboot. A exclusão é lógica e não apaga backups externos ou vestígios forenses.

O módulo não entrega portal SaaS público, cobrança automática, webhook/bounce de provedor, garantia de entrega, treinamento completo de todos os cargos, importação automática de relatos corporativos ou suporte homologado a grandes volumes. A conta que possui o estado do serviço é confiável; o arquivo de demonstração contém senhas reais somente para o laboratório privado recém-criado e não deve ser compartilhado.

## Usar e continuar

Na pasta do código:

```bash
python3 guardian-training-demo.py --output "$HOME/guardian-treinamento-demo-001" --serve
```

Siga [o guia completo](../../saas/TREINAMENTO.md). Os resultados de teste usam pessoas e endereços fictícios. Não existem senhas padrão no código ou nos arquivos públicos.

O próximo passo comercial é o **piloto real restrito**, após fornecer infraestrutura e autorizações. A próxima homologação de sistema continua **Debian 13 CLI mínimo**, seguida do GUI no mesmo runtime. Ubuntu permanece pausado. Nenhum envio ao GitHub nesta rodada.
