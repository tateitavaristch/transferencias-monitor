# Transferências Monitor — execução e paralisia de transferências federais

Monitor de transferências federais brasileiras a partir de dados
abertos: o que foi **pactuado, repassado e executado**, quais
instrumentos parecem **parados**, quais venceram **sem prestação de
contas registrada** e onde há **concentração** ou **variação atípica**
de repasses. A saída é uma **fila de revisão humana** com evidência e
**explicações legítimas possíveis** — nunca uma acusação, nunca um
ranking de parlamentares ou de entes, nunca juízo sobre o mérito de
uma emenda. O foco é execução e prazos.

> **English summary:** Monitor of Brazilian federal transfers
> (TransfereGov / Portal da Transparência open data) — pledged vs.
> disbursed vs. executed amounts, stalled instruments, expired
> instruments without registered accountability, proponent
> concentration, and atypical monthly disbursement series. Eight
> versioned, explainable rules emit a human-review queue with evidence
> and plausible legitimate explanations; no verdicts, aggregates and
> legal-entity CNPJs only, no personal data. Standard-library Python,
> offline synthetic example included. MIT license.

## O contexto: a segunda maior família de dados estruturantes

Convênios, contratos de repasse, transferências fundo a fundo,
parcerias, TEDs e transferências especiais (emendas individuais)
movem dezenas de bilhões de reais por ano da União para estados,
municípios e entidades. Tudo isso é publicado: o **TransfereGov.br**
reúne a gestão dessas transferências e oferece dados abertos (APIs
públicas e downloads), e o **Portal da Transparência** (CGU) publica
convênios e repasses em downloads em massa. O dado é público, mas o
instrumento que parou há dois anos, o que venceu sem prestação de
contas e o que recebeu o repasse e executou 4% só aparecem quando
alguém cruza valores, datas e situação — instrumento a instrumento,
são dezenas de milhares.

É o mesmo problema que o **GovHub** (Ipea + UnB) enfrenta dentro do
governo — integrar e qualificar dados dos sistemas estruturantes com
arquitetura Medallion (bronze, prata, ouro) e cruzamento por chaves
conformadas. Este repositório aplica o método em miniatura, do lado de
fora, só com o que qualquer cidadão acessa: download aberto datado
(bronze), normalização com chaves conformadas — CNPJ do órgão e do
proponente, código IBGE do município (prata) — e a fila de sinais
mais as séries agregadas (ouro).

## O que a ferramenta faz

1. **Importa** um download aberto em CSV (TransfereGov ou Portal da
   Transparência), resolvendo aliases usuais de colunas
   (`nr_convenio`, `valor_global`, `cnpj_convenente`…) e formatos
   brasileiros de número e data, e grava um snapshot JSON datado com
   a fonte declarada.
2. **Normaliza** cada instrumento para um esquema fechado — tipo,
   órgão (CNPJ), programa, proponente (CNPJ de pessoa jurídica),
   município (código IBGE), valores pactuado/repassado/executado,
   datas de vigência e de movimento, prestação de contas, situação.
   Campo fora do esquema é descartado na origem; CPF não atravessa:
   só CNPJ de ente/órgão/proponente e agregados. Nenhum dado pessoal.
3. **Aplica 8 regras versionadas** (`rules.json`), cada uma com
   fundamento e explicações legítimas:

| Regra | Padrão sinalizado |
|---|---|
| `instrumento-estagnado` | ativo, sem movimento registrado há mais de 365 dias e execução abaixo do pactuado |
| `vigencia-vencida-sem-prestacao` | vigência vencida com prestação de contas pendente ou sem registro |
| `repasse-sem-execucao` | executado abaixo de 10% do repassado, mais de 180 dias após o início |
| `baixa-execucao-perto-do-fim` | menos de 90 dias para o fim da vigência e execução abaixo de 50% do pactuado |
| `concentracao-proponente` | um proponente (CNPJ) com 50%+ do pactuado de um programa num órgão (mín. 5 instrumentos) |
| `variacao-atipica-serie` | repasses mensais do programa acima de 3x a mediana dos 6 meses anteriores |
| `sazonalidade-quebrada` | repasses do mês destoam por fator 3+ do mesmo mês do ano anterior |
| `qualidade-do-registro` | sem valor pactuado, sem CNPJ, sem código IBGE ou valores/datas inconsistentes |

4. **Entrega** a fila de sinais em Markdown ou JSON, ordenada por
   severidade, e **séries agregadas** por órgão, programa, município,
   UF ou tipo (pactuado, repassado, executado, taxa de execução) —
   agregados do recorte, não ranking de mérito.

## Glossário curto

- **TransfereGov** — plataforma federal de gestão das transferências
  da União (convênios, contratos de repasse, parcerias, fundo a fundo,
  especiais); publica dados abertos por API e download.
- **Instrumento** — o acordo formal da transferência (convênio,
  contrato de repasse, TED etc.), com vigência, valores e objeto.
