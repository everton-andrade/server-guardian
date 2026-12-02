# Login do painel em navegador real

Foi reproduzido HTTP 403 no Epiphany/WebKit, em uma VM Debian 13 com GNOME: o POST do próprio formulário trazia `Sec-Fetch-Site: same-origin`, `Host: 127.0.0.1:8766` e `Origin: null`. A página enviava `Referrer-Policy: no-referrer`, que pode tornar opaca a origem de navegações POST. O cliente HTTP dos testes anteriores não reproduzia esse comportamento de navegador.

A correção usa `Referrer-Policy: same-origin`. A validação de Host/Origin, a rejeição de origens opacas e externas, o CSRF, as permissões, os cookies, as assinaturas e o broker continuam com suas verificações existentes. Referências para outros sites continuam sem referrer.

Os testes HTTP verificam a política da página, a criação da sessão na mesma origem e a rejeição de `Origin: null` e origens externas. Eles são evidência separada da repetição nativa do login no navegador; a conclusão dessa repetição é registrada no relatório da VM.

As evidências anteriores dos três modos de hardening pertencem ao artefato identificado em `docs/qualifications/debian13-cli-20261129/scope.json`. Uma correção no painel não transforma esse artefato anterior no pacote novo: a comparação dos componentes e os testes nativos adicionais devem registrar as duas identidades.
