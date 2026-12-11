# Guardian Response

A equipe opera no Controller. O cliente mantém o Agent cadastrado na Platform. Uma coleta de triagem usa o inventário assinado existente e verifica as identidades e a configuração de conexão cadastradas. O caso pertence a uma organização e a uma máquina. A Platform retém os dados da observação e o caso registra seu identificador.

## Configuração da equipe

1. Use uma conta de sistema dedicada e confiável no Controller. Reserve o acesso ao estado, às chaves e à execução desta CLI ao operador ou à infraestrutura interna da equipe. Quem controla essa conta também controla o banco e a lista da equipe.
2. Na Platform, cadastre a organização, a máquina com Agent e contas individuais para os operadores. Um operador de organização precisa de papel `operator` ou `admin` naquela organização. O administrador da Platform pode operar em organizações distintas quando incluído na equipe.
3. Crie um diretório privado fora do checkout para o estado Response. Nele, coloque `team.json` com permissão 0600 e um array JSON de IDs de contas autorizadas pela equipe. Use os IDs retornados pelo cadastro ou por `guardian-saas.py whoami`. Remover um ID cancela o acesso às próximas operações Response. A permissão de cliente na Platform, sozinha, não concede acesso.
4. Faça login com a CLI da Platform para produzir o arquivo privado de sessão. Use um arquivo separado por operador. Passe o caminho do arquivo, sem passar o token na linha de comando.

## Atendimento

A referência do chamado deve apontar para a autorização obtida junto ao cliente. Confira o ativo, escopo e prazo com o cliente antes da coleta. O campo é um registro interno, cuja legitimidade depende da equipe.

```bash
response=(python3 -m companies.response incidents
  --state "$RESPONSE_STATE" --platform-state "$PLATFORM_STATE"
  --session-file "$PLATFORM_SESSION")
"${response[@]}" open --organization "$CLIENT_ID" --machine "$MACHINE_ID" \
  --ticket "$AUTHORIZATION_REF" --summary 'Suspeita de acesso indevido' \
  --expires-at "$AUTHORIZED_UNTIL"
"${response[@]}" collect "$CASE_ID"
"${response[@]}" show "$CASE_ID"
"${response[@]}" note "$CASE_ID" --phase containment --note 'Ação registrada no chamado'
"${response[@]}" note "$CASE_ID" --phase recovery --note 'Resultado verificado com o cliente'
"${response[@]}" note "$CASE_ID" --phase close --note 'Atendimento concluído'
```

`AUTHORIZED_UNTIL` usa ISO 8601 com fuso horário, e `CASE_ID` é o ID retornado por `open`. Uma coleta expirada ou de caso encerrado é recusada. Cada tentativa é registrada antes da chamada ao Agent. Uma tentativa sem desfecho registrado precisa de revisão. Fechar um caso impede novas coletas, sem cancelar uma coleta já iniciada.

Para revisar a evidência da Platform, consulte `guardian-saas.py machine-history` para a organização e o ID da máquina, usando as opções de estado e sessão da CLI. Guarde em notas somente a referência operacional e os resultados necessários.

A CLI executa triagem de leitura sob demanda. As notas registram ações realizadas pela equipe. Para alterações suportadas, use o processo existente da Platform com plano, aprovação do cliente, recibo e rollback. A trilha Response é um registro local do caso, sob custódia da conta de serviço. A evidência assinada permanece na Platform.

## Alertas ao vivo no Controller

Consulte os alertas atuais ou acompanhe vários casos abertos:

```bash
"${response[@]}" alerts "$CASE_ID"
"${response[@]}" watch "$CASE_ID" "$OTHER_CASE_ID" --interval 5
```

O `watch` emite um JSON por linha na primeira leitura e quando muda a observação, a disponibilidade ou a lista de alertas. Confira `collection:unavailable` para falha de coleta e `collection:stale` para observação atrasada. Os indicadores também cobrem atualizações, reinicialização pendente, portas fora da política, SSH, privilégios, integridade e desvios da linha de base. O histórico do caso guarda mudanças do conjunto de alertas com a referência da observação. Um alerta removido indica que a condição deixou de ser reportada. Revise a evidência antes de concluir que houve correção.

Acompanhar o terminal consulta o Controller a cada cinco segundos por padrão; a idade da informação depende do Agent. Quando existir uma agenda aprovada, a observação é considerada atrasada após dois intervalos sem coleta verificada. Sem agenda, o limite é de uma hora. Uma falha de coleta fica visível mesmo quando há uma observação anterior, e dados atrasados ou indisponíveis preservam os alertas anteriores.

Para receber novas observações continuamente, programe o [worker de coleta da Platform](../../docs/saas/OPERACOES.md#monitoramento-contínuo-leve) com a frequência autorizada para o cliente. O worker atua no escopo da agenda da organização. O acompanhamento Response consulta apenas as máquinas dos casos explícitos e revalida a sessão, a equipe, a identidade e o vencimento a cada consulta. Para obter uma nova leitura agora, use `collect` em outro terminal com a sessão autorizada. A CLI exibe diagnóstico e evidência no Controller. A coleta continua restrita ao protocolo de auditoria do Agent.

## Painel web privado

No Controller, a conta de serviço inicia o painel apontando para os mesmos diretórios privados da CLI.

```bash
python3 -m companies.response web --state "$RESPONSE_STATE" --platform-state "$PLATFORM_STATE"
```

Na própria máquina, abra `http://127.0.0.1:8764`. Para acesso da equipe pela rede privada, configure o proxy HTTPS do Controller para encaminhar à porta local preservando o cabeçalho Host e inicie com `--origin https://NOME-PRIVADO`. O navegador deve acessar essa origem. O painel usa cookies de sessão HttpOnly e SameSite=Strict, com Secure na origem HTTPS.

Entre com sua conta individual da Platform incluída em `team.json`. Administradores da plataforma acompanham as organizações ativas. Contas de uma organização acompanham as máquinas do próprio cliente. Em **Máquinas cadastradas**, abra um caso com a autorização e o vencimento. O painel atualiza os casos a cada cinco segundos. **Abrir diagnóstico** mostra a última observação verificada e permite solicitar uma nova coleta. A frequência das leituras automáticas do Agent depende da agenda e do worker da Platform.

Para ler os alertas no terminal, use `alerts "$CASE_ID" --texto` com a mesma sessão da equipe. O painel prioriza coletas atrasadas ou indisponíveis e mostra quando a recuperação registrada ainda precisa de uma conferência na aplicação.
