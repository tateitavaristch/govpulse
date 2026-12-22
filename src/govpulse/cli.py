"""CLI do GovPulse: coletar, painel, resumo. Só biblioteca padrão."""
import argparse
import json
import os
import sys
from datetime import date, timedelta

from . import collect, marketshare, painel, store, vencimentos

BASE_PADRAO = os.path.join(os.getcwd(), "data")


def cmd_coletar(args):
    hoje = date.today()
    ini = hoje - timedelta(days=args.dias)
    try:
        registros, meta = collect.coletar_contratos_pncp(
            ini.strftime("%Y%m%d"), hoje.strftime("%Y%m%d"),
            max_paginas=args.paginas)
        aceita, motivo = store.registrar_coleta(
            args.base, "pncp-contratos", collect.PNCP_CONTRATOS,
            f"{ini.isoformat()}..{hoje.isoformat()}", registros, meta)
    except Exception as e:  # falha de rede/fonte: última base boa fica
        aceita, motivo = store.registrar_coleta(
            args.base, "pncp-contratos", collect.PNCP_CONTRATOS,
            f"{ini.isoformat()}..{hoje.isoformat()}", [], {},
            estado="falha", erro=f"{type(e).__name__}: {e}")
    print(f"pncp-contratos: {'aceita' if aceita else 'RECUSADA'} ({motivo})")
    return 0 if aceita else 1


def _snapshot(base):
    return store.ler_json(os.path.join(base, "pncp-contratos.json"),
                          {"registros": []})


def cmd_painel(args):
    manifesto = store.ler_json(os.path.join(args.base, "manifest.json"), {})
    os.makedirs(os.path.dirname(args.destino) or ".", exist_ok=True)
    painel.gerar_arquivo(_snapshot(args.base), manifesto, args.destino)
    print(f"painel gerado: {args.destino}")
    return 0


def cmd_resumo(args):
    registros = _snapshot(args.base).get("registros", [])
    grupos = vencimentos.classificar(registros)
    saida = {
        "contratos_na_base": len(registros),
        "vencimentos": {k: vencimentos.resumo_janela(v)
                        for k, v in grupos.items()},
        "categorias": {c: {"total_valor": d["total_valor"],
                           "concentracao": d["concentracao"]}
                       for c, d in marketshare
                       .share_por_categoria(registros).items()},
    }
    print(json.dumps(saida, ensure_ascii=False, indent=1))
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="govpulse")
    p.add_argument("--base", default=BASE_PADRAO,
                   help="pasta de dados (manifesto, snapshots, histórico)")
    sub = p.add_subparsers(dest="comando", required=True)
    c = sub.add_parser("coletar", help="coleta contratos do PNCP")
    c.add_argument("--dias", type=int, default=7)
    c.add_argument("--paginas", type=int, default=10)
    c.set_defaults(fn=cmd_coletar)
    pa = sub.add_parser("painel", help="gera o painel estático")
    pa.add_argument("--destino", default=os.path.join("painel", "index.html"))
    pa.set_defaults(fn=cmd_painel)
    r = sub.add_parser("resumo", help="resumo JSON da base coletada")
    r.set_defaults(fn=cmd_resumo)
    args = p.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
