# Artefatos fora do Git

As imagens de VM e os ZIPs de versões anteriores ficam no arquivo local, com hashes preservados. O código mantém verificadores e relatórios históricos. Para reexecutar ensaios históricos, restaure do arquivo local os artefatos originais nos caminhos registrados antes de executar os verificadores; não os adicione novamente ao Git.

Os checks cotidianos validam a versão atual. Publicação continua exigindo os gates de aceitação nativa, integridade e assinatura do runtime entregue. Ausência de artefato antigo não comprova adulteração nem homologação nova.
