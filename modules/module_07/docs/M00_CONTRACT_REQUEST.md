# SG07-P1 — Solicitação de contrato ao Módulo 00

## Bloqueio constatado no pacote fornecido

`sg00/security.py` aceita exclusivamente `Operation.AUDIT`, `profile='general'`,
`parameters={}`. `process()` executa somente `inventory.collect()` e anexa
manifesto que vincula o inventário. `sg00/controller.py` tem transporte de 30s,
resposta máxima de 65536 bytes e comando fixo de Agent. Portanto não existe
operação autorizada de Lynis nem entrega autenticada de arquivos brutos.

## Mudança solicitada ao mantenedor do M00 (não implementar em M07)

1. Definir operação restrita `audit.lynis` para executar binário Lynis com
   argumentos fixos, ambiente seguro, tempo limite, sem shell e sem edição de
   arquivos de configuração. Diferenciar preparo/instalação da coleta read-only.
2. Confirmar origem de instalação e allowlist de versões/binários; controlar
   privilégios mínimos via broker específico, nunca `sudo` genérico.
3. Entregar cada artefato (`report.dat`, `lynis.log`) em canal autenticado com
   integridade fim a fim, tamanho máximo, fluxo por chunks autenticados ou
   equivalente, caminho estável e proteção contra substituição/symlinks.
4. Assinar manifesto com hashes SHA-256 individuais, tamanho, versão do Lynis,
   UUID do servidor, identificador da requisição, horários, código de saída,
   timeout, completude e resultados de verificação.
5. Conectar artefatos ao mesmo request ID/nonce e cadeia de evidências do M00;
   prover verificação e modo de erro explícito. O M07 não acessará chaves.
6. Contrato de inventário do M02: disponibilizar observações coletadas na VM,
   conservando seus status e sem inferir a partir do inventário do host.

## Critério para liberar SG07-P1

Só marcar `authorized=yes` e `signed=yes` após validação verificável por M00
contra os bytes originais recebidos. Até então, toda baseline importada é
`external_unverified` e sua cobertura é `PARTIAL` ou `INCOMPLETE`.

## Observação

A API de assinatura M02 (`sg00_signing.py`) é específica para um manifesto
before/after com `before_sha256`, `after_sha256` e `comparison_sha256`; não é
um assinador genérico de Lynis. Não a reutilizar para afirmar autenticação
remota de arquivos Lynis sem contrato explícito.
