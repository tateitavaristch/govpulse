"""CLI do GovPulse: coletar, descoberta, painel, resumo.

Só biblioteca padrão. `descoberta` vigia o catálogo do Portal
Brasileiro de Dados Abertos (semanal): exige a chave gratuita de
perfil consumidor em DADOS_GOV_BR_API_KEY ou um --arquivo JSON
exportado do catálogo. A chave nunca é gravada.
"""
import argparse
import json
import os
import sys
from datetime import date, timedelta

from . import collect, descoberta, marketshare, painel, store, vencimentos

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


def cmd_descoberta(args):
    hoje = date.today().isoformat()
    anteriores = store.ler_json(
        os.path.join(args.base, f"{descoberta.FONTE}.json"),
        {"registros": []}).get("registros", [])
    try:
        if args.arquivo:
            with open(args.arquivo, encoding="utf-8") as f:
                payload = json.load(f)
            registros, meta = descoberta.coletar_catalogo(
                temas=["arquivo-local"],
                buscar=lambda tema: payload)
        else:
            temas = ([t.strip() for t in args.temas.split(",") if t.strip()]
                     if args.temas else None)
            registros, meta = descoberta.coletar_catalogo(temas=temas)
        mudancas = descoberta.diff(anteriores, registros)
        meta = {**meta, "mudancas": {k: len(v) for k, v in mudancas.items()},
                "detalhe_mudancas": mudancas}
        aceita, motivo = store.registrar_coleta(
            args.base, descoberta.FONTE, descoberta.PORTAL_API,
            f"catalogo@{hoje}", registros, meta)
        if aceita:
            fila = descoberta.fila_modulos(registros)
            store._gravar_atomico(
                os.path.join(args.base, "fila-modulos.json"),
                {"gerado_em": store.agora_iso(), "fonte": descoberta.FONTE,
                 "criterio": "licença registrada + frescor + formato; "
                             "decisão humana antes de virar módulo",
                 "fila": fila})
            print(f"fila de módulos: {len(fila)} candidatos "
                  f"(data/fila-modulos.json)")
    except Exception as e:  # sem chave/rede: última base boa fica
        aceita, motivo = store.registrar_coleta(
            args.base, descoberta.FONTE, descoberta.PORTAL_API,
            f"catalogo@{hoje}", [], {}, estado="falha",
            erro=f"{type(e).__name__}: {e}")
    print(f"{descoberta.FONTE}: {'aceita' if aceita else 'RECUSADA'} "
          f"({motivo})")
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
    d = sub.add_parser("descoberta",
                       help="vigia o catálogo do dados.gov.br (semanal)")
    d.add_argument("--temas", default="",
                   help="temas separados por vírgula (padrão: lista do módulo)")
    d.add_argument("--arquivo", default="",
                   help="JSON exportado do catálogo, para spike sem rede")
    d.set_defaults(fn=cmd_descoberta)
    pa = sub.add_parser("painel", help="gera o painel estático")
    pa.add_argument("--destino", default=os.path.join("painel", "index.html"))
    pa.set_defaults(fn=cmd_painel)
    r = sub.add_parser("resumo", help="resumo JSON da base coletada")
    r.set_defaults(fn=cmd_resumo)
    args = p.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
