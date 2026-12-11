# API de referência para testes de compatibilidade

Aplicação de laboratório independente do núcleo do Guardian, sem cadastro ou acesso a banco real. FastAPI + PostgreSQL, com clientes sintéticos, produtos, pedidos, pagamentos e estornos simulados. O provedor local produz aprovação, recusa, pendência, timeout e indisponibilidade. Não implementa liquidação bancária nem integração financeira real.

## Instalação nativa

Suporte de instalação de laboratório: Ubuntu Server 22.04/24.04, Debian 13 e Rocky Linux 10.3. Use uma VM descartável com systemd, sudo e acesso aos repositórios oficiais e ao PyPI. O instalador altera pacotes, cria usuário/banco/serviços exclusivos do laboratório; não aplica hardening. Não instala Docker. Precisa de espaço para PostgreSQL, pacotes e ambiente Python.

No Rocky, usa DNF e a instância nativa em `/var/lib/pgsql/data`, inicializando apenas um destino vazio; a unidade da API requer explicitamente PostgreSQL para funcionar após reboot. Preserve SELinux Enforcing e a política criptográfica DEFAULT. A matriz Rocky verifica a aplicação e seus dados nos ciclos de hardening; o ensaio separado de restauração de `pg_dump` deste guia ainda exige sua própria validação no Rocky. Consulte os [resultados e limites da rodada](../../docs/RESULTADOS-ROCKY.md).

Na raiz do ZIP descompactado:

```bash
sudo bash lab/reference_api/install.sh --lab
systemctl status sg-reference-api sg-reference-provider --no-pager
curl --fail http://127.0.0.1:18765/health/ready
```

Abra http://127.0.0.1:18765/docs no navegador. No servidor remoto, use um túnel SSH para essa porta. API e provedor escutam somente em loopback; não abra o provedor para a rede. Tokens aleatórios ficam em `/var/lib/sg-reference/credentials.json`, acessíveis ao usuário de serviço e root. A opção Authorize da documentação aceita o token de alpha ou beta. Segredos não são incluídos nos relatórios ou no ZIP.

## Aceitação antes e depois de uma alteração

Execute os comandos abaixo com `sudo -i`. O shell de root é necessário para ler a configuração local; a ferramenta roda como sg_reference para respeitar a autenticação peer do PostgreSQL. Cada baseline nova usa um diretório diferente; verify reutiliza os dados e não redefine o estado esperado.

```bash
cd /opt/server-guardian-reference/current
set -a
source /etc/sg-reference/environment
set +a
runuser -u sg_reference --preserve-environment -- venv/bin/python -m lab.reference_api.acceptance baseline \
  --credentials /var/lib/sg-reference/credentials.json \
  --state /var/lib/sg-reference/rodada-01/state.json \
  --output /var/lib/sg-reference/rodada-01/baseline

# Após hardening, reinício dos serviços, reboot ou recuperação do hardening:
runuser -u sg_reference --preserve-environment -- venv/bin/python -m lab.reference_api.acceptance verify \
  --credentials /var/lib/sg-reference/credentials.json \
  --state /var/lib/sg-reference/rodada-01/state.json \
  --output /var/lib/sg-reference/rodada-01/depois
```

Cada execução produz `report.html` para leitura humana e `report.json` schema 1 para automação, descrito em `report.schema.json`. Código de saída zero exige todos os cenários aprovados; ausência da conexão SQL é inconclusiva e impede aprovação. As verificações geram dados sintéticos adicionais para provar que a escrita continua funcionando. A baseline preservada é consultada por HTTP e seus valores são comparados integralmente. Não executar simultaneamente com outro teste que desligue essas mesmas VMs.

Os cenários verificam autenticação, isolamento alpha/beta, valores em centavos, pagamentos concorrentes com a mesma chave, conflito de chave, indisponibilidade, timeout, recusa, webhooks autenticados, duplicação de eventos e estorno único. As verificações SQL cobrem constraints, índices válidos e invariantes de negócio; não equivalem a uma inspeção física completa do armazenamento.

```bash
sudo bash lab/reference_api/backup_restore.sh --lab
```

Esse ensaio pausa a API, gera um `pg_dump` privado e restaura em um banco separado e descartável. Compara todas as tabelas e remove apenas o banco de ensaio criado pela execução. Recusa banco de destino existente. A recuperação do Guardian restaura configurações de hardening; não deve apagar pedidos ou restaurar o banco da aplicação.

## Contrato e manutenção

