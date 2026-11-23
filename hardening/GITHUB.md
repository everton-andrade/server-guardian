# Instalação e distribuição pelo GitHub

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

A publicação ocorre depois dos testes. Tags com hífen, como v0.3.1-rc.1, geram pré-lançamentos. Se uma política da organização restringir escrita em Releases, revise as permissões do job release.

Para instalar uma release privada em um computador autorizado, autentique a CLI gh e substitua DONO/REPO e a tag pelos valores publicados:

```bash
gh release download v0.3.1 --repo DONO/REPO -p server-guardian.zip -p SHA256SUMS
sha256sum -c SHA256SUMS
unzip server-guardian.zip
cd server-guardian
sudo bash hardening/install.sh
```

Consulte INSTALAR.md para dependências e inscrição de identidades. O checksum permite comparar o arquivo com o publicado na release. A confiança na distribuição depende de quem controla o repositório e a publicação.
