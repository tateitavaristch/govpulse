"""Persistência do sistema vivo: manifesto, histórico e última base boa.

Regras (padrão Polites/ARGOS):
- validar antes de sobrescrever: coleta vazia ou inválida não apaga a
  última base boa; o manifesto registra a falha e a idade do dado;
- gravação atômica (arquivo temporário + rename);
- histórico append-only: um resumo por coleta em data/historico/,
  nunca editado depois — é ele que faz o market share virar série.
"""
import json
import os
from datetime import datetime, timezone


def agora_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _gravar_atomico(caminho, dados):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    tmp = caminho + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=1)
    os.replace(tmp, caminho)


def ler_json(caminho, padrao=None):
    try:
        with open(caminho, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return padrao


def validar_snapshot(registros):
    """Portão de qualidade mínimo antes de aceitar uma coleta."""
    if not registros:
        return False, "coleta vazia"
    chaves = [r.get("chave") for r in registros]
    if any(not c for c in chaves):
        return False, "registro sem chave conformada"
    if len(set(chaves)) != len(chaves):
        return False, "chaves duplicadas na coleta"
    return True, "ok"


def registrar_coleta(base_dir, fonte, url, janela, registros, meta,
                     estado="ok", erro=""):
    """Atualiza manifesto + histórico; só sobrescreve a base se válida.

    Retorna (aceita, motivo). Em falha, a base anterior permanece e o
    manifesto passa a declarar a falha — o painel mostra a idade.
    """
    os.makedirs(os.path.join(base_dir, "historico"), exist_ok=True)
    manifesto_path = os.path.join(base_dir, "manifest.json")
    manifesto = ler_json(manifesto_path, {"fontes": {}}) or {"fontes": {}}
    aceita, motivo = (validar_snapshot(registros)
                      if estado == "ok" else (False, erro or estado))
    entrada = {
        "fonte": fonte, "url": url, "janela": janela,
        "coletado_em": agora_iso(), "registros": len(registros),
        "estado": "ok" if aceita else "falha",
        "detalhe": motivo if not aceita else "",
        "meta": meta,
    }
    if aceita:
        _gravar_atomico(os.path.join(base_dir, f"{fonte}.json"),
                        {"coletado_em": entrada["coletado_em"],
                         "janela": janela, "registros": registros})
        manifesto["fontes"][fonte] = entrada
    else:
        anterior = manifesto["fontes"].get(fonte, {})
        manifesto["fontes"][fonte] = {**anterior, "ultima_tentativa": entrada}
    _gravar_atomico(manifesto_path, manifesto)
    resumo = {k: entrada[k] for k in
              ("fonte", "janela", "coletado_em", "registros", "estado")}
    nome = entrada["coletado_em"][:10] + f"-{fonte}.json"
    _gravar_atomico(os.path.join(base_dir, "historico", nome), resumo)
    return aceita, motivo