Contrato versionado em `/v1` e snapshot `openapi.json`. Todos os POSTs de recursos exigem `Idempotency-Key` de 1–100 caracteres ASCII imprimíveis. Repetir uma requisição concluída retorna a resposta original; reutilizar a chave com outro corpo/operação retorna 409. Requisições que falham antes do commit não reservam a chave. Tenants não compartilham chaves. Valores monetários usam inteiros em centavos, nunca float. POSTs bem-sucedidos retornam 200 conforme o contrato atual.

Migrações SQL são explícitas, transacionais, serializadas e verificadas por SHA-256. Uma migração aplicada não pode ser editada ou removida. Criar a próxima migração para evoluir o esquema; preservar endpoints existentes e revisar o snapshot OpenAPI. A primeira versão não implementa downgrade de schema nem rotação de tokens em produção. A conta do banco é proprietária do schema para simplificar este laboratório; produção exige desenho próprio de papéis, TLS, limites, retenção, segredos e backup.

O provedor retorna IDs determinísticos para a mesma referência e não armazena dinheiro ou estados financeiros reais. Isso permite reexecução sem cadastro; não comprova comportamento de um PSP externo. O campo simulation é exclusivo desta aplicação de demonstração. A autenticação HMAC dos webhooks pertence ao simulador e não altera Ed25519, broker ou evidências do Guardian. Eventos exigem timestamp de até 5 minutos e ID deduplicado com conteúdo consistente.

## Integração com o controller

O tipo de check `http_json` consulta um objeto autenticado e exige os campos esperados. O arquivo de headers é local ao controller, regular, sem symlink, com modo 0600. Use caminho absoluto. Guarde o token nesse arquivo, nunca no JSON público do grupo. Exemplo de arquivo privado: `{"Authorization":"Bearer TOKEN_LOCAL"}`.

```json
{
  "name": "Pedido sintético preservado",
  "type": "http_json",
  "target": "http://127.0.0.1:PORTA_DO_TUNEL/v1/orders/UUID_DO_PEDIDO",
  "headers_file": "/caminho/privado/headers.json",
  "expect": {"id": "UUID_DO_PEDIDO", "total_cents": 5000, "status": "paid"}
}
```

O probe usa GET, compara subconjunto JSON com tipos exatos, limita corpo a 64 KiB e não segue redirects. O rollout continua usando autorização, piloto, journal e recibos existentes. A aceitação completa é executada pelo laboratório nos marcos do ciclo; o probe leve é o bloqueio automático de saúde do grupo. Um status HTTP 200 isolado não é prova de integridade. Relatórios de aplicação são observações do laboratório; recibos do broker têm suas próprias assinaturas e verificações.

## Testes de desenvolvimento

```bash
python3 -m venv .reference-api/venv
.reference-api/venv/bin/pip install -r lab/reference_api/requirements-test.lock
# Defina SG_REFERENCE_TEST_DSN para um PostgreSQL descartável com nome terminado em _test.
PYTHONPATH=. .reference-api/venv/bin/python -m pytest -q lab/reference_api/tests
```

Os testes recusam truncar um banco sem sufixo `_test`. Sem DSN, são marcados como não executados; não contam como aprovação. O workflow reference-api.yml cria PostgreSQL 16 temporário para testar Python 3.10/3.12/3.13. A execução hospedada no GitHub só ocorre quando o repositório for publicado.

`load.js` é uma carga opcional k6, somente leitura, com token e ID fornecidos pelo ambiente. A latência dos relatórios funcionais inclui atrasos intencionais e não é benchmark. Não se promete limite de desempenho sem medição no ambiente de destino.

Para atualizar somente o código em um laboratório já provisionado, use `install.sh --lab --skip-packages`. Essa opção mantém pacotes existentes; não instala dependências de sistema ausentes. Para instalação Python sem internet, forneça `PIP_NO_INDEX=1 PIP_FIND_LINKS=/caminho/wheelhouse` com os wheels correspondentes à versão Python. O ambiente desta conversa usa esse modo e um transporte temporário para obter pacotes APT oficiais, mantendo a verificação de assinaturas do APT.

A página `/docs` usa os assets padrão do Swagger UI via CDN e pode precisar de internet no navegador. A API, o provedor, PostgreSQL e os testes automáticos funcionam sem serviços externos após instalar as dependências. Os requisitos Python e as ferramentas de testes estão fixados nos lockfiles; os pacotes de sistema seguem os repositórios da distribuição.

Ao usar `headers_file`, use HTTPS no destino remoto. O túnel de laboratório aceita
HTTP com endereço numérico de loopback (por exemplo, `127.0.0.1` ou `[::1]`).
Nesse caso, a sonda conecta diretamente ao túnel local e ignora proxies HTTP.
