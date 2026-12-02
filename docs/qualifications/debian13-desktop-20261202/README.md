# Debian 13 + GNOME — código comum qualificado em 02/12/2026

Três modos, cinco controles, 15 reboots de hardening mais um com coleta desativada, 231 verificações HTTP/PostgreSQL, 128 recibos do broker e 139 respostas assinadas do Agent. Hardware emulado, imagem cloud com GNOME e kernel genérico. Uma VM; grupos lógicos não são uma frota de VMs independentes. Consulte `evidencias/profile.json` para os limites completos.

A estabilidade do Epiphany com cinco abas restauradas permanece não homologada; as verificações finais usam perfis nativos isolados, com sandbox padrão. A atualização B testa um marcador de build e preservação do estado; migrações de schema têm ensaios próprios.

Na raiz do repositório, com as dependências do Controller instaladas:

```bash
python docs/qualifications/debian13-desktop-20261202/verificar-evidencias.py   docs/qualifications/debian13-desktop-20261202/evidencias   --project-root .   --source release/artifacts/server-guardian-sg-base-20261201-01.zip
```

O verificador revalida arquivos, assinaturas e capturas de reprodução sintética. Não executa uma nova VM. Credenciais, bancos e discos da bancada não estão neste diretório.
