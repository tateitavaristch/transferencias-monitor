"""CLI: importar (bronze -> snapshot), analisar e series (prata -> ouro)."""
import argparse
import csv
import json
import sys
from datetime import date

from .engine import aggregate, analyze, normalize
from .report import render, render_series


def _ler_snapshot(caminho):
    with open(caminho, encoding="utf-8") as f:
        snap = json.load(f)
    if isinstance(snap, list):
        snap = {"registros": snap}
    return snap


def main(argv=None):
    p = argparse.ArgumentParser(prog="transferencias-monitor")
    sub = p.add_subparsers(dest="cmd", required=True)

    imp = sub.add_parser("importar", help="importa CSV de download aberto "
                         "(TransfereGov/Portal da Transparência) para snapshot JSON")
    imp.add_argument("csv")
    imp.add_argument("--fonte", default="download aberto importado localmente")
    imp.add_argument("--saida", default="snapshot.json")

    ana = sub.add_parser("analisar", help="gera a fila de sinais do snapshot")
    ana.add_argument("snapshot")
    ana.add_argument("--formato", choices=["md", "json"], default="md")
    ana.add_argument("--referencia", help="data de referência AAAA-MM-DD "
                     "(padrão: coletado_em do snapshot)")

    ser = sub.add_parser("series", help="séries agregadas do snapshot")
    ser.add_argument("snapshot")
    ser.add_argument("--por", choices=["orgao", "programa", "municipio", "uf", "tipo"],
                     default="municipio")
    ser.add_argument("--formato", choices=["md", "json"], default="md")

    args = p.parse_args(argv)

    if args.cmd == "importar":
        with open(args.csv, encoding="utf-8-sig", newline="") as f:
            amostra = f.read(4096)
            f.seek(0)
            try:
                dialeto = csv.Sniffer().sniff(amostra, delimiters=";,\t")
            except csv.Error:
                dialeto = csv.excel
            registros = [normalize(linha) for linha in csv.DictReader(f, dialect=dialeto)]
        snap = {"coletado_em": date.today().isoformat(), "fonte": args.fonte,
                "janela": None, "registros": registros, "repasses": []}
        with open(args.saida, "w", encoding="utf-8") as f:
            json.dump(snap, f, ensure_ascii=False, indent=1)
        print(f"{len(registros)} instrumentos importados -> {args.saida}")
        return 0

    snap = _ler_snapshot(args.snapshot)
    registros = snap.get("registros", [])
    meta = (f"Fonte: {snap.get('fonte', 'não declarada')} · "
            f"janela {snap.get('janela')} · coletado em {snap.get('coletado_em')}.")

    if args.cmd == "series":
        grupos = aggregate(registros, por=args.por)
        if args.formato == "json":
            print(json.dumps({"por": args.por, "grupos": grupos},
                             ensure_ascii=False, indent=1))
        else:
            print(render_series(grupos, args.por, meta))
        return 0

    referencia = args.referencia or snap.get("coletado_em")
    sinais = analyze(registros, repasses=snap.get("repasses"),
                     referencia=referencia)
    if args.formato == "json":
        print(json.dumps({"total": len(registros), "referencia": referencia,
                          "sinais": sinais}, ensure_ascii=False, indent=1))
    else:
        print(render(sinais, len(registros), meta))
    return 0


if __name__ == "__main__":
    sys.exit(main())
