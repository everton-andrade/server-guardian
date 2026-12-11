# Guardian Três Fases

Use **Guardian Três Fases** para pedir a repetição do ensaio. Os três marcos são a máquina de referência com aplicação fictícia, o Guardian ativo depois de reiniciar e o sistema reiniciado após rollback. Cada papel é comparado com a própria referência.

O indicador de postura é o Hardening Index do Lynis com o perfil padrão. A referência aspiracional de 86/100 vem de uma bancada Ubuntu Server anterior. Registre a versão do auditor, o hash do pacote, os testes aplicáveis, sugestões, avisos e a nota observada. Mantenha o mesmo auditor, a mesma fixture e os mesmos critérios nos três marcos.

A bateria mede a resposta HTTP com e sem autorização, dados sintéticos e restauração de SQLite, autenticação SSH com chave desconhecida e conhecida, exercícios locais de integridade, geração e deduplicação de alerta pelo sensor, decisões do componente Response e recuperação controlada de arquivos sintéticos. A latência da negativa SSH inclui a conexão. A latência do sensor começa quando o lote sintético entra no processamento. Recuperação e contenção são resultados distintos.

Use VMs descartáveis com console recuperável, uma por perfil. Debian 13 com XFCE e Ubuntu 24.04 com GNOME têm sessões gráficas. Ubuntu Server 24.04 representa o Controller. No Ubuntu Desktop preparado a partir da imagem cloud, confirme o gerenciador de rede e a sessão antes da referência. O software e os dados de medição são preparados igualmente nos três marcos.

Na raiz de um checkout confiável do projeto, com o ambiente de testes ativado:

```sh
export PYTHONPATH="$PWD/lab:$PWD/tools:$PWD/sg-module00-controller-agent-v0.1"
python lab/guardian_three_phases.py lab.json resultados lynis-src.tgz wheelhouse site-packages
```

O diretório de saída deve ser novo. O manifesto privado de Labs descreve a VM e a chave de host SSH. Use o arquivo de distribuição Lynis conferido e a wheelhouse de testes do projeto para o Python nativo da VM. O roteiro instala a fixture, executa o catálogo privilegiado, aplica experiências reversíveis selecionadas, reinicia, verifica os recibos, desfaz as mudanças e reinicia de novo. Guarde os relatórios brutos de cada fase sob acesso controlado.

A aprovação funcional exige rejeição da chave inválida, aceitação da chave autorizada, dados íntegros e verificações de rollback. Registre a meta Lynis e o resultado de defesa separadamente. Um estímulo observado pelo laboratório, um teste de contrato e uma ação executada pelo sistema têm significados diferentes.

## Bloco ampliado e checkpoint

A etapa ativa tem duas leituras. A primeira mede os controles e as ferramentas adicionadas. A segunda acrescenta verificações de conteúdo de pacotes, coleta com sysstat e verificações periódicas com AIDE sobre arquivos de identidade, SSH, sudo e código instalado do Guardian. Uma alteração fictícia deve ser detectada, e o conteúdo original deve voltar a conferir após a recuperação. Em cada leitura, repita o Lynis com as mesmas regras e a API com os mesmos dados.

O APT usa índices assinados e se recusa a trocar versões da referência durante o bloco. Antes da remoção confira o conjunto de pacotes adicionados. A última fase compara novamente o inventário instalado. Atualizações de segurança pendentes são registradas separadamente. A simulação de atualização não instala patches.

Os modos de retomada reutilizam a referência ou o perfil ativo já medidos na mesma VM. Registre qualquer reinicialização extraordinária antes de repetir uma medição interrompida. Guarde as chaves e os manifestos privados fora da entrega pública.

## Incidentes durante uma bateria longa

A sessão padrão do operador de laboratório dura 30 minutos. O roteiro atual usa a autenticação normal do mesmo operador para consultar o caso depois de uma sessão expirada. O operador de teste tem credencial sintética própria, guardada apenas na pasta privada da VM. Exporte os resultados das verificações. A pasta privada contém credenciais e deve permanecer na VM descartável.

Se uma execução anterior terminou com a sessão original recusada, preserve o resultado. A conferência independente em SQLite somente leitura mede a persistência do caso. Registre separadamente uma nova consulta autenticada. Uma verificação do banco não exercita a autorização da API.

## Entrega e repetição

A partir da raiz do projeto, sobre o diretório que contém as três pastas de resultados:

```sh
python lab/three_phases_report.py resultados
python lab/three_phases_html.py resultados
```

Abra `resultados/relatorio.html` no navegador. Compare a nota de cada sistema com a própria referência e confira os acessos autorizados, as negativas e os dados da API em todas as fases. Consulte `resumo.json` para automatizar a comparação. O ZIP de evidências inclui o roteiro para aplicar sobre o checkout indicado em `origem.json`.