- **Pactuado / repassado / executado** — valor total do instrumento /
  valor já liberado pela União / valor já aplicado e registrado pelo
  recebedor. As três curvas contam histórias diferentes.
- **Prestação de contas** — obrigação do recebedor de comprovar a
  aplicação do recurso ao fim da vigência; pendência pode ser só
  análise em curso no concedente.
- **Fundo a fundo** — repasse regular entre fundos (saúde, assistência
  social), sem convênio individual; ritmo mensal próprio.
- **Transferência especial** — emenda individual de execução
  obrigatória repassada direto ao ente; aqui entra só execução e
  prazo, sem juízo de mérito político.
- **Medallion** — bronze (coleta crua datada), prata (normalizado),
  ouro (produto); método do GovHub aplicado aqui em miniatura.

## Exemplo (sintético, offline)

O snapshot de exemplo é **100% sintético** — nenhum instrumento,
órgão, município ou CNPJ real — com estrutura compatível com os
downloads abertos, para rodar sem rede e sem atribuir sinal a ninguém
de verdade. Fonte e janela estão declaradas no próprio arquivo.

```
PYTHONPATH=src python -m transferencias_monitor analisar \
  examples/snapshot-sintetico-2026-12-21.json
PYTHONPATH=src python -m transferencias_monitor series \
  examples/snapshot-sintetico-2026-12-21.json --por programa
```

Resultado: **19 instrumentos, 10 sinais** — 1 estagnado há mais de
1.000 dias, 1 vigência vencida com prestação pendente, 2 de baixa
execução perto do fim, 1 concentração de proponente (77% do programa
sintético), 1 repasse quase sem execução, 1 pico mensal de repasses,
1 quebra de sazonalidade e 2 registros com problema de qualidade. A
fila completa está em
[`examples/fila-de-sinais-exemplo.md`](examples/fila-de-sinais-exemplo.md).

## Como rodar com dado real

Requer Python 3.10+, só biblioteca padrão, sem dependências.

```
# 1. Baixe o CSV aberto (TransfereGov Dados Abertos ou Portal da
#    Transparência > convênios/repasses) e importe:
PYTHONPATH=src python -m transferencias_monitor importar download.csv \
  --fonte "TransfereGov Dados Abertos, download de AAAA-MM-DD" \
  --saida snapshot.json

# 2. Fila de sinais (data de referência = coleta; ajuste se preciso):
PYTHONPATH=src python -m transferencias_monitor analisar snapshot.json
PYTHONPATH=src python -m transferencias_monitor analisar snapshot.json \
  --formato json --referencia 2026-12-21

# 3. Séries agregadas:
PYTHONPATH=src python -m transferencias_monitor series snapshot.json --por municipio
PYTHONPATH=src python -m transferencias_monitor series snapshot.json --por orgao
```

As regras de série (`variacao-atipica-serie`, `sazonalidade-quebrada`)
usam a lista mensal `repasses` do snapshot quando presente; sem ela,
as demais regras rodam normalmente. Detalhes de fontes, esquema e
método em [`docs/fontes-e-metodo.md`](docs/fontes-e-metodo.md).

## Testes

```
python -m unittest discover -s tests -v
```

17 testes sobre casos sintéticos (um por regra, caso limpo,
normalização que descarta dado pessoal e campo fora do esquema,
agregação e o snapshot de exemplo), sem rede.

## Limites declarados

- **Sinal não é acusação.** Falso positivo é esperado: registro
  atrasado na fonte é a causa mais comum de "paralisia" aparente, e
  cada regra lista suas explicações legítimas. A taxa de falso alerta
  em amostra real conferida manualmente ainda não foi medida.
- **Execução registrada ≠ execução real.** O executado depende de
  lançamento do recebedor no sistema; atraso de lançamento imita
  baixa execução.
- **Sem mérito político.** Emendas e transferências especiais entram
  só por execução e prazo; não há ranking de parlamentares nem juízo
  sobre a escolha do objeto.
- **Recorte manda no sinal.** Concentração e séries dependem da
  janela e da completude do download; recorte parcial infla
  participações e quebra sazonalidade. Fonte, janela e data de
  coleta acompanham toda saída.
- **Coletor de API ainda não incluído.** Esta versão importa o
  download aberto em CSV; o coletor das APIs públicas novas do
  TransfereGov é a próxima etapa, com atenção à migração de endpoints
  anunciada pela plataforma.
- **Só CNPJ e agregado.** Nenhum CPF, nome de responsável ou
  beneficiário entra no esquema — por desenho, não por filtro
  posterior.

## Licença

MIT — ver [`LICENSE`](LICENSE). Dados abertos federais são de livre
utilização com crédito à fonte (Lei nº 12.527/2011 e Decreto
nº 8.777/2016); credite TransfereGov/Portal da Transparência ao
republicar resultados.
