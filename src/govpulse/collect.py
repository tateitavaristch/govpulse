"""Coletores validados (bronze) — PNCP e Compras.gov.br Dados Abertos.

Duas fontes públicas, sem chave:
- PNCP (primária): contratos publicados, com vigência — alimenta o
  motor de vencimentos e o market share.
- Compras.gov.br Dados Abertos (espelho oficial das contratações da
  Lei 14.133 publicadas no PNCP): contratações por modalidade.

Coleta educada: páginas limitadas, pausa entre chamadas, User-Agent
identificado, sem contornar limites. Cada coleta registra origem,
janela e contagens no manifesto (ver store.py). Nada é sobrescrito
sem validação: registro sem chave conformada ou sem data é descartado
e contado, nunca inventado.
"""
import json
import re
import time
import urllib.parse
import urllib.request

PNCP_CONTRATOS = "https://pncp.gov.br/api/consulta/v1/contratos"
COMPRAS_CONTRATACOES = (
    "https://dadosabertos.compras.gov.br/modulo-contratacoes/"
    "1_consultarContratacoes_PNCP_14133"
)
UA = "govpulse/0.1 (dados abertos; contato via GitHub)"


def _get_json(url, timeout=40):
    req = urllib.request.Request(
        url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def _so_digitos(v):
    return re.sub(r"\D", "", str(v or ""))


def normalizar_contrato(bruto):
    """Contrato PNCP -> registro prata com chaves conformadas.

    Retorna None se faltar a chave (numeroControlePNCP) ou a data de
    fim de vigência — sem isso o registro não entra em nenhum motor.
    Fornecedor pessoa física nunca é identificado: vira agregado.
    """
    chave = bruto.get("numeroControlePNCP")
    fim = (bruto.get("dataVigenciaFim") or "")[:10]
    if not chave or len(fim) != 10:
        return None
    ni = _so_digitos(bruto.get("niFornecedor"))
    pj = len(ni) == 14
    orgao = bruto.get("orgaoEntidade") or {}
    unidade = bruto.get("unidadeOrgao") or {}
    categoria = (bruto.get("categoriaProcesso") or {}).get("nome") or "Sem categoria"
    return {
        "chave": chave,
        "orgao_cnpj": _so_digitos(orgao.get("cnpj")),
        "orgao": (orgao.get("razaoSocial") or "").strip(),
        "uf": unidade.get("ufSigla") or "",
        "municipio": unidade.get("municipioNome") or "",
        "fornecedor_cnpj": ni if pj else "",
        "fornecedor": ((bruto.get("nomeRazaoSocialFornecedor") or "").strip()
                       if pj else "Pessoa física (agregado)"),
        "categoria": categoria,
        "objeto": (bruto.get("objetoContrato") or "").strip()[:280],
        "valor_global": float(bruto.get("valorGlobal") or 0),
        "vigencia_inicio": (bruto.get("dataVigenciaInicio") or "")[:10],
        "vigencia_fim": fim,
        "assinatura": (bruto.get("dataAssinatura") or "")[:10],
        "ata": bruto.get("numeroControlePncpAta") or "",
    }


def coletar_contratos_pncp(ini, fim, max_paginas=10, tamanho=100, pausa=0.6):
    """Contratos publicados no PNCP entre ini e fim (AAAAMMDD)."""
    registros, descartados, meta = [], 0, []
    for pagina in range(1, max_paginas + 1):
        params = {"dataInicial": ini, "dataFinal": fim, "pagina": pagina,
                  "tamanhoPagina": max(10, tamanho)}
        d = _get_json(PNCP_CONTRATOS + "?" + urllib.parse.urlencode(params))
        lote = d.get("data") or []
        for bruto in lote:
            reg = normalizar_contrato(bruto)
            if reg:
                registros.append(reg)
            else:
                descartados += 1
        meta.append({"pagina": pagina, "coletados": len(lote),
                     "total_fonte": d.get("totalRegistros")})
        if len(lote) < tamanho:
            break
        time.sleep(pausa)
    return registros, {"descartados_sem_chave_ou_vigencia": descartados,
                       "paginas": meta}


def coletar_contratacoes_compras(modalidades, ini, fim, max_paginas=3,
                                 tamanho=100, pausa=0.6):
    """Contratações do espelho Compras.gov.br (ini/fim AAAA-MM-DD)."""
    registros, meta = [], []
    for mod in modalidades:
        for pagina in range(1, max_paginas + 1):
            params = {"pagina": pagina, "tamanhoPagina": max(10, tamanho),
                      "codigoModalidade": mod,
                      "dataPublicacaoPncpInicial": ini,
                      "dataPublicacaoPncpFinal": fim}
            d = _get_json(COMPRAS_CONTRATACOES + "?" +
                          urllib.parse.urlencode(params))
            lote = d.get("resultado") or []
            registros.extend(lote)
            meta.append({"modalidade": mod, "pagina": pagina,
                         "coletados": len(lote),
                         "total_fonte": d.get("totalRegistros")})
            if len(lote) < tamanho:
                break
            time.sleep(pausa)
    return registros, {"paginas": meta}
