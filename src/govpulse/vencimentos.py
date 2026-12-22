"""Motor de vencimentos: demanda provável visível antes do edital.

Contrato que vence tende a voltar ao mercado — prorrogação, nova
licitação ou dispensa. O motor agrupa contratos e atas por janela de
vencimento (90/180/365 dias) e por categoria/UF/órgão, sempre como
demanda *provável*, nunca garantia: há contratos prorrogáveis,
rescindidos ou que simplesmente não se repetem. Cada item carrega a
chave PNCP para leitura do registro original.
"""
from collections import Counter, defaultdict
from datetime import date

JANELAS = (90, 180, 365)


def _data(s):
    try:
        return date.fromisoformat((s or "")[:10])
    except ValueError:
        return None


def classificar(registros, hoje=None):
    """Agrupa por janela: vencidos recentes, 90, 180, 365, além."""
    hoje = hoje or date.today()
    grupos = {"vencidos_90d": [], "ate_90": [], "ate_180": [],
              "ate_365": [], "alem_365": []}
    for r in registros:
        fim = _data(r.get("vigencia_fim"))
        if not fim:
            continue
        dias = (fim - hoje).days
        item = {**r, "dias_para_vencer": dias}
        if -90 <= dias < 0:
            grupos["vencidos_90d"].append(item)
        elif 0 <= dias <= 90:
            grupos["ate_90"].append(item)
        elif 90 < dias <= 180:
            grupos["ate_180"].append(item)
        elif 180 < dias <= 365:
            grupos["ate_365"].append(item)
        elif dias > 365:
            grupos["alem_365"].append(item)
    for itens in grupos.values():
        itens.sort(key=lambda x: x["dias_para_vencer"])
    return grupos


def resumo_janela(itens):
    """Totais explicáveis de uma janela: valor, órgãos, categorias."""
    por_categoria = defaultdict(lambda: {"contratos": 0, "valor": 0.0})
    por_uf = Counter()
    for r in itens:
        c = por_categoria[r.get("categoria") or "Sem categoria"]
        c["contratos"] += 1
        c["valor"] += float(r.get("valor_global") or 0)
        por_uf[r.get("uf") or "?"] += 1
    return {
        "contratos": len(itens),
        "valor_total": round(sum(float(r.get("valor_global") or 0)
                                 for r in itens), 2),
        "orgaos": len({r.get("orgao_cnpj") for r in itens if r.get("orgao_cnpj")}),
        "por_categoria": dict(sorted(
            por_categoria.items(), key=lambda kv: -kv[1]["valor"])),
        "por_uf": dict(por_uf.most_common()),
    }
