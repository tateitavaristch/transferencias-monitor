# Fontes e método

## Fontes

- **TransfereGov.br — Dados Abertos** — transferências federais:
  discricionárias e legais (convênios, contratos de repasse),
  especiais (emendas individuais), fundo a fundo, gestão de parcerias
  e TED. APIs públicas (`api-publica.transferegov.gestao.gov.br`) e
  downloads em CSV; a plataforma anunciou migração de endpoints
  antigos, então confira o endereço vigente antes de automatizar
  coleta. Esta versão importa o download em CSV.
- **Portal da Transparência (CGU)** — convênios, repasses e emendas em
  downloads em massa (CSV/ZIP) sem chave e API de dados com chave
  gratuita do cidadão. Contém conjuntos com dados pessoais em outras
  áreas; aqui só entram instrumentos e agregados.
- **IBGE** — código de município (7 dígitos) como chave conformada
  territorial; nomes de município/UF vêm do próprio download.
- **Base legal do dado aberto** — Lei nº 12.527/2011 (LAI) e Decreto
  nº 8.777/2016 (Política de Dados Abertos): livre utilização com
  crédito à fonte. Catálogo nacional: dados.gov.br.
- **Prestação de contas** — Decreto nº 11.531/2023 e normas do
  TransfereGov disciplinam convênios e a obrigação de prestar contas;
  o sinal de vigência vencida aponta prazo e registro, não mérito.

## Método (Medallion em miniatura)

1. **Bronze** — download aberto datado, importado como está; o
   snapshot grava fonte declarada, janela e data de coleta.
2. **Prata** — normalização para esquema fechado com chaves
   conformadas: CNPJ do órgão, CNPJ do proponente (pessoa jurídica),
   código IBGE do município. Aliases de coluna dos downloads são
   resolvidos, números e datas brasileiros são saneados e qualquer
   campo fora do esquema — inclusive dado pessoal — é descartado na
   origem. CPF no lugar de CNPJ vira ausência, não registro.
3. **Ouro** — 8 regras versionadas em `rules.json` geram a fila de
   sinais com evidência, fundamento e explicações legítimas; séries
   agregadas por órgão/programa/município/UF/tipo somam pactuado,
   repassado e executado do recorte.

## Esquema do snapshot

```json
{
  "coletado_em": "AAAA-MM-DD",
  "fonte": "origem declarada do download",
  "janela": ["AAAA-MM-DD", "AAAA-MM-DD"],
  "registros": [ { "id": "...", "tipo": "convênio",
    "orgao_cnpj": "14 dígitos", "orgao_nome": "...",
    "programa": "...", "proponente_cnpj": "14 dígitos",
    "municipio_ibge": "7 dígitos", "municipio": "...", "uf": "SP",
    "valor_pactuado": 0.0, "valor_repassado": 0.0,
    "valor_executado": 0.0, "data_inicio": "AAAA-MM-DD",
    "data_fim_vigencia": "AAAA-MM-DD",
    "data_ultimo_repasse": "AAAA-MM-DD",
    "data_ultima_atualizacao": "AAAA-MM-DD",
    "prestacao_contas": "pendente|apresentada|aprovada|não aplicável",
    "situacao": "em execução|encerrado|..." } ],
  "repasses": [ { "data": "AAAA-MM-DD", "orgao_cnpj": "14 dígitos",
    "programa": "...", "valor": 0.0 } ]
}
```

`repasses` (série mensal) é opcional: alimenta só as regras de
variação atípica e sazonalidade. A data de referência das regras de
prazo é o `coletado_em` do snapshot (ou `--referencia`), para o
resultado ser reproduzível depois.

## Falso positivo

Ainda não medido em amostra real conferida manualmente — declarado
como limite. Causas legítimas mais prováveis por regra estão em
`rules.json` e acompanham cada sinal. A próxima etapa do projeto é
rodar sobre um download real datado, conferir manualmente uma amostra
de sinais no registro original e publicar a taxa de falso alerta por
regra.

## O que não entra

Dados pessoais (CPF, nome de responsável, beneficiário), ranking de
parlamentares, juízo de mérito sobre emendas, qualquer base
institucional ou acesso de cargo. Só dados abertos acessíveis a
qualquer cidadão, agregados e CNPJ de ente/órgão/proponente.
