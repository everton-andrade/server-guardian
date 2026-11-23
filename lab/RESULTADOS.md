# Laboratório e autenticação validados

Esta é uma rodada anterior. A validação posterior das contribuições e do índice Lynis está em [RESULTADOS-CONTRIBUICOES.md](RESULTADOS-CONTRIBUICOES.md).

Data da rodada: 19 de novembro de 2026.

O laboratório reutiliza discos QEMU de Ubuntu 22.04, Ubuntu 24.04 e Debian 13, com os grupos aplicacoes e bancos, identidades fixadas e journal persistente. Os comandos de inicialização verificam a identidade do processo e a disponibilidade SSH. A repetição de up reconheceu as mesmas VMs já ligadas.

## Resultados desta rodada

- Regressão completa: 1272 testes aprovados e um ignorado.
- Autenticação por HTTP: consulta anônima redirecionada ao login, consulta e exportação permitidas ao reader, execução negada ao reader, controles disponíveis ao operator, requisição sem CSRF válido recusada e sessão revogada após logout.
- Sessões: expiração, logout, bloqueio temporário por senhas erradas e recusa de banco com permissões expostas passaram nos testes automatizados.
- As três VMs receberam a revisão atual do broker. Os recibos de status, apply e rollback passaram pela verificação das assinaturas. O valor após rollback coincidiu com o valor inicial de cada VM.
- Os Agents de auditoria foram atualizados nas três VMs, com conferência da identidade preservada.
- Auditorias assinadas concluíram nos dois grupos. Com Ubuntu 24.04 desligado, Ubuntu 22.04 concluiu a auditoria e a outra máquina ficou pendente.
- Após religar Ubuntu 24.04, retry executou apenas nessa máquina e confirmou sucesso.
- Compatibilidade entre versões: auditoria mista, evidências anteriores, replay, recuperação de fixture e integridade SQLite passaram.

As evidências novas e os discos ficam em /workspace/work/vm, fora da distribuição. Credenciais de laboratório ficam no diretório privado access. O script retomar.sh indexa as operações locais. O laboratório depende da preservação desses arquivos e pode ser reiniciado sem baixar imagens.

Os checkpoints internos conservam o disco da VM. O journal do Controller conserva sua linha do tempo durante uma restauração e requer reconciliação. O acesso web fica em loopback e pode ser transportado pelo túnel SSH. Esta rodada exercitou acesso HTTP de forma automatizada. O comportamento visual do formulário de login ainda precisa de conferência em navegador.
