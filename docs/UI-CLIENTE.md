# Interface do cliente — primeira etapa local

O painel existente agora apresenta visão geral, navegação para grupos/melhorias/histórico, cartões de blocos com impacto e disponibilidade e detalhes técnicos recolhidos. A revisão do plano mostra impacto antes de aprovar. Blocos experimentais continuam indisponíveis; nenhum executor novo foi liberado.

O cadastro web permite ao operador escolher uma conexão já preparada e informar o nome da máquina. Ele reutiliza fleet_enroll.enroll_entry, a mesma função do cadastro por terminal: confirma identidade e auditoria assinada antes de gravar o registro atomicamente. O servidor conserva perfis, CSRF, proteção de origem e operação por grupo. O perfil de leitura não pode cadastrar.

## Preparação administrativa das conexões

Na pasta que contém o journal do painel, crie connections/ com modo0700 e um JSON por conexão, modo0600, pertencente ao usuário que executa o Controller. O nome do arquivo deve conter apenas letras, números, hífen ou underscore, com até64 caracteres. Campos exatos:

```json
{
  "name": "Servidor preparado",
  "ssh_config": "/caminho/ssh-config-verificado",
  "known_hosts": "/caminho/known-hosts-verificado",
  "controller_state": "/caminho/identidade-privada-controller",
  "agent_public": "/caminho/identidade-publica-agent.json"
}
```

Esses arquivos contêm caminhos administrativos, não senhas nem conteúdo de chaves privadas. Os caminhos precisam ser absolutos. Conexões e identidades devem ser verificadas antes, conforme INICIO-RAPIDO.md. O formulário não aceita caminhos fornecidos pelo navegador. A instalação do Agent, a preparação das conexões e a configuração inicial dos grupos ainda ficam fora do painel: o onboarding completo de uma instalação nova não está concluído.

## Uso

Inicie o painel pelo procedimento de hardening/OPERACAO.md, com os grupos, journal e banco de autenticação existentes. Ele continua escutando em loopback; acesso remoto segue por túnel SSH. Entre como operador, selecione o grupo e use Adicionar uma máquina. Depois audite, escolha a melhoria, prepare o plano e confira impacto e piloto antes de aprovar.

O acompanhamento continua pelos estados reais de lote, mensagens e atualização manual. O histórico e os relatórios HTML/JSON continuam por grupo. Não há percentuais simulados, reinicialização automática nem promessa de rollback atômico de vários blocos.

## Validação e limites

1.497 testes aprovados e três ignorados em cada Python3.10/3.12/3.13. Os novos testes incluem servidor HTTP real em loopback, sessão, CSRF, leitor recusado, perfil inválido recusado, vínculo bloco/controle e delegação ao cadastro existente. O teste positivo do cadastro web usa uma função de cadastro substituta: não é homologação de inscrição de Agent por SSH. Não foram executadas novas varreduras, alterações de SO ou testes em navegador gráfico nesta etapa. A prévia HTML é estática e usa dados de demonstração.

Esta etapa está apenas no ambiente local. Nada foi enviado ao GitHub. A refatoração completa da interface, instalação guiada e provisionamento do Agent permanecem trabalhos futuros.
