# Contribuir com um controle de hardening

A família executável é sysctl inteiro, com escopo persistent ou runtime. O catálogo aprovado é instalado junto com o código do broker. Uma contribuição passa pelo validador e pela revisão antes de entrar numa versão.

## Caminho curto para quem contribui

Para um parâmetro inteiro reversível desta família, entregue uma declaração JSON e a justificativa dos riscos. O executor, a autorização, o backup, a repetição e a recuperação são compartilhados. Não copie scripts de aplicação ou rollback para cada controle. Código privilegiado novo é uma mudança do núcleo, revisada separadamente pelo mantenedor.

Na raiz do checkout, com python3 e python3-cryptography disponíveis, este exemplo cria um rascunho fora do catálogo instalado. Troque o identificador e o parâmetro pelo controle que pretende contribuir:

```bash
mkdir -p rascunhos
python3 tools/contribute_control.py new \
  --id SG-03-EXEMPLO --parameter fs.protected_symlinks --desired 1 \
  --risk medium --description 'Restringir seguimento inseguro de links simbólicos' \
  --rationale 'Revisar aplicações que usam links em diretórios compartilhados. Mudança runtime reversível.' \
  --output rascunhos/SG-03-EXEMPLO.json
python3 tools/contribute_control.py check rascunhos/SG-03-EXEMPLO.json
```

O comando não aplica nem instala o controle e não sobrescreve um arquivo existente. Confira versões de sistemas e condições no rascunho; a matriz do template é uma proposta, não uma homologação. Após a revisão da proposta, copie o JSON para controls/ com o mesmo nome. Execute o validador e a suíte comum indicados abaixo.

Para propor uma alteração em um controle existente, copie a declaração atual e aumente version. Compare com uma cópia do catálogo da versão publicada usando `check ARQUIVO --catalog CAMINHO_DO_CATALOGO_ANTERIOR`. O CI faz essa comparação com a base do pull request. Não reutilize o identificador para outro recurso. Outro controle para o mesmo parâmetro é recusado mesmo que peça o mesmo valor; atualize a declaração existente.

Na máquina a ser avaliada, `check ARQUIVO --sysctl-root /` também lê possíveis atribuições divergentes nos diretórios sysctl.d e em /etc/sysctl.conf. É uma inspeção de atribuições exatas, sem resolver precedência, curingas ou gerenciadores externos. Ela não corrige arquivos automaticamente. Reconcile diferenças com o responsável pela configuração; não prometa persistência para um controle runtime.

Copie templates/sysctl.json.example para SG-03-NOME.json no diretório controls. Preencha todos os campos. O identificador pertence ao módulo 03 e precisa ser único, assim como o parâmetro. version representa a versão semântica do controle. family é sysctl e scope pode ser persistent ou runtime. desired é um inteiro assinado de 32 bits. Informe versões exatas dos sistemas, riscos conhecidos e justificativa em rationale.

Os campos de metadados seguem o contrato SG00 existente. reversible e requires_backup devem ser true para esta família. conditions usa integer_parameter, verificado pela leitura real do kernel. editions contém free e paid para um controle gratuito, ou somente paid para um controle comercial. A licença nunca condiciona consulta, evidência ou recuperação.

Execute na raiz, dentro do ambiente Python do projeto:

```bash
export PYTHONPATH=.:tools:sg-module00-controller-agent-v0.1
python3 tools/controls_cli.py validate
python3 -m pytest -q --import-mode=importlib tests/test_control_runtime.py
```

O executor comum guarda o valor anterior antes da escrita, verifica a leitura posterior e mantém fases duráveis para recuperação. O mantenedor revisa se o parâmetro realmente permite restauração, inclusive quando o kernel impõe transições irreversíveis. A compatibilidade declarada exige evidências em VMs.

Contribuições que exigem arquivos, pacotes ou serviços precisam de um executor de família próprio com seus testes de backup, permissões, sintaxe, reinicialização e recuperação. O catálogo desta versão valida a família sysctl. Um comando shell não faz parte da declaração.

Envie um pull request com os resultados. O CI de contribuições valida metadados e testes sem segredos. O job privilegiado é reservado ao push revisado e à execução manual do mantenedor em runners descartáveis. A configuração de revisão obrigatória da branch é feita no repositório GitHub pelo proprietário.

