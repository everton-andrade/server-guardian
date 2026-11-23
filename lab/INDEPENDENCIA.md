# Qualificação independente dos controles

O laboratório começa em Ubuntu Server24.04 amd64 oficial, em disco base somente de leitura. SHA256 publicado e HTTPS verificam a exportação; a assinatura GPG da lista não foi verificada de forma independente. O arquivo imutável e o wheelhouse são reutilizados. Discos graváveis, identidades e estado operacional são novos por cenário. A VM do índice86 e os arquivos de VMs históricas não são usados como bases limpas.

## Executar a matriz

Requisitos: QEMU/genisoimage/SSH, ambiente Python do projeto com cryptography/pydantic/pytest, espaço para imagem e discos temporários, acesso HTTPS a repositórios oficiais e wheelhouse com as versões fixadas do Agent/API. Começar com pelo menos2GB livres; o executor verifica margem antes de cada instalação. Dois nós são necessários no cenário de grupo.

```bash
python3 lab/isolated_controls.py \
  --artifact /caminho/server-guardian.zip \
  --wheelhouse /caminho/wheels \
  --base-manifest /caminho/lab.json \
  --image-cache /caminho/cache-imutavel \
  --output /caminho/nova-rodada \
  --scenario all
```

O manifest base fornece os binários QEMU/genisoimage e firmware; não concede acesso aos discos antigos. Cada novo contexto substitui a lista de VMs do manifest por seus próprios discos. As portas de laboratório32331/32332,18880 e19331–19333 precisam estar livres.

`--scenario individual --control SG-03-KPTR` executa o piloto. Sem --control, individual percorre o catálogo mantido. faults, combined e groups executam os cenários adicionais. all executa os controles selecionados e os três cenários adicionais. Uma pasta de resultados existente é recusada: nunca reutilizar um PASS antigo como nova aprovação.

A infraestrutura usa tester com sudo amplo somente nas VMs descartáveis e host key gerada antes do primeiro SSH. Não é o perfil de acesso recomendado para clientes. O Agent usa uma chave SSH separada com comando forçado; broker e intenções/recibos continuam no protocolo existente. O Controller do laboratório roda no host; Agent e broker são instalados em cada guest pelo instalador normal. Não afirmar instalação nova de um Controller completo dentro de cada VM.

## Cenário individual

1. Criar overlay sobre a imagem oficial verificada e gerar seed/chaves novos.
2. Instalar Agent e broker, inscrever identidades e verificar auditoria assinada por SSH.
3. Instalar a API sintética e PostgreSQL por suas rotinas normais; executar os sete cenários HTTP/SQL e registrar versões de pacotes quando disponíveis.
4. Conferir ausência de arquivos de políticas Guardian herdados e ler todos os valores nativos.
5. Criar uma atribuição adversarial explícita APENAS para o controle escolhido. Quando o valor nativo já coincide com o desejado, esse fixture demonstra que a política se impõe e não passa apenas por causa do default do kernel. Não é uma melhoria de segurança atribuída ao sistema nativo.
6. Aplicar e repetir pela CLI assinada Controller–broker; verificar arquivo, valor e recibos. A auditoria do Agent e os sete cenários API/SQL são repetidos nos marcos relevantes.
7. Reiniciar e verificar persistência real. Recuperar e exigir outro reboot antes de declarar restauração.
8. Retirar o fixture, reiniciar pela terceira vez e exigir os valores nativos e ausência das políticas instaladas. Outros controles devem manter seus valores nativos durante todo o ensaio.
9. Preservar evidências e identidades privadas separadas; desligar e descartar só o disco temporário. Conferir que o checksum da base continua idêntico.

A rota individual exercita a CLI assinada e o executor compartilhado. Os cenários de combinação/grupo exercitam também planos, aprovação pelo hash e recuperação pelo Workflow do operador. Não apresentar uma verificação de uma camada como prova de todas as interfaces.

## Falhas, combinações e grupos

O cenário adversarial tem sua própria VM nova. Reutiliza o harness mantido de interrupção após escrita, recuperação com declaração salva, conflitos entre executor legado/genérico e recuperação após boot. Acrescenta alteração depois da aprovação, declaração ausente, edição externa do arquivo gerenciado e perda da chave privada do Controller. Estes subcasos são uma sequência controlada de falhas, não VMs independentes para cada instrução interna.

A combinação aplica os cinco controles integrados em um guest novo, verifica todos depois de um reboot e recupera em ordem inversa com outro reboot. Isso não cobre todos os subconjuntos/permutacões nem garante compatibilidade com todo software de cliente.

O grupo tem dois guests novos, Agents distintos e o mesmo Controller. Uma falha semântica sintética responde HTTP200 com JSON incompatível após a aplicação na piloto; exigir recuperação da piloto e peer ainda na fila. A API real permanece saudável. Depois, executar o sucesso em ordem piloto→peer, liberando o peer só depois de verificar o reboot da piloto, e recuperar ambos. Os túneis SSH são reconstruídos após cada reboot sem alterar a especificação aprovada das verificações.

## Resultado e promoção

summary.json de cada execução lista apenas cenários aprovados; um processo que falha não aprova os cenários restantes. Eventos, recibos, fingerprints da base/artefato/wheels, versões de pacotes e relatórios API ficam nos diretórios da rodada. A evidência do piloto deve ser agregada explicitamente se executada separada da matriz principal.

Somente o subdiretório público reports e os resultados revisados devem entrar em um pacote de evidências. private contém chaves, seeds e estado; não publicar. Identidades públicas de verificação podem ser exportadas de forma explícita. Resultados de laboratório não são certificação externa, e a geração de novas chaves de laboratório não altera automaticamente o arquivo de homologações confiáveis do produto.

lab/isolation_inventory.py gera contratos e bloqueios. Ajustes experimentais de arquivos, serviços, pacotes e permissões permanecem fora da rota do broker. A integração requer executores revisados, recuperação de interrupções e metadados completos, propriedade por recurso/chave, dependências e novos ensaios. Etapas históricas de compatibilidade devem ser consolidadas em controles semânticos, sem criar botões extras para detalhes de implementação.

## Publicar e verificar resultados

Depois de concluir todos os escopos, agregar explicitamente as rodadas que passaram. Uma rodada interrompida pode fornecer apenas seus cenários concluídos; a falha e o motivo da repetição devem permanecer registrados no relatório da entrega. O exportador recusa escopos duplicados, incompletos, versões diferentes ou discos ainda presentes.

```bash
python3 lab/isolation_report.py \
  --run /caminho/rodada-piloto \
  --run /caminho/rodada-principal \
  --run /caminho/combinacao-repetida \
  --run /caminho/grupo \
  --regression /caminho/regressao-final \
  --output /caminho/nova-exportacao-publica

python3 lab/isolation_report.py --verify-public /caminho/nova-exportacao-publica
```

A segunda chamada usa somente identidades públicas exportadas e os verificadores existentes. Confere assinaturas e vínculo das evidências assinadas. Relatórios HTTP/SQL e o resumo são observações do laboratório; não recebem automaticamente assinatura de auditoria externa. Os boot IDs dos relatórios API e dos recibos assinados comprovam a passagem pelas reinicializações observadas, sem confundir reboot com aplicação isolada.

Esta matriz não reexecuta a homologação do bootstrap DNSSEC/DoT nem a qualificação de Debian, hardware real ou outros hipervisores. Esses mecanismos e plataformas conservam suas evidências e limitações anteriores; não inferir nova aprovação a partir dos cenários Ubuntu daqui.
