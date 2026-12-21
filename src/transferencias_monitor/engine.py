"""Motor de sinais sobre transferências federais — revisão humana sempre.

Trabalha só com agregados e CNPJ de ente/órgão/proponente pessoa
jurídica. Nenhum sinal é acusação: cada um carrega evidência e
explicações legítimas possíveis (ver rules.json).
"""
import json
import re
import statistics
from collections import defaultdict
from datetime import date
from pathlib import Path

RULES = {r["id"]: r for r in json.loads(
    (Path(__file__).with_name("rules.json")).read_text(encoding="utf-8"))["regras"]}

# Esquema fechado (prata): campo fora daqui é descartado na normalização,
# o que também impede dado pessoal de atravessar o pipeline.
CAMPOS = (
    "id", "tipo", "orgao_cnpj", "orgao_nome", "programa",
    "proponente_cnpj", "municipio_ibge", "municipio", "uf",
    "valor_pactuado", "valor_repassado", "valor_executado",
    "data_inicio", "data_fim_vigencia", "data_ultimo_repasse",
    "data_ultima_atualizacao", "prestacao_contas", "situacao",
)

# Aliases usuais nos downloads do TransfereGov / Portal da Transparência.
ALIASES = {
    "numero_instrumento": "id", "nr_convenio": "id", "id_instrumento": "id",
    "modalidade": "tipo", "tipo_instrumento": "tipo",
    "cnpj_orgao": "orgao_cnpj", "orgao_concedente": "orgao_nome",
    "nome_programa": "programa", "cnpj_proponente": "proponente_cnpj",
    "cnpj_convenente": "proponente_cnpj", "cod_municipio_ibge": "municipio_ibge",
    "nome_municipio": "municipio", "sigla_uf": "uf",
    "valor_global": "valor_pactuado", "vl_pactuado": "valor_pactuado",
    "valor_liberado": "valor_repassado", "vl_repassado": "valor_repassado",
    "valor_executado_total": "valor_executado", "vl_executado": "valor_executado",
    "dt_inicio_vigencia": "data_inicio", "dt_fim_vigencia": "data_fim_vigencia",
    "dt_ultimo_repasse": "data_ultimo_repasse",
    "dt_ultima_atualizacao": "data_ultima_atualizacao",
    "situacao_prestacao_contas": "prestacao_contas",
    "situacao_instrumento": "situacao",
}

ENCERRADAS = {"encerrado", "concluido", "concluído", "cancelado", "anulado"}


def _cnpj(valor):
    """Só CNPJ (14 dígitos) atravessa; CPF ou lixo viram None."""
    digitos = re.sub(r"\D", "", str(valor or ""))
    return digitos if len(digitos) == 14 else None


def _numero(valor):
    if valor in (None, ""):
        return None
    if isinstance(valor, (int, float)):
        return float(valor)
    texto = str(valor).strip().replace("R$", "").strip()
    if "," in texto:  # formato brasileiro 1.234,56
        texto = texto.replace(".", "").replace(",", ".")
    try:
        return float(texto)
    except ValueError:
        return None


