# Pastas de docs

[Voltar ao mapa](README.md#pastas)

Cada linha mostra o caminho, sua finalidade e a empresa responsável pelos arquivos desse ramo.

## Árvore visual

<details><summary>docs até docs/qualifications/catalog-1.2.0/noble</summary>

```mermaid
flowchart TD
    D0["docs"]
    D1["generated"]
    D0 --> D1
    D2["lab"]
    D0 --> D2
    D3["ensaio-debian13"]
    D2 --> D3
    D4["mapa"]
    D0 --> D4
    D5["qualifications"]
    D0 --> D5
    D6["access-integrity-20261209"]
    D5 --> D6
    D7["regression"]
    D6 --> D7
    D8["catalog-1.2.0"]
    D5 --> D8
    D9["debian"]
    D8 --> D9
    D10["reports"]
    D9 --> D10
    D11["api"]
    D10 --> D11
    D12["persistence"]
    D10 --> D12
    D13["jammy"]
    D8 --> D13
    D14["reports"]
    D13 --> D14
    D15["api"]
    D14 --> D15
    D16["persistence"]
    D14 --> D16
    D17["noble"]
    D8 --> D17
```

</details>

<details><summary>docs/qualifications/catalog-1.2.0/noble/reports até docs/qualifications/debian-gui-dev6-20261209/evidencias</summary>

```mermaid
flowchart TD
    D0["docs"]
    D5["qualifications"]
    D0 --> D5
    D8["catalog-1.2.0"]
    D5 --> D8
    D17["noble"]
    D8 --> D17
    D18["reports"]
    D17 --> D18
    D19["api"]
    D18 --> D19
    D20["persistence"]
    D18 --> D20
    D21["rocky"]
    D8 --> D21
    D22["reports"]
    D21 --> D22
    D23["api"]
    D22 --> D23
    D24["persistence"]
    D22 --> D24
    D25["commerce-replicas-20261210"]
    D5 --> D25
    D26["evidencias"]
    D25 --> D26
    D27["commerce-increment"]
    D26 --> D27
    D28["labs-increment"]
    D26 --> D28
    D29["regression"]
    D26 --> D29
    D30["context-optimization-20261209"]
    D5 --> D30
    D31["full"]
    D30 --> D31
    D32["selected"]
    D30 --> D32
    D33["current-checks"]
    D5 --> D33
    D34["debian-gui-dev6-20261209"]
    D5 --> D34
    D35["evidencias"]
    D34 --> D35
```

</details>

<details><summary>docs/qualifications/debian-gui-dev6-20261209/evidencias/api até docs/qualifications/debian13-cli-20261129/evidence/modes/blocos/api</summary>

```mermaid
flowchart TD
    D0["docs"]
    D5["qualifications"]
    D0 --> D5
    D34["debian-gui-dev6-20261209"]
    D5 --> D34
    D35["evidencias"]
    D34 --> D35
    D36["api"]
    D35 --> D36
    D37["gui"]
    D35 --> D37
    D38["screenshots"]
    D35 --> D38
    D39["debian13-blocos"]
    D5 --> D39
    D40["regressao-integrada"]
    D39 --> D40
    D41["debian13-cli-20261129"]
    D5 --> D41
    D42["evidence"]
    D41 --> D42
    D43["agent-lifecycle"]
    D42 --> D43
    D44["api"]
    D43 --> D44
    D45["api"]
    D42 --> D45
    D46["faults"]
    D42 --> D46
    D47["postchange-api-failure"]
    D46 --> D47
    D48["api"]
    D47 --> D48
    D49["precheck-api-failure"]
    D46 --> D49
    D50["api"]
    D49 --> D50
    D51["modes"]
    D42 --> D51
    D52["blocos"]
    D51 --> D52
    D53["api"]
    D52 --> D53
```

</details>

<details><summary>docs/qualifications/debian13-cli-20261129/evidence/modes/blocos/persistence até docs/qualifications/debian13-cli-20261202/evidencias/native/faults/postchange-api-failure/api</summary>

```mermaid
flowchart TD
    D0["docs"]
    D5["qualifications"]
    D0 --> D5
    D41["debian13-cli-20261129"]
    D5 --> D41
    D42["evidence"]
    D41 --> D42
    D51["modes"]
    D42 --> D51
    D52["blocos"]
    D51 --> D52
    D54["persistence"]
    D52 --> D54
    D55["completo"]
    D51 --> D55
    D56["api"]
    D55 --> D56
    D57["persistence"]
    D55 --> D57
    D58["passo-a-passo"]
    D51 --> D58
    D59["api"]
    D58 --> D59
    D60["persistence"]
    D58 --> D60
    D61["debian13-cli-20261130"]
    D5 --> D61
    D62["evidencias"]
    D61 --> D62
    D63["debian13-cli-20261202"]
    D5 --> D63
    D64["evidencias"]
    D63 --> D64
    D65["native"]
    D64 --> D65
    D66["agent-lifecycle"]
    D65 --> D66
    D67["api"]
    D66 --> D67
    D68["api"]
    D65 --> D68
    D69["faults"]
    D65 --> D69
    D70["postchange-api-failure"]
    D69 --> D70
    D71["api"]
    D70 --> D71
```

</details>

<details><summary>docs/qualifications/debian13-cli-20261202/evidencias/native/faults/precheck-api-failure até docs/qualifications/debian13-desktop-20261202/evidencias/desktop/functional</summary>

```mermaid
flowchart TD
    D0["docs"]
    D5["qualifications"]
    D0 --> D5
    D63["debian13-cli-20261202"]
    D5 --> D63
    D64["evidencias"]
    D63 --> D64
    D65["native"]
    D64 --> D65
    D69["faults"]
    D65 --> D69
    D72["precheck-api-failure"]
    D69 --> D72
    D73["api"]
    D72 --> D73
    D74["modes"]
    D65 --> D74
    D75["blocos"]
    D74 --> D75
    D76["api"]
    D75 --> D76
    D77["persistence"]
    D75 --> D77
    D78["completo"]
    D74 --> D78
    D79["api"]
    D78 --> D79
    D80["persistence"]
    D78 --> D80
    D81["passo-a-passo"]
    D74 --> D81
    D82["api"]
    D81 --> D82
    D83["persistence"]
    D81 --> D83
    D84["debian13-desktop-20261202"]
    D5 --> D84
    D85["evidencias"]
    D84 --> D85
    D86["desktop"]
    D85 --> D86
    D87["audio"]
    D86 --> D87
    D88["diagnostics"]
    D86 --> D88
    D89["functional"]
    D86 --> D89
```

</details>

<details><summary>docs/qualifications/debian13-desktop-20261202/evidencias/desktop/gui até docs/qualifications/diagnostics-20261209</summary>

```mermaid
flowchart TD
    D0["docs"]
    D5["qualifications"]
    D0 --> D5
    D84["debian13-desktop-20261202"]
    D5 --> D84
    D85["evidencias"]
    D84 --> D85
    D86["desktop"]
    D85 --> D86
    D90["gui"]
    D86 --> D90
    D91["qualification"]
    D86 --> D91
    D92["modes"]
    D91 --> D92
    D93["blocos"]
    D92 --> D93
    D94["api"]
    D93 --> D94
    D95["persistence"]
    D93 --> D95
    D96["completo"]
    D92 --> D96
    D97["api"]
    D96 --> D97
    D98["persistence"]
    D96 --> D98
    D99["passo-a-passo"]
    D92 --> D99
    D100["api"]
    D99 --> D100
    D101["persistence"]
    D99 --> D101
    D102["screenshots"]
    D86 --> D102
    D103["native"]
    D85 --> D103
    D104["api"]
    D103 --> D104
    D105["debian13-paridade"]
    D5 --> D105
    D106["regressao"]
    D105 --> D106
    D107["diagnostics-20261209"]
    D5 --> D107
```

</details>

<details><summary>docs/qualifications/diagnostics-20261209/regression até docs/qualifications/rocky-10.3/cases/SG-03-DMESG</summary>

```mermaid
flowchart TD
    D0["docs"]
    D5["qualifications"]
    D0 --> D5
    D107["diagnostics-20261209"]
    D5 --> D107
    D108["regression"]
    D107 --> D108
    D109["full-cycle-20261209"]
    D5 --> D109
    D110["regression"]
    D109 --> D110
    D111["holding-20261210"]
    D5 --> D111
    D112["evidencias"]
    D111 --> D112
    D113["browser"]
    D112 --> D113
    D114["report"]
    D113 --> D114
    D115["regression"]
    D112 --> D115
    D116["recuperacao-loja"]
    D5 --> D116
    D117["rede-debian13"]
    D5 --> D117
    D118["regressao"]
    D117 --> D118
    D119["response45-debian13"]
    D5 --> D119
    D120["antes"]
    D119 --> D120
    D121["ativo"]
    D119 --> D121
    D122["revertido"]
    D119 --> D122
    D123["rocky-10.3"]
    D5 --> D123
    D124["cases"]
    D123 --> D124
    D125["SG-03-DMESG"]
    D124 --> D125
```

</details>

<details><summary>docs/qualifications/rocky-10.3/cases/SG-03-DMESG/reports até docs/qualifications/rocky-10.3/cases/SG-03-KPTR/reports/rocky-a/api</summary>

```mermaid
flowchart TD
    D0["docs"]
    D5["qualifications"]
    D0 --> D5
    D123["rocky-10.3"]
    D5 --> D123
    D124["cases"]
    D123 --> D124
    D125["SG-03-DMESG"]
    D124 --> D125
    D126["reports"]
    D125 --> D126
    D127["rocky-a"]
    D126 --> D127
    D128["api"]
    D127 --> D128
    D129["persistence"]
    D127 --> D129
    D130["SG-03-FIFOS"]
    D124 --> D130
    D131["reports"]
    D130 --> D131
    D132["rocky-a"]
    D131 --> D132
    D133["api"]
    D132 --> D133
    D134["persistence"]
    D132 --> D134
    D135["SG-03-HARDLINKS"]
    D124 --> D135
    D136["reports"]
    D135 --> D136
    D137["rocky-a"]
    D136 --> D137
    D138["api"]
    D137 --> D138
    D139["persistence"]
    D137 --> D139
    D140["SG-03-KPTR"]
    D124 --> D140
    D141["reports"]
    D140 --> D141
    D142["rocky-a"]
    D141 --> D142
    D143["api"]
    D142 --> D143
```

</details>

<details><summary>docs/qualifications/rocky-10.3/cases/SG-03-KPTR/reports/rocky-a/persistence até docs/qualifications/rocky-10.3/cases/groups-peer/reports</summary>

```mermaid
flowchart TD
    D0["docs"]
    D5["qualifications"]
    D0 --> D5
    D123["rocky-10.3"]
    D5 --> D123
    D124["cases"]
    D123 --> D124
    D140["SG-03-KPTR"]
    D124 --> D140
    D141["reports"]
    D140 --> D141
    D142["rocky-a"]
    D141 --> D142
    D144["persistence"]
    D142 --> D144
    D145["SG-03-SUID-DUMPS"]
    D124 --> D145
    D146["reports"]
    D145 --> D146
    D147["rocky-a"]
    D146 --> D147
    D148["api"]
    D147 --> D148
    D149["persistence"]
    D147 --> D149
    D150["combined"]
    D124 --> D150
    D151["reports"]
    D150 --> D151
    D152["rocky-a"]
    D151 --> D152
    D153["api"]
    D152 --> D153
    D154["faults"]
    D124 --> D154
    D155["reports"]
    D154 --> D155
    D156["rocky-a"]
    D155 --> D156
    D157["api"]
    D156 --> D157
    D158["faults"]
    D156 --> D158
    D159["faults-808371f6-9758-4e57-8456-16258b7575d9"]
    D158 --> D159
    D160["groups-peer"]
    D124 --> D160
    D161["reports"]
    D160 --> D161
```

</details>

<details><summary>docs/qualifications/rocky-10.3/cases/groups-peer/reports/rocky-b até docs/qualifications/rocky-10.3/cases/password/reports/rocky-a/api</summary>

```mermaid
flowchart TD
    D0["docs"]
    D5["qualifications"]
    D0 --> D5
    D123["rocky-10.3"]
    D5 --> D123
    D124["cases"]
    D123 --> D124
    D160["groups-peer"]
    D124 --> D160
    D161["reports"]
    D160 --> D161
    D162["rocky-b"]
    D161 --> D162
    D163["api"]
    D162 --> D163
    D164["groups-pilot"]
    D124 --> D164
    D165["reports"]
    D164 --> D165
    D166["rocky-a"]
    D165 --> D166
    D167["api"]
    D166 --> D167
    D168["pair-controller"]
    D124 --> D168
    D169["reports"]
    D168 --> D169
    D170["rocky-a"]
    D169 --> D170
    D171["api"]
    D170 --> D171
    D172["pair-peer"]
    D124 --> D172
    D173["reports"]
    D172 --> D173
    D174["rocky-b"]
    D173 --> D174
    D175["api"]
    D174 --> D175
    D176["password"]
    D124 --> D176
    D177["reports"]
    D176 --> D177
    D178["rocky-a"]
    D177 --> D178
    D179["api"]
    D178 --> D179
```

</details>

<details><summary>docs/qualifications/rocky-10.3/reports até docs/qualifications/training-20261210/evidencias</summary>

```mermaid
flowchart TD
    D0["docs"]
    D5["qualifications"]
    D0 --> D5
    D123["rocky-10.3"]
    D5 --> D123
    D180["reports"]
    D123 --> D180
    D181["combined-SG-03-DMESG"]
    D180 --> D181
    D182["combined-SG-03-FIFOS"]
    D180 --> D182
    D183["combined-SG-03-HARDLINKS"]
    D180 --> D183
    D184["combined-SG-03-KPTR"]
    D180 --> D184
    D185["combined-SG-03-SUID-DUMPS"]
    D180 --> D185
    D186["external-drift"]
    D180 --> D186
    D187["group-pilot-failure"]
    D180 --> D187
    D188["group-success"]
    D180 --> D188
    D189["missing-declaration"]
    D180 --> D189
    D190["native-controller-agent"]
    D180 --> D190
    D191["package-provenance"]
    D180 --> D191
    D192["regression"]
    D180 --> D192
    D193["saas-cli-20261204"]
    D5 --> D193
    D194["saas-seven-20261209"]
    D5 --> D194
    D195["regression"]
    D194 --> D195
    D196["training-20261210"]
    D5 --> D196
    D197["evidencias"]
    D196 --> D197
```

</details>

<details><summary>docs/qualifications/training-20261210/evidencias/regression até docs/security</summary>

```mermaid
flowchart TD
    D0["docs"]
    D5["qualifications"]
    D0 --> D5
    D196["training-20261210"]
    D5 --> D196
    D197["evidencias"]
    D196 --> D197
    D198["regression"]
    D197 --> D198
    D199["sample-report"]
    D197 --> D199
    D200["screenshots"]
    D197 --> D200
    D201["ubuntu2404-desktop-20261203"]
    D5 --> D201
    D202["capturas"]
    D201 --> D202
    D203["evidencias"]
    D201 --> D203
    D204["api"]
    D203 --> D204
    D205["diagnostics"]
    D203 --> D205
    D206["screenshots"]
    D203 --> D206
    D207["ubuntu2404-server-20261203"]
    D5 --> D207
    D208["evidencias"]
    D207 --> D208
    D209["api"]
    D208 --> D209
    D210["saas"]
    D0 --> D210
    D211["exemplos"]
    D210 --> D211
    D212["security"]
    D0 --> D212
```

</details>

- [docs](..) — Consultar guias, contratos operacionais e resultados dos ensaios. **audit, labs, platform**.

## generated

- [docs/generated](../generated) — Consultar documentação gerada. **platform**.

## lab

- [docs/lab](../lab) — Preparar convidados, aplicar perfis experimentais e medir recuperação. **labs**.
- [docs/lab/ensaio-debian13](../lab/ensaio-debian13) — Repetir a comparação Debian com uma API e dados sintéticos. **labs**.

## mapa

- [docs/mapa](.) — Navegar por pastas e operações. **platform**.

## qualifications

- [docs/qualifications](../qualifications) — Consultar resultados de homologação por cenário. **audit**.
- [docs/qualifications/access-integrity-20261209](../qualifications/access-integrity-20261209) — Resultados de access-integrity-20261209 · access integrity 20261209. **audit**.
- [docs/qualifications/access-integrity-20261209/regression](../qualifications/access-integrity-20261209/regression) — Resultados de access-integrity-20261209 · regressão de software. **audit**.
- [docs/qualifications/catalog-1.2.0](../qualifications/catalog-1.2.0) — Resultados de catalog-1.2.0 · catalog 1.2.0. **audit**.
- [docs/qualifications/catalog-1.2.0/debian](../qualifications/catalog-1.2.0/debian) — Resultados de catalog-1.2.0 · debian. **audit**.
- [docs/qualifications/catalog-1.2.0/debian/reports](../qualifications/catalog-1.2.0/debian/reports) — Resultados de catalog-1.2.0 · reports. **audit**.
- [docs/qualifications/catalog-1.2.0/debian/reports/api](../qualifications/catalog-1.2.0/debian/reports/api) — Resultados de catalog-1.2.0 · contratos da API. **audit**.
- [docs/qualifications/catalog-1.2.0/debian/reports/persistence](../qualifications/catalog-1.2.0/debian/reports/persistence) — Resultados de catalog-1.2.0 · persistência após reboot. **audit**.
- [docs/qualifications/catalog-1.2.0/jammy](../qualifications/catalog-1.2.0/jammy) — Resultados de catalog-1.2.0 · jammy. **audit**.
- [docs/qualifications/catalog-1.2.0/jammy/reports](../qualifications/catalog-1.2.0/jammy/reports) — Resultados de catalog-1.2.0 · reports. **audit**.
- [docs/qualifications/catalog-1.2.0/jammy/reports/api](../qualifications/catalog-1.2.0/jammy/reports/api) — Resultados de catalog-1.2.0 · contratos da API. **audit**.
- [docs/qualifications/catalog-1.2.0/jammy/reports/persistence](../qualifications/catalog-1.2.0/jammy/reports/persistence) — Resultados de catalog-1.2.0 · persistência após reboot. **audit**.
- [docs/qualifications/catalog-1.2.0/noble](../qualifications/catalog-1.2.0/noble) — Resultados de catalog-1.2.0 · noble. **audit**.
- [docs/qualifications/catalog-1.2.0/noble/reports](../qualifications/catalog-1.2.0/noble/reports) — Resultados de catalog-1.2.0 · reports. **audit**.
- [docs/qualifications/catalog-1.2.0/noble/reports/api](../qualifications/catalog-1.2.0/noble/reports/api) — Resultados de catalog-1.2.0 · contratos da API. **audit**.
- [docs/qualifications/catalog-1.2.0/noble/reports/persistence](../qualifications/catalog-1.2.0/noble/reports/persistence) — Resultados de catalog-1.2.0 · persistência após reboot. **audit**.
- [docs/qualifications/catalog-1.2.0/rocky](../qualifications/catalog-1.2.0/rocky) — Resultados de catalog-1.2.0 · rocky. **audit**.
- [docs/qualifications/catalog-1.2.0/rocky/reports](../qualifications/catalog-1.2.0/rocky/reports) — Resultados de catalog-1.2.0 · reports. **audit**.
- [docs/qualifications/catalog-1.2.0/rocky/reports/api](../qualifications/catalog-1.2.0/rocky/reports/api) — Resultados de catalog-1.2.0 · contratos da API. **audit**.
- [docs/qualifications/catalog-1.2.0/rocky/reports/persistence](../qualifications/catalog-1.2.0/rocky/reports/persistence) — Resultados de catalog-1.2.0 · persistência após reboot. **audit**.
- [docs/qualifications/commerce-replicas-20261210](../qualifications/commerce-replicas-20261210) — Resultados de commerce-replicas-20261210 · commerce replicas 20261210. **audit**.
- [docs/qualifications/commerce-replicas-20261210/evidencias](../qualifications/commerce-replicas-20261210/evidencias) — Resultados de commerce-replicas-20261210 · evidencias. **audit**.
- [docs/qualifications/commerce-replicas-20261210/evidencias/commerce-increment](../qualifications/commerce-replicas-20261210/evidencias/commerce-increment) — Resultados de commerce-replicas-20261210 · commerce increment. **audit**.
- [docs/qualifications/commerce-replicas-20261210/evidencias/labs-increment](../qualifications/commerce-replicas-20261210/evidencias/labs-increment) — Resultados de commerce-replicas-20261210 · labs increment. **audit**.
- [docs/qualifications/commerce-replicas-20261210/evidencias/regression](../qualifications/commerce-replicas-20261210/evidencias/regression) — Resultados de commerce-replicas-20261210 · regressão de software. **audit**.
- [docs/qualifications/context-optimization-20261209](../qualifications/context-optimization-20261209) — Resultados de context-optimization-20261209 · context optimization 20261209. **audit**.
- [docs/qualifications/context-optimization-20261209/full](../qualifications/context-optimization-20261209/full) — Resultados de context-optimization-20261209 · full. **audit**.
- [docs/qualifications/context-optimization-20261209/selected](../qualifications/context-optimization-20261209/selected) — Resultados de context-optimization-20261209 · selected. **audit**.
- [docs/qualifications/current-checks](../qualifications/current-checks) — Resultados de current-checks · current checks. **audit**.
- [docs/qualifications/debian-gui-dev6-20261209](../qualifications/debian-gui-dev6-20261209) — Resultados de debian-gui-dev6-20261209 · debian gui dev6 20261209. **audit**.
- [docs/qualifications/debian-gui-dev6-20261209/evidencias](../qualifications/debian-gui-dev6-20261209/evidencias) — Resultados de debian-gui-dev6-20261209 · evidencias. **audit**.
- [docs/qualifications/debian-gui-dev6-20261209/evidencias/api](../qualifications/debian-gui-dev6-20261209/evidencias/api) — Resultados de debian-gui-dev6-20261209 · contratos da API. **audit**.
- [docs/qualifications/debian-gui-dev6-20261209/evidencias/gui](../qualifications/debian-gui-dev6-20261209/evidencias/gui) — Resultados de debian-gui-dev6-20261209 · sessão gráfica. **audit**.
- [docs/qualifications/debian-gui-dev6-20261209/evidencias/screenshots](../qualifications/debian-gui-dev6-20261209/evidencias/screenshots) — Resultados de debian-gui-dev6-20261209 · capturas da sessão gráfica. **audit**.
- [docs/qualifications/debian13-blocos](../qualifications/debian13-blocos) — Resultados de debian13-blocos · debian13 blocos. **audit**.
- [docs/qualifications/debian13-blocos/regressao-integrada](../qualifications/debian13-blocos/regressao-integrada) — Resultados de debian13-blocos · regressao integrada. **audit**.
- [docs/qualifications/debian13-cli-20261129](../qualifications/debian13-cli-20261129) — Resultados de debian13-cli-20261129 · debian13 cli 20261129. **audit**.
- [docs/qualifications/debian13-cli-20261129/evidence](../qualifications/debian13-cli-20261129/evidence) — Resultados de debian13-cli-20261129 · evidence. **audit**.
- [docs/qualifications/debian13-cli-20261129/evidence/agent-lifecycle](../qualifications/debian13-cli-20261129/evidence/agent-lifecycle) — Resultados de debian13-cli-20261129 · agent lifecycle. **audit**.
- [docs/qualifications/debian13-cli-20261129/evidence/agent-lifecycle/api](../qualifications/debian13-cli-20261129/evidence/agent-lifecycle/api) — Resultados de debian13-cli-20261129 · contratos da API. **audit**.
- [docs/qualifications/debian13-cli-20261129/evidence/api](../qualifications/debian13-cli-20261129/evidence/api) — Resultados de debian13-cli-20261129 · contratos da API. **audit**.
- [docs/qualifications/debian13-cli-20261129/evidence/faults](../qualifications/debian13-cli-20261129/evidence/faults) — Resultados de debian13-cli-20261129 · falhas induzidas. **audit**.
- [docs/qualifications/debian13-cli-20261129/evidence/faults/postchange-api-failure](../qualifications/debian13-cli-20261129/evidence/faults/postchange-api-failure) — Resultados de debian13-cli-20261129 · postchange api failure. **audit**.
- [docs/qualifications/debian13-cli-20261129/evidence/faults/postchange-api-failure/api](../qualifications/debian13-cli-20261129/evidence/faults/postchange-api-failure/api) — Resultados de debian13-cli-20261129 · contratos da API. **audit**.
- [docs/qualifications/debian13-cli-20261129/evidence/faults/precheck-api-failure](../qualifications/debian13-cli-20261129/evidence/faults/precheck-api-failure) — Resultados de debian13-cli-20261129 · precheck api failure. **audit**.
- [docs/qualifications/debian13-cli-20261129/evidence/faults/precheck-api-failure/api](../qualifications/debian13-cli-20261129/evidence/faults/precheck-api-failure/api) — Resultados de debian13-cli-20261129 · contratos da API. **audit**.
- [docs/qualifications/debian13-cli-20261129/evidence/modes](../qualifications/debian13-cli-20261129/evidence/modes) — Resultados de debian13-cli-20261129 · modos de aplicação. **audit**.
- [docs/qualifications/debian13-cli-20261129/evidence/modes/blocos](../qualifications/debian13-cli-20261129/evidence/modes/blocos) — Resultados de debian13-cli-20261129 · blocos. **audit**.
- [docs/qualifications/debian13-cli-20261129/evidence/modes/blocos/api](../qualifications/debian13-cli-20261129/evidence/modes/blocos/api) — Resultados de debian13-cli-20261129 · contratos da API. **audit**.
- [docs/qualifications/debian13-cli-20261129/evidence/modes/blocos/persistence](../qualifications/debian13-cli-20261129/evidence/modes/blocos/persistence) — Resultados de debian13-cli-20261129 · persistência após reboot. **audit**.
- [docs/qualifications/debian13-cli-20261129/evidence/modes/completo](../qualifications/debian13-cli-20261129/evidence/modes/completo) — Resultados de debian13-cli-20261129 · completo. **audit**.
- [docs/qualifications/debian13-cli-20261129/evidence/modes/completo/api](../qualifications/debian13-cli-20261129/evidence/modes/completo/api) — Resultados de debian13-cli-20261129 · contratos da API. **audit**.
- [docs/qualifications/debian13-cli-20261129/evidence/modes/completo/persistence](../qualifications/debian13-cli-20261129/evidence/modes/completo/persistence) — Resultados de debian13-cli-20261129 · persistência após reboot. **audit**.
- [docs/qualifications/debian13-cli-20261129/evidence/modes/passo-a-passo](../qualifications/debian13-cli-20261129/evidence/modes/passo-a-passo) — Resultados de debian13-cli-20261129 · passo a passo. **audit**.
- [docs/qualifications/debian13-cli-20261129/evidence/modes/passo-a-passo/api](../qualifications/debian13-cli-20261129/evidence/modes/passo-a-passo/api) — Resultados de debian13-cli-20261129 · contratos da API. **audit**.
- [docs/qualifications/debian13-cli-20261129/evidence/modes/passo-a-passo/persistence](../qualifications/debian13-cli-20261129/evidence/modes/passo-a-passo/persistence) — Resultados de debian13-cli-20261129 · persistência após reboot. **audit**.
- [docs/qualifications/debian13-cli-20261130](../qualifications/debian13-cli-20261130) — Resultados de debian13-cli-20261130 · debian13 cli 20261130. **audit**.
- [docs/qualifications/debian13-cli-20261130/evidencias](../qualifications/debian13-cli-20261130/evidencias) — Resultados de debian13-cli-20261130 · evidencias. **audit**.
- [docs/qualifications/debian13-cli-20261202](../qualifications/debian13-cli-20261202) — Resultados de debian13-cli-20261202 · debian13 cli 20261202. **audit**.
- [docs/qualifications/debian13-cli-20261202/evidencias](../qualifications/debian13-cli-20261202/evidencias) — Resultados de debian13-cli-20261202 · evidencias. **audit**.
- [docs/qualifications/debian13-cli-20261202/evidencias/native](../qualifications/debian13-cli-20261202/evidencias/native) — Resultados de debian13-cli-20261202 · native. **audit**.
- [docs/qualifications/debian13-cli-20261202/evidencias/native/agent-lifecycle](../qualifications/debian13-cli-20261202/evidencias/native/agent-lifecycle) — Resultados de debian13-cli-20261202 · agent lifecycle. **audit**.
- [docs/qualifications/debian13-cli-20261202/evidencias/native/agent-lifecycle/api](../qualifications/debian13-cli-20261202/evidencias/native/agent-lifecycle/api) — Resultados de debian13-cli-20261202 · contratos da API. **audit**.
- [docs/qualifications/debian13-cli-20261202/evidencias/native/api](../qualifications/debian13-cli-20261202/evidencias/native/api) — Resultados de debian13-cli-20261202 · contratos da API. **audit**.
- [docs/qualifications/debian13-cli-20261202/evidencias/native/faults](../qualifications/debian13-cli-20261202/evidencias/native/faults) — Resultados de debian13-cli-20261202 · falhas induzidas. **audit**.
- [docs/qualifications/debian13-cli-20261202/evidencias/native/faults/postchange-api-failure](../qualifications/debian13-cli-20261202/evidencias/native/faults/postchange-api-failure) — Resultados de debian13-cli-20261202 · postchange api failure. **audit**.
- [docs/qualifications/debian13-cli-20261202/evidencias/native/faults/postchange-api-failure/api](../qualifications/debian13-cli-20261202/evidencias/native/faults/postchange-api-failure/api) — Resultados de debian13-cli-20261202 · contratos da API. **audit**.
- [docs/qualifications/debian13-cli-20261202/evidencias/native/faults/precheck-api-failure](../qualifications/debian13-cli-20261202/evidencias/native/faults/precheck-api-failure) — Resultados de debian13-cli-20261202 · precheck api failure. **audit**.
- [docs/qualifications/debian13-cli-20261202/evidencias/native/faults/precheck-api-failure/api](../qualifications/debian13-cli-20261202/evidencias/native/faults/precheck-api-failure/api) — Resultados de debian13-cli-20261202 · contratos da API. **audit**.
- [docs/qualifications/debian13-cli-20261202/evidencias/native/modes](../qualifications/debian13-cli-20261202/evidencias/native/modes) — Resultados de debian13-cli-20261202 · modos de aplicação. **audit**.
- [docs/qualifications/debian13-cli-20261202/evidencias/native/modes/blocos](../qualifications/debian13-cli-20261202/evidencias/native/modes/blocos) — Resultados de debian13-cli-20261202 · blocos. **audit**.
- [docs/qualifications/debian13-cli-20261202/evidencias/native/modes/blocos/api](../qualifications/debian13-cli-20261202/evidencias/native/modes/blocos/api) — Resultados de debian13-cli-20261202 · contratos da API. **audit**.
- [docs/qualifications/debian13-cli-20261202/evidencias/native/modes/blocos/persistence](../qualifications/debian13-cli-20261202/evidencias/native/modes/blocos/persistence) — Resultados de debian13-cli-20261202 · persistência após reboot. **audit**.
- [docs/qualifications/debian13-cli-20261202/evidencias/native/modes/completo](../qualifications/debian13-cli-20261202/evidencias/native/modes/completo) — Resultados de debian13-cli-20261202 · completo. **audit**.
- [docs/qualifications/debian13-cli-20261202/evidencias/native/modes/completo/api](../qualifications/debian13-cli-20261202/evidencias/native/modes/completo/api) — Resultados de debian13-cli-20261202 · contratos da API. **audit**.
- [docs/qualifications/debian13-cli-20261202/evidencias/native/modes/completo/persistence](../qualifications/debian13-cli-20261202/evidencias/native/modes/completo/persistence) — Resultados de debian13-cli-20261202 · persistência após reboot. **audit**.
- [docs/qualifications/debian13-cli-20261202/evidencias/native/modes/passo-a-passo](../qualifications/debian13-cli-20261202/evidencias/native/modes/passo-a-passo) — Resultados de debian13-cli-20261202 · passo a passo. **audit**.
- [docs/qualifications/debian13-cli-20261202/evidencias/native/modes/passo-a-passo/api](../qualifications/debian13-cli-20261202/evidencias/native/modes/passo-a-passo/api) — Resultados de debian13-cli-20261202 · contratos da API. **audit**.
- [docs/qualifications/debian13-cli-20261202/evidencias/native/modes/passo-a-passo/persistence](../qualifications/debian13-cli-20261202/evidencias/native/modes/passo-a-passo/persistence) — Resultados de debian13-cli-20261202 · persistência após reboot. **audit**.
- [docs/qualifications/debian13-desktop-20261202](../qualifications/debian13-desktop-20261202) — Resultados de debian13-desktop-20261202 · debian13 desktop 20261202. **audit**.
- [docs/qualifications/debian13-desktop-20261202/evidencias](../qualifications/debian13-desktop-20261202/evidencias) — Resultados de debian13-desktop-20261202 · evidencias. **audit**.
- [docs/qualifications/debian13-desktop-20261202/evidencias/desktop](../qualifications/debian13-desktop-20261202/evidencias/desktop) — Resultados de debian13-desktop-20261202 · desktop. **audit**.
- [docs/qualifications/debian13-desktop-20261202/evidencias/desktop/audio](../qualifications/debian13-desktop-20261202/evidencias/desktop/audio) — Resultados de debian13-desktop-20261202 · áudio virtual. **audit**.
- [docs/qualifications/debian13-desktop-20261202/evidencias/desktop/diagnostics](../qualifications/debian13-desktop-20261202/evidencias/desktop/diagnostics) — Resultados de debian13-desktop-20261202 · diagnostics. **audit**.
- [docs/qualifications/debian13-desktop-20261202/evidencias/desktop/functional](../qualifications/debian13-desktop-20261202/evidencias/desktop/functional) — Resultados de debian13-desktop-20261202 · functional. **audit**.
- [docs/qualifications/debian13-desktop-20261202/evidencias/desktop/gui](../qualifications/debian13-desktop-20261202/evidencias/desktop/gui) — Resultados de debian13-desktop-20261202 · sessão gráfica. **audit**.
- [docs/qualifications/debian13-desktop-20261202/evidencias/desktop/qualification](../qualifications/debian13-desktop-20261202/evidencias/desktop/qualification) — Resultados de debian13-desktop-20261202 · qualification. **audit**.
- [docs/qualifications/debian13-desktop-20261202/evidencias/desktop/qualification/modes](../qualifications/debian13-desktop-20261202/evidencias/desktop/qualification/modes) — Resultados de debian13-desktop-20261202 · modos de aplicação. **audit**.
- [docs/qualifications/debian13-desktop-20261202/evidencias/desktop/qualification/modes/blocos](../qualifications/debian13-desktop-20261202/evidencias/desktop/qualification/modes/blocos) — Resultados de debian13-desktop-20261202 · blocos. **audit**.
- [docs/qualifications/debian13-desktop-20261202/evidencias/desktop/qualification/modes/blocos/api](../qualifications/debian13-desktop-20261202/evidencias/desktop/qualification/modes/blocos/api) — Resultados de debian13-desktop-20261202 · contratos da API. **audit**.
- [docs/qualifications/debian13-desktop-20261202/evidencias/desktop/qualification/modes/blocos/persistence](../qualifications/debian13-desktop-20261202/evidencias/desktop/qualification/modes/blocos/persistence) — Resultados de debian13-desktop-20261202 · persistência após reboot. **audit**.
- [docs/qualifications/debian13-desktop-20261202/evidencias/desktop/qualification/modes/completo](../qualifications/debian13-desktop-20261202/evidencias/desktop/qualification/modes/completo) — Resultados de debian13-desktop-20261202 · completo. **audit**.
- [docs/qualifications/debian13-desktop-20261202/evidencias/desktop/qualification/modes/completo/api](../qualifications/debian13-desktop-20261202/evidencias/desktop/qualification/modes/completo/api) — Resultados de debian13-desktop-20261202 · contratos da API. **audit**.
- [docs/qualifications/debian13-desktop-20261202/evidencias/desktop/qualification/modes/completo/persistence](../qualifications/debian13-desktop-20261202/evidencias/desktop/qualification/modes/completo/persistence) — Resultados de debian13-desktop-20261202 · persistência após reboot. **audit**.
- [docs/qualifications/debian13-desktop-20261202/evidencias/desktop/qualification/modes/passo-a-passo](../qualifications/debian13-desktop-20261202/evidencias/desktop/qualification/modes/passo-a-passo) — Resultados de debian13-desktop-20261202 · passo a passo. **audit**.
- [docs/qualifications/debian13-desktop-20261202/evidencias/desktop/qualification/modes/passo-a-passo/api](../qualifications/debian13-desktop-20261202/evidencias/desktop/qualification/modes/passo-a-passo/api) — Resultados de debian13-desktop-20261202 · contratos da API. **audit**.
- [docs/qualifications/debian13-desktop-20261202/evidencias/desktop/qualification/modes/passo-a-passo/persistence](../qualifications/debian13-desktop-20261202/evidencias/desktop/qualification/modes/passo-a-passo/persistence) — Resultados de debian13-desktop-20261202 · persistência após reboot. **audit**.
- [docs/qualifications/debian13-desktop-20261202/evidencias/desktop/screenshots](../qualifications/debian13-desktop-20261202/evidencias/desktop/screenshots) — Resultados de debian13-desktop-20261202 · capturas da sessão gráfica. **audit**.
- [docs/qualifications/debian13-desktop-20261202/evidencias/native](../qualifications/debian13-desktop-20261202/evidencias/native) — Resultados de debian13-desktop-20261202 · native. **audit**.
- [docs/qualifications/debian13-desktop-20261202/evidencias/native/api](../qualifications/debian13-desktop-20261202/evidencias/native/api) — Resultados de debian13-desktop-20261202 · contratos da API. **audit**.
- [docs/qualifications/debian13-paridade](../qualifications/debian13-paridade) — Resultados de debian13-paridade · debian13 paridade. **audit**.
- [docs/qualifications/debian13-paridade/regressao](../qualifications/debian13-paridade/regressao) — Resultados de debian13-paridade · regressão de software. **audit**.
- [docs/qualifications/diagnostics-20261209](../qualifications/diagnostics-20261209) — Resultados de diagnostics-20261209 · diagnostics 20261209. **audit**.
- [docs/qualifications/diagnostics-20261209/regression](../qualifications/diagnostics-20261209/regression) — Resultados de diagnostics-20261209 · regressão de software. **audit**.
- [docs/qualifications/full-cycle-20261209](../qualifications/full-cycle-20261209) — Resultados de full-cycle-20261209 · full cycle 20261209. **audit**.
- [docs/qualifications/full-cycle-20261209/regression](../qualifications/full-cycle-20261209/regression) — Resultados de full-cycle-20261209 · regressão de software. **audit**.
- [docs/qualifications/holding-20261210](../qualifications/holding-20261210) — Resultados de holding-20261210 · holding 20261210. **audit**.
- [docs/qualifications/holding-20261210/evidencias](../qualifications/holding-20261210/evidencias) — Resultados de holding-20261210 · evidencias. **audit**.
- [docs/qualifications/holding-20261210/evidencias/browser](../qualifications/holding-20261210/evidencias/browser) — Resultados de holding-20261210 · browser. **audit**.
- [docs/qualifications/holding-20261210/evidencias/browser/report](../qualifications/holding-20261210/evidencias/browser/report) — Resultados de holding-20261210 · report. **audit**.
- [docs/qualifications/holding-20261210/evidencias/regression](../qualifications/holding-20261210/evidencias/regression) — Resultados de holding-20261210 · regressão de software. **audit**.
- [docs/qualifications/recuperacao-loja](../qualifications/recuperacao-loja) — Resultados de recuperacao-loja · recuperacao loja. **audit**.
- [docs/qualifications/rede-debian13](../qualifications/rede-debian13) — Resultados de rede-debian13 · rede debian13. **audit**.
- [docs/qualifications/rede-debian13/regressao](../qualifications/rede-debian13/regressao) — Resultados de rede-debian13 · regressão de software. **audit**.
- [docs/qualifications/response45-debian13](../qualifications/response45-debian13) — Resultados de response45-debian13 · response45 debian13. **audit**.
- [docs/qualifications/response45-debian13/antes](../qualifications/response45-debian13/antes) — Resultados de response45-debian13 · referência inicial. **audit**.
- [docs/qualifications/response45-debian13/ativo](../qualifications/response45-debian13/ativo) — Resultados de response45-debian13 · perfil ativo. **audit**.
- [docs/qualifications/response45-debian13/revertido](../qualifications/response45-debian13/revertido) — Resultados de response45-debian13 · recuperação. **audit**.
- [docs/qualifications/rocky-10.3](../qualifications/rocky-10.3) — Resultados de rocky-10.3 · rocky 10.3. **audit**.
- [docs/qualifications/rocky-10.3/cases](../qualifications/rocky-10.3/cases) — Resultados de rocky-10.3 · cases. **audit**.
- [docs/qualifications/rocky-10.3/cases/SG-03-DMESG](../qualifications/rocky-10.3/cases/SG-03-DMESG) — Resultados de rocky-10.3 · SG 03 DMESG. **audit**.
- [docs/qualifications/rocky-10.3/cases/SG-03-DMESG/reports](../qualifications/rocky-10.3/cases/SG-03-DMESG/reports) — Resultados de rocky-10.3 · reports. **audit**.
- [docs/qualifications/rocky-10.3/cases/SG-03-DMESG/reports/rocky-a](../qualifications/rocky-10.3/cases/SG-03-DMESG/reports/rocky-a) — Resultados de rocky-10.3 · rocky a. **audit**.
- [docs/qualifications/rocky-10.3/cases/SG-03-DMESG/reports/rocky-a/api](../qualifications/rocky-10.3/cases/SG-03-DMESG/reports/rocky-a/api) — Resultados de rocky-10.3 · contratos da API. **audit**.
- [docs/qualifications/rocky-10.3/cases/SG-03-DMESG/reports/rocky-a/persistence](../qualifications/rocky-10.3/cases/SG-03-DMESG/reports/rocky-a/persistence) — Resultados de rocky-10.3 · persistência após reboot. **audit**.
- [docs/qualifications/rocky-10.3/cases/SG-03-FIFOS](../qualifications/rocky-10.3/cases/SG-03-FIFOS) — Resultados de rocky-10.3 · SG 03 FIFOS. **audit**.
- [docs/qualifications/rocky-10.3/cases/SG-03-FIFOS/reports](../qualifications/rocky-10.3/cases/SG-03-FIFOS/reports) — Resultados de rocky-10.3 · reports. **audit**.
- [docs/qualifications/rocky-10.3/cases/SG-03-FIFOS/reports/rocky-a](../qualifications/rocky-10.3/cases/SG-03-FIFOS/reports/rocky-a) — Resultados de rocky-10.3 · rocky a. **audit**.
- [docs/qualifications/rocky-10.3/cases/SG-03-FIFOS/reports/rocky-a/api](../qualifications/rocky-10.3/cases/SG-03-FIFOS/reports/rocky-a/api) — Resultados de rocky-10.3 · contratos da API. **audit**.
- [docs/qualifications/rocky-10.3/cases/SG-03-FIFOS/reports/rocky-a/persistence](../qualifications/rocky-10.3/cases/SG-03-FIFOS/reports/rocky-a/persistence) — Resultados de rocky-10.3 · persistência após reboot. **audit**.
- [docs/qualifications/rocky-10.3/cases/SG-03-HARDLINKS](../qualifications/rocky-10.3/cases/SG-03-HARDLINKS) — Resultados de rocky-10.3 · SG 03 HARDLINKS. **audit**.
- [docs/qualifications/rocky-10.3/cases/SG-03-HARDLINKS/reports](../qualifications/rocky-10.3/cases/SG-03-HARDLINKS/reports) — Resultados de rocky-10.3 · reports. **audit**.
- [docs/qualifications/rocky-10.3/cases/SG-03-HARDLINKS/reports/rocky-a](../qualifications/rocky-10.3/cases/SG-03-HARDLINKS/reports/rocky-a) — Resultados de rocky-10.3 · rocky a. **audit**.
- [docs/qualifications/rocky-10.3/cases/SG-03-HARDLINKS/reports/rocky-a/api](../qualifications/rocky-10.3/cases/SG-03-HARDLINKS/reports/rocky-a/api) — Resultados de rocky-10.3 · contratos da API. **audit**.
- [docs/qualifications/rocky-10.3/cases/SG-03-HARDLINKS/reports/rocky-a/persistence](../qualifications/rocky-10.3/cases/SG-03-HARDLINKS/reports/rocky-a/persistence) — Resultados de rocky-10.3 · persistência após reboot. **audit**.
- [docs/qualifications/rocky-10.3/cases/SG-03-KPTR](../qualifications/rocky-10.3/cases/SG-03-KPTR) — Resultados de rocky-10.3 · SG 03 KPTR. **audit**.
- [docs/qualifications/rocky-10.3/cases/SG-03-KPTR/reports](../qualifications/rocky-10.3/cases/SG-03-KPTR/reports) — Resultados de rocky-10.3 · reports. **audit**.
- [docs/qualifications/rocky-10.3/cases/SG-03-KPTR/reports/rocky-a](../qualifications/rocky-10.3/cases/SG-03-KPTR/reports/rocky-a) — Resultados de rocky-10.3 · rocky a. **audit**.
- [docs/qualifications/rocky-10.3/cases/SG-03-KPTR/reports/rocky-a/api](../qualifications/rocky-10.3/cases/SG-03-KPTR/reports/rocky-a/api) — Resultados de rocky-10.3 · contratos da API. **audit**.
- [docs/qualifications/rocky-10.3/cases/SG-03-KPTR/reports/rocky-a/persistence](../qualifications/rocky-10.3/cases/SG-03-KPTR/reports/rocky-a/persistence) — Resultados de rocky-10.3 · persistência após reboot. **audit**.
- [docs/qualifications/rocky-10.3/cases/SG-03-SUID-DUMPS](../qualifications/rocky-10.3/cases/SG-03-SUID-DUMPS) — Resultados de rocky-10.3 · SG 03 SUID DUMPS. **audit**.
- [docs/qualifications/rocky-10.3/cases/SG-03-SUID-DUMPS/reports](../qualifications/rocky-10.3/cases/SG-03-SUID-DUMPS/reports) — Resultados de rocky-10.3 · reports. **audit**.
- [docs/qualifications/rocky-10.3/cases/SG-03-SUID-DUMPS/reports/rocky-a](../qualifications/rocky-10.3/cases/SG-03-SUID-DUMPS/reports/rocky-a) — Resultados de rocky-10.3 · rocky a. **audit**.
- [docs/qualifications/rocky-10.3/cases/SG-03-SUID-DUMPS/reports/rocky-a/api](../qualifications/rocky-10.3/cases/SG-03-SUID-DUMPS/reports/rocky-a/api) — Resultados de rocky-10.3 · contratos da API. **audit**.
- [docs/qualifications/rocky-10.3/cases/SG-03-SUID-DUMPS/reports/rocky-a/persistence](../qualifications/rocky-10.3/cases/SG-03-SUID-DUMPS/reports/rocky-a/persistence) — Resultados de rocky-10.3 · persistência após reboot. **audit**.
- [docs/qualifications/rocky-10.3/cases/combined](../qualifications/rocky-10.3/cases/combined) — Resultados de rocky-10.3 · combined. **audit**.
- [docs/qualifications/rocky-10.3/cases/combined/reports](../qualifications/rocky-10.3/cases/combined/reports) — Resultados de rocky-10.3 · reports. **audit**.
- [docs/qualifications/rocky-10.3/cases/combined/reports/rocky-a](../qualifications/rocky-10.3/cases/combined/reports/rocky-a) — Resultados de rocky-10.3 · rocky a. **audit**.
- [docs/qualifications/rocky-10.3/cases/combined/reports/rocky-a/api](../qualifications/rocky-10.3/cases/combined/reports/rocky-a/api) — Resultados de rocky-10.3 · contratos da API. **audit**.
- [docs/qualifications/rocky-10.3/cases/faults](../qualifications/rocky-10.3/cases/faults) — Resultados de rocky-10.3 · falhas induzidas. **audit**.
- [docs/qualifications/rocky-10.3/cases/faults/reports](../qualifications/rocky-10.3/cases/faults/reports) — Resultados de rocky-10.3 · reports. **audit**.
- [docs/qualifications/rocky-10.3/cases/faults/reports/rocky-a](../qualifications/rocky-10.3/cases/faults/reports/rocky-a) — Resultados de rocky-10.3 · rocky a. **audit**.
- [docs/qualifications/rocky-10.3/cases/faults/reports/rocky-a/api](../qualifications/rocky-10.3/cases/faults/reports/rocky-a/api) — Resultados de rocky-10.3 · contratos da API. **audit**.
- [docs/qualifications/rocky-10.3/cases/faults/reports/rocky-a/faults](../qualifications/rocky-10.3/cases/faults/reports/rocky-a/faults) — Resultados de rocky-10.3 · falhas induzidas. **audit**.
- [docs/qualifications/rocky-10.3/cases/faults/reports/rocky-a/faults/faults-808371f6-9758-4e57-8456-16258b7575d9](../qualifications/rocky-10.3/cases/faults/reports/rocky-a/faults/faults-808371f6-9758-4e57-8456-16258b7575d9) — Resultados de rocky-10.3 · faults 808371f6 9758 4e57 8456 16258b7575d9. **audit**.
- [docs/qualifications/rocky-10.3/cases/groups-peer](../qualifications/rocky-10.3/cases/groups-peer) — Resultados de rocky-10.3 · groups peer. **audit**.
- [docs/qualifications/rocky-10.3/cases/groups-peer/reports](../qualifications/rocky-10.3/cases/groups-peer/reports) — Resultados de rocky-10.3 · reports. **audit**.
- [docs/qualifications/rocky-10.3/cases/groups-peer/reports/rocky-b](../qualifications/rocky-10.3/cases/groups-peer/reports/rocky-b) — Resultados de rocky-10.3 · rocky b. **audit**.
- [docs/qualifications/rocky-10.3/cases/groups-peer/reports/rocky-b/api](../qualifications/rocky-10.3/cases/groups-peer/reports/rocky-b/api) — Resultados de rocky-10.3 · contratos da API. **audit**.
- [docs/qualifications/rocky-10.3/cases/groups-pilot](../qualifications/rocky-10.3/cases/groups-pilot) — Resultados de rocky-10.3 · groups pilot. **audit**.
- [docs/qualifications/rocky-10.3/cases/groups-pilot/reports](../qualifications/rocky-10.3/cases/groups-pilot/reports) — Resultados de rocky-10.3 · reports. **audit**.
- [docs/qualifications/rocky-10.3/cases/groups-pilot/reports/rocky-a](../qualifications/rocky-10.3/cases/groups-pilot/reports/rocky-a) — Resultados de rocky-10.3 · rocky a. **audit**.
- [docs/qualifications/rocky-10.3/cases/groups-pilot/reports/rocky-a/api](../qualifications/rocky-10.3/cases/groups-pilot/reports/rocky-a/api) — Resultados de rocky-10.3 · contratos da API. **audit**.
- [docs/qualifications/rocky-10.3/cases/pair-controller](../qualifications/rocky-10.3/cases/pair-controller) — Resultados de rocky-10.3 · pair controller. **audit**.
- [docs/qualifications/rocky-10.3/cases/pair-controller/reports](../qualifications/rocky-10.3/cases/pair-controller/reports) — Resultados de rocky-10.3 · reports. **audit**.
- [docs/qualifications/rocky-10.3/cases/pair-controller/reports/rocky-a](../qualifications/rocky-10.3/cases/pair-controller/reports/rocky-a) — Resultados de rocky-10.3 · rocky a. **audit**.
- [docs/qualifications/rocky-10.3/cases/pair-controller/reports/rocky-a/api](../qualifications/rocky-10.3/cases/pair-controller/reports/rocky-a/api) — Resultados de rocky-10.3 · contratos da API. **audit**.
- [docs/qualifications/rocky-10.3/cases/pair-peer](../qualifications/rocky-10.3/cases/pair-peer) — Resultados de rocky-10.3 · pair peer. **audit**.
- [docs/qualifications/rocky-10.3/cases/pair-peer/reports](../qualifications/rocky-10.3/cases/pair-peer/reports) — Resultados de rocky-10.3 · reports. **audit**.
- [docs/qualifications/rocky-10.3/cases/pair-peer/reports/rocky-b](../qualifications/rocky-10.3/cases/pair-peer/reports/rocky-b) — Resultados de rocky-10.3 · rocky b. **audit**.
- [docs/qualifications/rocky-10.3/cases/pair-peer/reports/rocky-b/api](../qualifications/rocky-10.3/cases/pair-peer/reports/rocky-b/api) — Resultados de rocky-10.3 · contratos da API. **audit**.
- [docs/qualifications/rocky-10.3/cases/password](../qualifications/rocky-10.3/cases/password) — Resultados de rocky-10.3 · password. **audit**.
- [docs/qualifications/rocky-10.3/cases/password/reports](../qualifications/rocky-10.3/cases/password/reports) — Resultados de rocky-10.3 · reports. **audit**.
- [docs/qualifications/rocky-10.3/cases/password/reports/rocky-a](../qualifications/rocky-10.3/cases/password/reports/rocky-a) — Resultados de rocky-10.3 · rocky a. **audit**.
- [docs/qualifications/rocky-10.3/cases/password/reports/rocky-a/api](../qualifications/rocky-10.3/cases/password/reports/rocky-a/api) — Resultados de rocky-10.3 · contratos da API. **audit**.
- [docs/qualifications/rocky-10.3/reports](../qualifications/rocky-10.3/reports) — Resultados de rocky-10.3 · reports. **audit**.
- [docs/qualifications/rocky-10.3/reports/combined-SG-03-DMESG](../qualifications/rocky-10.3/reports/combined-SG-03-DMESG) — Resultados de rocky-10.3 · combined SG 03 DMESG. **audit**.
- [docs/qualifications/rocky-10.3/reports/combined-SG-03-FIFOS](../qualifications/rocky-10.3/reports/combined-SG-03-FIFOS) — Resultados de rocky-10.3 · combined SG 03 FIFOS. **audit**.
- [docs/qualifications/rocky-10.3/reports/combined-SG-03-HARDLINKS](../qualifications/rocky-10.3/reports/combined-SG-03-HARDLINKS) — Resultados de rocky-10.3 · combined SG 03 HARDLINKS. **audit**.
- [docs/qualifications/rocky-10.3/reports/combined-SG-03-KPTR](../qualifications/rocky-10.3/reports/combined-SG-03-KPTR) — Resultados de rocky-10.3 · combined SG 03 KPTR. **audit**.
- [docs/qualifications/rocky-10.3/reports/combined-SG-03-SUID-DUMPS](../qualifications/rocky-10.3/reports/combined-SG-03-SUID-DUMPS) — Resultados de rocky-10.3 · combined SG 03 SUID DUMPS. **audit**.
- [docs/qualifications/rocky-10.3/reports/external-drift](../qualifications/rocky-10.3/reports/external-drift) — Resultados de rocky-10.3 · external drift. **audit**.
- [docs/qualifications/rocky-10.3/reports/group-pilot-failure](../qualifications/rocky-10.3/reports/group-pilot-failure) — Resultados de rocky-10.3 · group pilot failure. **audit**.
- [docs/qualifications/rocky-10.3/reports/group-success](../qualifications/rocky-10.3/reports/group-success) — Resultados de rocky-10.3 · group success. **audit**.
- [docs/qualifications/rocky-10.3/reports/missing-declaration](../qualifications/rocky-10.3/reports/missing-declaration) — Resultados de rocky-10.3 · missing declaration. **audit**.
- [docs/qualifications/rocky-10.3/reports/native-controller-agent](../qualifications/rocky-10.3/reports/native-controller-agent) — Resultados de rocky-10.3 · native controller agent. **audit**.
- [docs/qualifications/rocky-10.3/reports/package-provenance](../qualifications/rocky-10.3/reports/package-provenance) — Resultados de rocky-10.3 · package provenance. **audit**.
- [docs/qualifications/rocky-10.3/reports/regression](../qualifications/rocky-10.3/reports/regression) — Resultados de rocky-10.3 · regressão de software. **audit**.
- [docs/qualifications/saas-cli-20261204](../qualifications/saas-cli-20261204) — Resultados de saas-cli-20261204 · saas cli 20261204. **audit**.
- [docs/qualifications/saas-seven-20261209](../qualifications/saas-seven-20261209) — Resultados de saas-seven-20261209 · saas seven 20261209. **audit**.
- [docs/qualifications/saas-seven-20261209/regression](../qualifications/saas-seven-20261209/regression) — Resultados de saas-seven-20261209 · regressão de software. **audit**.
- [docs/qualifications/training-20261210](../qualifications/training-20261210) — Resultados de training-20261210 · training 20261210. **audit**.
- [docs/qualifications/training-20261210/evidencias](../qualifications/training-20261210/evidencias) — Resultados de training-20261210 · evidencias. **audit**.
- [docs/qualifications/training-20261210/evidencias/regression](../qualifications/training-20261210/evidencias/regression) — Resultados de training-20261210 · regressão de software. **audit**.
- [docs/qualifications/training-20261210/evidencias/sample-report](../qualifications/training-20261210/evidencias/sample-report) — Resultados de training-20261210 · sample report. **audit**.
- [docs/qualifications/training-20261210/evidencias/screenshots](../qualifications/training-20261210/evidencias/screenshots) — Resultados de training-20261210 · capturas da sessão gráfica. **audit**.
- [docs/qualifications/ubuntu2404-desktop-20261203](../qualifications/ubuntu2404-desktop-20261203) — Resultados de ubuntu2404-desktop-20261203 · ubuntu2404 desktop 20261203. **audit**.
- [docs/qualifications/ubuntu2404-desktop-20261203/capturas](../qualifications/ubuntu2404-desktop-20261203/capturas) — Resultados de ubuntu2404-desktop-20261203 · capturas. **audit**.
- [docs/qualifications/ubuntu2404-desktop-20261203/evidencias](../qualifications/ubuntu2404-desktop-20261203/evidencias) — Resultados de ubuntu2404-desktop-20261203 · evidencias. **audit**.
- [docs/qualifications/ubuntu2404-desktop-20261203/evidencias/api](../qualifications/ubuntu2404-desktop-20261203/evidencias/api) — Resultados de ubuntu2404-desktop-20261203 · contratos da API. **audit**.
- [docs/qualifications/ubuntu2404-desktop-20261203/evidencias/diagnostics](../qualifications/ubuntu2404-desktop-20261203/evidencias/diagnostics) — Resultados de ubuntu2404-desktop-20261203 · diagnostics. **audit**.
- [docs/qualifications/ubuntu2404-desktop-20261203/evidencias/screenshots](../qualifications/ubuntu2404-desktop-20261203/evidencias/screenshots) — Resultados de ubuntu2404-desktop-20261203 · capturas da sessão gráfica. **audit**.
- [docs/qualifications/ubuntu2404-server-20261203](../qualifications/ubuntu2404-server-20261203) — Resultados de ubuntu2404-server-20261203 · ubuntu2404 server 20261203. **audit**.
- [docs/qualifications/ubuntu2404-server-20261203/evidencias](../qualifications/ubuntu2404-server-20261203/evidencias) — Resultados de ubuntu2404-server-20261203 · evidencias. **audit**.
- [docs/qualifications/ubuntu2404-server-20261203/evidencias/api](../qualifications/ubuntu2404-server-20261203/evidencias/api) — Resultados de ubuntu2404-server-20261203 · contratos da API. **audit**.

## saas

- [docs/saas](../saas) — Consultar guias e exemplos dos serviços ao cliente. **platform**.
- [docs/saas/exemplos](../saas/exemplos) — Consultar guias e exemplos dos serviços ao cliente. **platform**.

## security

- [docs/security](../security) — Consultar critérios de segurança. **platform**.
