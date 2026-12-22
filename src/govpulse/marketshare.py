"""Market share retroativo: quem está ganhando cada categoria.

Participação por valor contratado e por número de contratos, dentro
da janela coletada — com concentração (HHI) e recorrência. Leitura
descritiva: share alto não é irregularidade, é estrutura de mercado;
toda leitura aponta para o registro original pela chave PNCP.
Com o histórico acumulado (store.py), a mesma conta vira série
temporal: quem ganha e quem perde espaço, janela a janela.
"""
from collections import defaultdict


def share_por_categoria(registros, top=10):
    """{categoria: {total_valor, total_contratos, hhi, fornecedores[]}}"""
    cats = defaultdict(lambda: defaultdict(
        lambda: {"valor": 0.0, "contratos": 0, "nome": ""}))
    for r in registros:
        cnpj = r.get("fornecedor_cnpj") or "sem-cnpj"
        f = cats[r.get("categoria") or "Sem categoria"][cnpj]
        f["valor"] += float(r.get("valor_global") or 0)
        f["contratos"] += 1
        f["nome"] = r.get("fornecedor") or f["nome"]
    saida = {}
    for categoria, fornecedores in cats.items():
        total_valor = sum(f["valor"] for f in fornecedores.values())
        total_contratos = sum(f["contratos"] for f in fornecedores.values())
        linhas = []
        for cnpj, f in fornecedores.items():
            linhas.append({
                "cnpj": cnpj, "nome": f["nome"],
                "valor": round(f["valor"], 2),
                "contratos": f["contratos"],
                "share_valor": round(f["valor"] / total_valor, 4)
                if total_valor else 0.0,
                "share_contratos": round(f["contratos"] / total_contratos, 4)
                if total_contratos else 0.0,
            })
        linhas.sort(key=lambda x: -x["valor"])
        hhi = round(sum((l["share_valor"] * 100) ** 2 for l in linhas))
        saida[categoria] = {
            "total_valor": round(total_valor, 2),
            "total_contratos": total_contratos,
            "fornecedores_distintos": len(linhas),
            "hhi": hhi,
            "concentracao": ("alta" if hhi >= 2500 else
                             "moderada" if hhi >= 1500 else "baixa"),
            "top": linhas[:top],
        }
    return dict(sorted(saida.items(),
                       key=lambda kv: -kv[1]["total_valor"]))


def recorrencia(registros):
    """Fornecedores que vencem em mais de um órgão — presença, não juízo."""
    por_fornecedor = defaultdict(set)
    nomes = {}
    for r in registros:
        cnpj = r.get("fornecedor_cnpj")
        if cnpj and r.get("orgao_cnpj"):
            por_fornecedor[cnpj].add(r["orgao_cnpj"])
            nomes[cnpj] = r.get("fornecedor") or ""
    linhas = [{"cnpj": c, "nome": nomes[c], "orgaos": len(o)}
              for c, o in por_fornecedor.items() if len(o) > 1]
    return sorted(linhas, key=lambda x: -x["orgaos"])
