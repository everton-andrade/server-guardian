# Migrar controles antigos sem reduzir a proteção durante a atualização

Este procedimento é para quem administra uma instalação existente. O primeiro teste de uma instalação nova não precisa dele. Conserve a identidade, o journal e os backups; não edite o banco manualmente.

`sg-migrate` exige administração local. Não há nova autorização remota nem permissão sudo automática para esse comando. O operador deve conhecer o identificador da transação existente e conferir o plano antes de confirmar.

A migração aceita um controle persistente aplicado, com a mesma identidade de controle, parâmetro, valor desejado, escopo e edição. A versão deve avançar. O valor atual e o arquivo precisam corresponder exatamente ao estado protegido. Conflitos, backup inválido e mudança de boot ou plano interrompem a operação.

1. Gere um identificador novo com `python3 -c 'import uuid; print(uuid.uuid4())'`.
2. Substitua os dois identificadores abaixo por seus valores reais. KPTR é um exemplo; FIFOS e SUID-DUMPS usam o mesmo fluxo:

```text
sudo sg-migrate plan ID_ANTIGO ID_NOVO SG-03-KPTR > plano-migracao.json
```

3. Leia o plano. `runtime_changed` e `file_changed` devem ser falsos. O backup antigo é preservado: ele pode conter um valor mais permissivo, que só será restaurado se você solicitar rollback depois.

```bash
sudo sg-migrate apply plano-migracao.json --confirm > recibo-migracao.json
sg-migrate verify recibo-migracao.json --pin servidor.json
```

4. Guarde plano, recibo e a identidade fixada do servidor. Consulte o status usando o identificador novo e o binding retornado no plano. Reinicie em uma janela apropriada e confira a persistência. O identificador antigo é mantido como `migrated`, sem poder executar rollback concorrente.

A migração não escreve no kernel nem no arquivo sysctl. Journal, elo entre as transações e recibos são gravados em uma transação SQLite. Uma confirmação repetida devolve o mesmo recibo quando a transação sucessora permanece aplicada e consistente. Se houver interrupção, consulte o estado antes de repetir.

O rollback do sucessor mantém o backup original, inclusive seu efeito sobre a proteção. Após reboot, a restauração também depende das outras configurações sysctl existentes; um conflito externo exige revisão. A migração não altera o banco de nonces nem reverte o estado do Controller ou Agent.
