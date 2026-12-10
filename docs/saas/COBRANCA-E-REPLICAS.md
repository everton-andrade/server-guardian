# Cobrança, documentos fiscais e réplicas — dev.9

## O que é a réplica de teste

Uma réplica é uma VM de laboratório montada sobre uma imagem limpa, com versões selecionadas de pacotes e estados de serviços parecidos com os do cliente. Ela serve para ensaiar uma mudança. Não é backup, recuperação de desastre, imagem do disco do cliente ou garantia de que todas as aplicações continuarão funcionando.

Somente o perfil revisado é recebido: sistema, versão, arquitetura, kernel informado, papel da máquina, pacotes/versões selecionados e serviços. Não recebem transferência os discos, bancos de aplicações, documentos, senhas, chaves ou identidade Agent da produção. Uma VM usada como Agent precisa de matrícula e identidade próprias. Uma imagem base de procedência aprovada pelo operador é obrigatória; SHA256 identifica bytes, não comprova sozinho que a imagem é limpa.

A dev.9 cria o disco overlay e a ISO cloud-init, com identificador de instância novo, regeneração de chaves SSH e sem acesso por senha habilitado pelo programa. O disco depende da imagem base: conserve-a, pois um overlay não é uma cópia autossuficiente. A ferramenta **não inicia a VM**. Boot, resultado cloud-init, disponibilidade das versões, kernel, serviços, aplicações, persistência e rollback continuam exigindo teste no convidado. Configuração de acesso e matrícula também são etapas explícitas posteriores.

A compatibilidade implementada neste bloco é Debian 13 amd64. O perfil aceita outras distribuições como dados, mas o preparador recusa plataformas ainda não implementadas. Aprovar um pacote ou serviço autoriza apenas incluí-lo na réplica; não aprova hardening em produção.

```bash
python3 -m companies.labs replica plan perfil.json \
  --approve-package nginx --approve-service nginx.service

python3 -m companies.labs replica prepare perfil.json \
  --approve-package nginx --approve-service nginx.service \
  --base /CAMINHO/PRIVADO/debian13-limpo.qcow2 \
  --base-sha256 HASH_SHA256_DA_IMAGEM \
  --output /CAMINHO/PRIVADO/replica-001
```

`qemu-img` e `genisoimage` precisam estar disponíveis no computador. Perfil desconhecido, pacote não aprovado, hash incorreto, imagem encadeada/encriptada ou pasta já existente interrompem a preparação. Falhas ficam registradas em `replica.json`; a imagem base não é deliberadamente alterada. Não existe criação automática de VMs no servidor caseiro ou ao importar o módulo. Este bloco não adicionou VMs à bancada.

## Cobrança no estágio atual

O proprietário informou não ter CNPJ nem provedor de cobrança ou emissão fiscal e residir em Santo André/SP. A opção ativa é **simulação local**, sem banco, Pix real, cartão ou prefeitura. O modo de produção é recusado pelo código neste bloco.

Uma transferência Pix entre duas contas do próprio titular testa o recebimento de dinheiro. Ela não comprova recorrência, confirmação automática por um gateway, idempotência de cobranças ou emissão de nota. Aceitação de CPF e autotransações depende do provedor e precisa ser verificada antes de contratar ou testar valores reais. Nenhuma regra municipal ou elegibilidade fiscal foi presumida.

Experimente o ciclo sem cadastro e sem enviar dados financeiros:

```bash
python3 -m companies.commerce billing demo
```

A demonstração cria contas e banco temporários, uma mensalidade fictícia de R$ 99,00 para cinco máquinas, reconcilia um pagamento simulado, repete o worker, registra documento sem validade fiscal, cancela a renovação e confere o retorno ao gratuito. Apaga o estado temporário ao terminar. O valor é apenas um exemplo, sem definição de preço comercial.

No código, a porta pública é `companies.commerce.billing(estado_privado, contas, ...)`. A API permite contrato, consulta, cancelamento de renovação e `tick` pelo administrador da plataforma autenticado. Administrador de cliente consulta apenas sua organização. O simulador de provedor é parte da bancada privada do operador; não é endpoint acessível a clientes. O estado financeiro fica em SQLite próprio, privado, fora do código.

## Regras implementadas e limites

- Valores inteiros em centavos, moeda BRL e limite de máquinas explícito.
- Mensalidade por calendário, preservando o dia contratado; 31 de janeiro vai a 28/29 de fevereiro e depois a 31 de março. Datas operacionais deste protótipo são UTC.
- Uma chave estável por organização/período; repetição ou concorrência não cria duas cobranças. O adaptador de provedor precisa preservar essa mesma idempotência e consultar o estado confirmado.
- Falha de conexão deixa reconciliação pendente. Valor, moeda ou referência divergente entram em revisão e não concedem plano.
- Consulta ao provedor, e não conteúdo enviado pelo cliente, confirma o pagamento. Não há webhook HTTP público neste bloco.
- O worker não cobra meses históricos perdidos ao reiniciar. Ele prepara o período atual; política comercial de recuperação de atrasados exigirá decisão própria.
- Sete dias de tolerância após o período pago; depois a visão comercial volta ao gratuito. Um pagamento tardio de período antigo não estende outro período.
- Cancelar interrompe a criação de novas renovações. Cobranças já criadas continuam reconciliáveis; estorno, reembolso e cancelamento bancário não foram implementados.
- Plano e vagas são uma **visão comercial simulada**. Não substituem licença SG08 nem ampliam autorização do broker. Este bloco não conectou quotas financeiras ao cadastro existente de máquinas nem ao estado offline do Controller.
- Nenhuma política de cobrança desfaz hardening, reinicia máquinas ou remove recuperação.

O worker é invocado explicitamente. Nenhum timer de produção, débito automático ou cobrança a uma pessoa foi ativado. Teste de 14 dias, política comercial definitiva, checkout, recuperação de cobrança, reconciliação com banco e integração efetiva com vagas precisam de integração/piloto próprios. As decisões anteriores sobre SaaS continuam registradas e não equivalem a recursos já entregues.

## Documentos fiscais

Por padrão, o pagamento simulado fica com `fiscal=blocked_configuration`. Configurar explicitamente `fiscal_simulation=True` permite somente documento `simulated`, com referência iniciada em `SEM-VALIDADE-FISCAL-` e `fiscal_validity=false`. Isso não é NFS-e autorizada, DANFSe, recibo bancário ou escrituração fiscal.

Antes da emissão real, confirmar com contador e município a situação do prestador e a modalidade aplicável, incluindo possibilidade de atuação como pessoa física quando cabível. Depois definir provedor, ambiente de homologação, identificação do emitente/tomador, inscrição municipal e serviço/tributação/ISS, credenciais e documentos exigidos. Esses dados variam; não inventar código de serviço ou retenção.

A integração precisará validar autorização/rejeição fiscal, consultar emissão incerta antes de repetir, impedir notas duplicadas e tratar cancelamento/substituição, retenção e entrega ao cliente. Não armazenar certificados ou tokens no Git, em ZIP de distribuição ou em anexos do chat. Ausência de configuração mantém pendência visível; o pagamento não é desfeito por falha de nota.

## O que os testes provam

Testes locais exercitam SQLite, autenticação existente, isolamento entre organizações, calendário, duplicação, concorrência, falhas e retorno ao gratuito. O ensaio de disco usa qemu-img e genisoimage reais em uma imagem vazia pequena, comprovando somente formato de overlay/ISO e preservação da base. Não comprova Debian inicializado, aplicações do cliente, reboot, integração bancária ou fiscal. Consulte a qualificação da dev.9 antes de apresentar recursos como concluídos em produção.
