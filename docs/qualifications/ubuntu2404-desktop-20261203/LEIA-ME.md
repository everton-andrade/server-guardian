# Evidências Ubuntu desktop — 03/12/2026

Fonte executada na VM: `release/artifacts/server-guardian-sg-base-20261203-docs1.zip`, SHA256 `5988060ae335b2c4543f26082e33a6317bf9087c0009c8ff1bac3af0320f644c`. O checkout publicado acrescenta documentação, CI e relatórios; não é o mesmo ZIP executado.

Execute na raiz do checkout, usando as dependências Python do Controller:

```bash
python3 docs/qualifications/ubuntu2404-desktop-20261203/verificar-evidencias.py docs/qualifications/ubuntu2404-desktop-20261203/evidencias --source release/artifacts/server-guardian-sg-base-20261203-docs1.zip --project .
```

Leia relatorio.html e resultado.json. São testes de VM emulada com confiança nos pins públicos fornecidos, não certificação independente. Os discos, chaves privadas, credenciais e backups privados não estão publicados. As limitações não foram convertidas em sucesso integral.
