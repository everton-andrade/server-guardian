# Instalação e distribuição pelo GitHub

Para testar o repositório existente `everton-andrade/server-guardian`, comece por [TESTAR.md](../TESTAR.md). Não crie outro repositório nem execute `git init` dentro do clone. A seção abaixo sobre primeira publicação é destinada a quem está criando um repositório diferente.

## Obter um pacote de testes

Em **Actions → Test and package**, escolha uma execução bem-sucedida da branch `main`. Em **Artifacts**, baixe `server-guardian`. O conteúdo inclui o ZIP do programa e `SHA256SUMS`. Confira o checksum antes de extrair; a hash verifica o conteúdo, não autentica sozinha o autor.

Pela CLI do GitHub, em um computador com acesso ao repositório:

```sh
gh run list --repo everton-andrade/server-guardian --branch main --workflow test-and-release.yml --status success --limit 5
gh run download ID_DA_EXECUCAO --repo everton-andrade/server-guardian --name server-guardian
sha256sum -c SHA256SUMS
unzip server-guardian.zip
```

O workflow de push executa regressão, integração real com PostgreSQL, instalação/auditoria em runners Ubuntu e validação dos recibos atuais antes do empacotamento. Os jobs de runners hospedados não equivalem aos testes de boot das VMs do laboratório. Um PR com alguns jobs aprovados ou ignorados não deve ser apresentado como pacote gerado; confira o job `package` e a existência do artefato.

## Criar outro repositório

O diretório extraído do ZIP pode ser importado como raiz do repositório. O conector do chat é opcional. Para uma primeira publicação **privada**, em seu computador, com Git e a CLI gh instalados e identidade do Git configurada:

```bash
cd server-guardian
gh auth login
git init -b main
git add .
git diff --cached --stat
git commit -m "Importa Server Guardian com controle de hardlinks"
gh repo create server-guardian --private --source=. --remote=origin --push
```

Se o repositório de destino já existe, use um clone dele e revise as mudanças antes do commit. A suíte roda em push e pull request. O ZIP e o checksum aparecem como artefatos na página Actions. Para liberar uma versão aprovada:

```bash
git tag -a v0.3.1 -m "Controle de hardlinks"
git push origin v0.3.1
```

A publicação ocorre depois dos testes. Tags com hífen, como v0.3.1-rc.1, geram pré-lançamentos. Antes de criar uma tag, configure a identidade de assinatura do distribuidor nos secrets `SG_RELEASE_IDENTITY_JSON` e `SG_RELEASE_PRIVATE_KEY_B64`, conforme o workflow, e disponibilize a chave pública por canal confiável. A chave do distribuidor é distinta das identidades do Controller, do Agent e do laboratório. Não publique chaves privadas nem reutilize uma chave de cliente para assinar releases. Se uma política da organização restringir escrita em Releases, revise as permissões do job release.

Para instalar uma release privada em um computador autorizado, autentique a CLI gh e substitua DONO/REPO e a tag pelos valores publicados:

```bash
gh release download v0.3.1 --repo DONO/REPO -p server-guardian.zip -p SHA256SUMS
sha256sum -c SHA256SUMS
unzip server-guardian.zip
cd server-guardian
sudo bash hardening/install.sh
```

Consulte INSTALAR.md para dependências e inscrição de identidades. O checksum permite comparar o arquivo com o publicado na release. A confiança na distribuição depende de quem controla o repositório e a publicação.
