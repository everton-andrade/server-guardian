# USG: preparação e importação offline

Este bloco não executa auditoria nem corrige o SO. Não instala pacotes, não vincula assinatura e não invoca sudo, usg audit ou usg fix. A origem importada não é autenticada pelo importador: hashes detectam alterações locais, não comprovam autoria Canonical. A qualificação Canonical continua pendente. Um XML real de OpenSCAP comunitário foi importado separadamente; veja RESULTADOS-OPENSCAP.md.

## Fluxo curto

Na raiz do projeto, como usuário comum:

```bash
python3 guardian-usg.py preparar
```

A preparação procura executáveis localmente e explica pendências. Não consulta contratos ou tokens Pro. A implementação deliberadamente não possui um runner privilegiado: o adaptador produz apenas um plano de comando permitido com deadline/lock obrigatórios. Não afirmar timeout/lock de auditoria real testado.

Para importar um arquivo já obtido legitimamente, crie provenance.json com TODOS os campos: target, os_version, architecture, usg_version, benchmark, profile, tailoring_sha256, origin. Use string unknown para valores não disponíveis; origin deve ser imported_unverified. Os identificadores de target/profile contidos no XML são preservados separadamente; os metadados fornecidos são declarações do operador, não atestado de identidade.

```bash
python3 guardian-usg.py --state ./estado-privado importar auditoria.xml --provenance provenance.json
python3 guardian-usg.py --state ./estado-privado estado
python3 guardian-usg.py --state ./estado-privado relatorio ./novo-relatorio
```

O parser aceita UTF8 e XCCDF1.1/1.2 com um TestResult, inclusive dentro de um contêiner XML, até 32 MiB. DTD/entidades, formatos desconhecidos e regras duplicadas são recusados. Não há fallback para inferir aprovação por HTML. HTML/JSON preservam todos os resultados, incluindo não verificado e erro; não existe nota CIS inventada. Perfis/versões/alvos diferentes bloqueiam comparação direta.

O SQLite mantém XML original e documento por conteúdo. A seleção ativa é transacional. recuperar-selecao exige o ID ativo esperado e volta à seleção anterior sem apagar os relatórios. Isso NÃO reverte configurações do Ubuntu, bancos da aplicação, pacotes ou serviços. Persistência após reboot e recuperação da seleção são ensaios distintos do rollback de hardening.

## Planos e personalização

planejar recebe JSON com lista de candidatos {family,resource}; famílias e requisitos estão em tools/usg_integration/planning.py. Os campos opcionais id e requires permitem ordenar dependências; referências ausentes, ciclos e IDs repetidos são recusados. Conflitos exatos de recurso são recusados; sobreposição semântica e dependências do workload continuam revisão obrigatória. O plano recebe hash e vínculo ao relatório. validar-plano verifica aprovação, mas permanece execution_enabled=false. Não há comando aplicar.

Decisões de tailoring precisam de ID único, seleção booleana e justificativa. Ainda não exportamos tailoring operacional: o vínculo com IDs e variáveis do arquivo gerado pelo benchmark instalado permanece pendente. Nenhuma exclusão converte fail em pass. O arquivo de teste usa somente IDs synthetic-* e origin simulation: não é saída Canonical nem benchmark redistribuído.

Os contratos de correção exigem pré-condição, backup de metadados, sintaxe, pós-condição e recuperação; SSH/PAM/firewall também exigem sessão alternativa/console e recuperação temporizada. Estes são portões, não executores já implementados. Reutilizar broker, autorização, assinaturas, replay e evidências existentes ao integrar executores futuros; este parser não recebe root nem amplia o catálogo.

## Testes e limites

A suíte padrão pytest e o GitHub Actions existente descobrem tests/test_usg_integration.py. Cobrem entradas inválidas, XSS no relatório, persistência de dados, corrupção, seleção antiga, conflito e plano alterado. Os testes não chamam USG nem usam credenciais. O laboratório de aceitação usa overlay da VM86 desligada, preservando a imagem-base e verificando hash antes/depois; nunca ligar original e derivada juntas com identidades clonadas.

Critérios seguintes: validar XML real, identidade/versão do perfil e tailoring; só então integrar auditoria autorizada via executor restrito. Correções continuam bloqueadas até ensaios reais de boot, recuperação e compatibilidade da aplicação. O perfil comunitário Level1 foi avaliado no clone isolado; isso não qualifica perfis ou execução Canonical USG.

Fontes oficiais: https://documentation.ubuntu.com/security/compliance/usg/cis-audit/ e https://documentation.ubuntu.com/security/compliance/usg/cis-customize/ . Contratos detalhados em BLOCO-USG-PREPARACAO.md.

Aceitação reproduzível: `python3 lab/usg_offline_acceptance.py --manifest /caminho/lab.json --vm NOME --output /caminho/novo-ensaio`. A VM-base deve estar parada, o manifesto deve conter QEMU/firmware/SSH confiável e disco qcow2. A cópia conserva identidades do laboratório: nunca executá-la em paralelo à original nem tratá-la como novo servidor de cliente. A cópia fica retida no diretório privado do ensaio até descarte explícito.

O limite passou a 32 MiB porque a primeira avaliação real OpenSCAP gerou XML de 8,4 MiB, acima do limite inicial de 8 MiB. O formato XCCDF é compartilhado; importar esse arquivo não o transforma em execução USG. Para essa fonte, registrar usg_version=not_used e conservar metadados OpenSCAP/ComplianceAsCode separados.
