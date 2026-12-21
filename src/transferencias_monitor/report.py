"""Renderização da fila de sinais e das séries agregadas em Markdown."""


def _brl(valor):
    if valor is None:
        return "—"
    return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def render(sinais, total, meta=""):
    linhas = ["# Fila de revisão — transferências federais", ""]
    if meta:
        linhas += [meta, ""]
    linhas += [
        f"**{total} instrumentos analisados · {len(sinais)} sinais.** "
        "Sinal não é acusação: cada item pede leitura do registro original "
        "e traz explicações legítimas possíveis.", "",
    ]
    if not sinais:
        linhas.append("Nenhum sinal neste recorte.")
    for sinal in sinais:
        linhas += [f"## [{sinal['severidade']}] {sinal['titulo']}", "",
                   f"- Regra: `{sinal['regra']}`",
                   f"- Fundamento: {sinal['fundamento']}"]
        linhas += [f"- Evidência: {e}" for e in sinal["evidencias"]]
        linhas.append("- Explicações legítimas possíveis: "
                      + "; ".join(sinal["explicacoes_legitimas"]) + ".")
        linhas.append("")
    return "\n".join(linhas)


def render_series(grupos, por, meta=""):
    linhas = [f"# Séries agregadas por {por}", ""]
    if meta:
        linhas += [meta, ""]
    linhas += ["| Chave | Instrumentos | Pactuado | Repassado | Executado | "
               "Execução/pactuado |",
               "|---|---:|---:|---:|---:|---:|"]
    for g in grupos:
        taxa = f"{g['taxa_execucao']:.1%}" if g["taxa_execucao"] is not None else "—"
        linhas.append(f"| {g['chave']} | {g['instrumentos']} | "
                       f"{_brl(g['pactuado'])} | {_brl(g['repassado'])} | "
                       f"{_brl(g['executado'])} | {taxa} |")
    linhas += ["", "Agregados de instrumentos do recorte; não é ranking de "
               "mérito nem de desempenho de entes."]
    return "\n".join(linhas)