def _data(valor):
    if not valor:
        return None
    texto = str(valor).strip()[:10]
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            from datetime import datetime
            return datetime.strptime(texto, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def normalize(registro):
    """Bronze -> prata: aliases resolvidos, esquema fechado, tipos saneados."""
    bruto = {}
    for chave, valor in (registro or {}).items():
        destino = ALIASES.get(chave, chave)
        if destino in CAMPOS and destino not in bruto:
            bruto[destino] = valor
    item = {campo: bruto.get(campo) for campo in CAMPOS}
    item["id"] = str(item["id"]) if item["id"] not in (None, "") else None
    item["orgao_cnpj"] = _cnpj(item["orgao_cnpj"])
    item["proponente_cnpj"] = _cnpj(item["proponente_cnpj"])
    for campo in ("valor_pactuado", "valor_repassado", "valor_executado"):
        item[campo] = _numero(item[campo])
    for campo in ("data_inicio", "data_fim_vigencia", "data_ultimo_repasse",
                  "data_ultima_atualizacao"):
        item[campo] = _data(item[campo])
    for campo in ("tipo", "orgao_nome", "programa", "municipio", "uf",
                  "prestacao_contas", "situacao"):
        item[campo] = str(item[campo]).strip() if item[campo] else None
    if item["uf"]:
        item["uf"] = item["uf"].upper()[:2]
    if item["municipio_ibge"] is not None:
        digitos = re.sub(r"\D", "", str(item["municipio_ibge"]))
        item["municipio_ibge"] = digitos if len(digitos) == 7 else None
    return item


def _d(texto):
    return date.fromisoformat(texto) if texto else None


def _sinal(regra_id, severidade, titulo, evidencias):
    regra = RULES[regra_id]
    return {
        "regra": regra_id, "severidade": severidade, "titulo": titulo,
        "evidencias": evidencias, "fundamento": regra["fundamento"],
        "explicacoes_legitimas": regra["explicacoes_legitimas"],
    }


def _rotulo(item):
    return (f"instrumento {item['id']} ({item.get('tipo') or 'tipo não informado'}, "
            f"{item.get('municipio') or 'município não informado'}/"
            f"{item.get('uf') or 'UF?'}, programa "
            f"{item.get('programa') or 'não informado'})")


def _brl(valor):
    return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def analyze(instrumentos, repasses=None, referencia=None):
    """Aplica as regras e devolve a fila ordenada por severidade."""
    ref = _d(referencia) if isinstance(referencia, str) else (referencia or date.today())
    itens = [normalize(i) for i in instrumentos]
    sinais = []

    for item in itens:
        encerrado = (item["situacao"] or "").lower() in ENCERRADAS
        pactuado, repassado, executado = (item["valor_pactuado"],
                                          item["valor_repassado"],
                                          item["valor_executado"])
        fim, inicio = _d(item["data_fim_vigencia"]), _d(item["data_inicio"])
        ultimo_mov = max([d for d in (_d(item["data_ultimo_repasse"]),
                                      _d(item["data_ultima_atualizacao"])) if d],
                         default=None)

        # 1. Instrumento estagnado
        if (not encerrado and ultimo_mov and (ref - ultimo_mov).days > 365
                and pactuado and (executado or 0) < pactuado):
            sinais.append(_sinal(
                "instrumento-estagnado",
                "alta" if (ref - ultimo_mov).days > 730 else "media",
                f"{_rotulo(item)} sem movimento registrado há "
                f"{(ref - ultimo_mov).days} dias",
                [f"último movimento registrado: {ultimo_mov.isoformat()}",
                 f"pactuado {_brl(pactuado)}, executado {_brl(executado or 0)}",
                 f"situacao: {item['situacao'] or 'não informada'}"]))

        # 2. Vigência vencida sem prestação de contas registrada
        prest = (item["prestacao_contas"] or "").lower()
        if fim and fim < ref and prest in ("pendente", "não apresentada",
                                           "nao apresentada", "em análise",
                                           "em analise", ""):
            if prest or encerrado:
                sinais.append(_sinal(
                    "vigencia-vencida-sem-prestacao",
                    "alta" if (ref - fim).days > 365 else "media",
                    f"{_rotulo(item)} com vigência vencida há "
                    f"{(ref - fim).days} dias e prestação de contas "
                    f"'{item['prestacao_contas'] or 'não registrada'}'",
                    [f"fim da vigência: {fim.isoformat()}",
                     f"prestação de contas: {item['prestacao_contas'] or 'sem registro'}",
                     f"repassado {_brl(repassado or 0)}"]))

        # 3. Repasse sem execução correspondente
        if (repassado and repassado > 0 and inicio
                and (ref - inicio).days > 180
                and (executado or 0) / repassado < 0.10):
            sinais.append(_sinal(
                "repasse-sem-execucao", "media",
                f"{_rotulo(item)} executou menos de 10% do repassado",
                [f"repassado {_brl(repassado)}, executado {_brl(executado or 0)} "
                 f"({(executado or 0) / repassado:.1%} do repassado)",
                 f"início: {inicio.isoformat()}"]))

        # 4. Baixa execução perto do fim da vigência
        if (not encerrado and pactuado and fim
                and 0 <= (fim - ref).days <= 90
                and (executado or 0) / pactuado < 0.50):
            sinais.append(_sinal(
                "baixa-execucao-perto-do-fim", "media",
                f"{_rotulo(item)} a {(fim - ref).days} dias do fim da "
                f"vigência com execução abaixo de 50% do pactuado",
                [f"fim da vigência: {fim.isoformat()}",
                 f"pactuado {_brl(pactuado)}, executado {_brl(executado or 0)} "
                 f"({(executado or 0) / pactuado:.1%})"]))

        # 8. Qualidade do registro
        problemas = []
        if pactuado is None:
            problemas.append("valor pactuado ausente")
        if not item["proponente_cnpj"]:
            problemas.append("CNPJ do proponente ausente ou inválido")
        if not item["municipio_ibge"]:
            problemas.append("código IBGE do município ausente ou inválido")
        if fim and inicio and fim < inicio:
            problemas.append("fim da vigência anterior ao início")
        if pactuado and repassado and repassado > pactuado * 1.001:
            problemas.append("repassado maior que o pactuado")
        if repassado is not None and executado is not None and executado > repassado * 1.001:
            problemas.append("executado maior que o repassado")
        if problemas:
            sinais.append(_sinal(
                "qualidade-do-registro", "baixa",
                f"{_rotulo(item)} com registro incompleto ou inconsistente",
                problemas))

    # 5. Concentração por proponente dentro de órgão+programa
    grupos = defaultdict(list)
    for item in itens:
        if item["proponente_cnpj"] and item["valor_pactuado"]:
            grupos[(item["orgao_cnpj"], item["programa"])].append(item)
    for (orgao, programa), grupo in grupos.items():
        if len(grupo) < 5:
            continue
        total = sum(i["valor_pactuado"] for i in grupo)
        por_prop = defaultdict(float)
        for i in grupo:
            por_prop[i["proponente_cnpj"]] += i["valor_pactuado"]
        cnpj, valor = max(por_prop.items(), key=lambda kv: kv[1])
        if total and valor / total >= 0.50:
            sinais.append(_sinal(
                "concentracao-proponente", "media",
                f"Proponente {cnpj} concentra {valor / total:.0%} do valor "
                f"pactuado no programa {programa or 'não informado'} "
                f"(órgão {orgao or 'não informado'})",
                [f"{len(grupo)} instrumentos no grupo, total {_brl(total)}",
                 f"proponente {cnpj}: {_brl(valor)}"]))

    # 6 e 7. Séries mensais de repasses por órgão+programa
    serie = defaultdict(lambda: defaultdict(float))
    for rep in repasses or []:
        quando = _data(rep.get("data") or rep.get("mes"))
        valor = _numero(rep.get("valor"))
        if quando and valor:
            chave = (rep.get("orgao_cnpj") and _cnpj(rep["orgao_cnpj"]),
                     rep.get("programa"))
            serie[chave][quando[:7]] += valor
    for (orgao, programa), meses in serie.items():
        ordenados = sorted(meses)
        for idx, mes in enumerate(ordenados):
            anteriores = [meses[m] for m in ordenados[max(0, idx - 6):idx]]
            if len(anteriores) >= 3:
                mediana = statistics.median(anteriores)
                if mediana > 0 and meses[mes] > 3 * mediana:
                    sinais.append(_sinal(
                        "variacao-atipica-serie", "media",
                        f"Repasses do programa {programa or 'não informado'} "
                        f"(órgão {orgao or 'não informado'}) em {mes} acima "
                        f"de 3x a mediana dos meses anteriores",
                        [f"{mes}: {_brl(meses[mes])}",
                         f"mediana dos {len(anteriores)} meses anteriores: "
                         f"{_brl(mediana)}"]))
            ano_anterior = f"{int(mes[:4]) - 1}{mes[4:]}"
            if ano_anterior in meses and meses[ano_anterior] > 0:
                razao = meses[mes] / meses[ano_anterior]
                if razao >= 3 or razao <= 1 / 3:
                    sinais.append(_sinal(
                        "sazonalidade-quebrada", "baixa",
                        f"Repasses do programa {programa or 'não informado'} "
                        f"em {mes} destoam do mesmo mês do ano anterior",
                        [f"{mes}: {_brl(meses[mes])}",
                         f"{ano_anterior}: {_brl(meses[ano_anterior])} "
                         f"(razão {razao:.2f}x)"]))

    ordem = {"alta": 0, "media": 1, "baixa": 2}
    return sorted(sinais, key=lambda s: (ordem[s["severidade"]], s["regra"], s["titulo"]))


def aggregate(instrumentos, por="municipio"):
    """Séries agregadas (ouro): pactuado/repassado/executado por chave."""
    chaves = {
        "orgao": lambda i: i["orgao_nome"] or i["orgao_cnpj"] or "(sem órgão)",
        "programa": lambda i: i["programa"] or "(sem programa)",
        "municipio": lambda i: (f"{i['municipio']}/{i['uf']}"
                                if i["municipio"] else "(sem município)"),
        "uf": lambda i: i["uf"] or "(sem UF)",
        "tipo": lambda i: i["tipo"] or "(sem tipo)",
    }
    if por not in chaves:
        raise ValueError(f"agregação desconhecida: {por} (use {sorted(chaves)})")
    grupos = {}
    for bruto in instrumentos:
        item = normalize(bruto)
        chave = chaves[por](item)
        g = grupos.setdefault(chave, {"chave": chave, "instrumentos": 0,
                                      "pactuado": 0.0, "repassado": 0.0,
                                      "executado": 0.0})
        g["instrumentos"] += 1
        for campo, destino in (("valor_pactuado", "pactuado"),
                               ("valor_repassado", "repassado"),
                               ("valor_executado", "executado")):
            g[destino] += item[campo] or 0.0
    resultado = sorted(grupos.values(), key=lambda g: -g["pactuado"])
    for g in resultado:
        g["taxa_execucao"] = (g["executado"] / g["pactuado"]
                              if g["pactuado"] else None)
    return resultado