Para integrar na release, acrescente homologation/ID-VERSAO.json com os recibos coletados pelo laboratório mantido. tools/validate_homologation.py confere as assinaturas contra homologation/trusted-lab.json e exige cobertura de todas as versões declaradas. O mantenedor controla o cadastro das identidades públicas do laboratório. A revisão dessas identidades faz parte da revisão do repositório.

```bash
python3 tools/validate_homologation.py
```

Os testes comuns são parametrizados pelo catálogo. O script lab/controls_acceptance.py percorre seus controles e guarda os recibos. Uma nova declaração comercial exige que o laboratório tenha a licença e o runtime SG08 provisionados antes da aplicação. A geração de evidências do novo controle deve ser revisada antes de ampliar a matriz de versões.

O mantenedor pode homologar apenas a contribuição nova no laboratório descartável já inscrito:

```bash
python3 lab/controls_acceptance.py --manifest /caminho/lab.json --control SG-03-EXEMPLO
python3 lab/application_acceptance.py --manifest /caminho/lab.json --control SG-03-EXEMPLO
python3 lab/control_faults.py --manifest /caminho/lab.json --control SG-03-EXEMPLO
```

O primeiro comando verifica a aplicação, a repetição, replay, adulteração, recuperação local e lote com falha na piloto. O segundo exerce a API/SQLite de laboratório. O terceiro interrompe a escrita, recupera sem a declaração instalada, verifica propriedade compartilhada com o legado e reinicia uma VM para recusar backups de outro boot. Esses scripts alteram deliberadamente o valor inicial dentro das VMs descartáveis para testar restauração. Não execute esses testes em servidores de clientes. O caminho da API é uma fixture, não uma homologação das aplicações de cada cliente.

Para medir o índice, use `lab/lynis_contribution.py --manifest /caminho/lab.json --lynis-source /caminho/fonte-lynis --control SG-03-EXEMPLO`. Esse teste preserva a baseline nativa, executa o mesmo Lynis antes, depois e após rollback, e guarda arquivos originais, hashes, recibos e relatório HTML/JSON. Ele não instala dependências pela rede. Não execute outro teste que altere parâmetros enquanto a comparação estiver em andamento. Um controle já conforme ou o arredondamento do índice podem produzir delta zero. Não edite o perfil ou a pontuação para simular ganho.

Repita `--control` para medir um conjunto no mesmo ciclo de auditoria; nesse caso o ganho pertence ao conjunto. A aceitação também recebe vários `--control`: aplica e recupera cada um nas VMs, e exercita o primeiro nos cenários de grupo. Uma comparação pode reutilizar a auditoria integral de uma rodada anterior com `--baseline-run PASTA --baseline-label before` ou `restored`. O coletor exige arquivos intactos, mesma fonte do Lynis, identidade e boot, além do recibo de rollback anterior. Essa reutilização pressupõe que o mantenedor não alterou a configuração da VM entre as rodadas; ela aparece explicitamente no JSON. Não equivale a uma nova coleta. `--skip-restored-audit` confirma os valores restaurados com recibos, sem informar um índice após rollback que não tenha sido medido.

O caso SG-03-KPTR segue esse processo. A declaração é a contribuição de hardening; as melhorias genéricas de tooling e diagnóstico feitas para viabilizá-la pertencem à manutenção do núcleo. O diagnóstico legado mantém sua lista de parâmetros e consome os metadados aprovados para os controles já conhecidos. O catálogo de execução e o painel recebem os demais controles sem exigir alteração desse protocolo legado.

Ao concluir a matriz no laboratório mantido, controls_acceptance gera reviewable-homologation no diretório de resultados. O mantenedor revisa os registros e os inclui no pull request. A mesma conversão está disponível em tools/collect_homologation.py, com o arquivo homologation.json da rodada e uma nova pasta --output. A validação exige também o recibo da repetição, com outra autorização e a mesma transação.

## Primeiro escopo persistente

Os cinco controles 1.1.0 usam scope=persistent e o executor próprio de arquivos sysctl. O template usa esse escopo; runtime continua aceito para contribuições explicitamente limitadas à sessão atual. A promoção a persistent exige nova versão, homologação de arquivo/valor e ciclos reais de reboot e rollback conforme hardening/PERSISTENCIA.md. O mantenedor executa lab/persistence_acceptance.py e a aceitação de grupos antes da publicação.
