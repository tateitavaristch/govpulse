"""Descoberta no Portal Brasileiro de Dados Abertos (dados.gov.br).

O Portal é catálogo federado de metadados, não produto: aqui ele entra
como fonte permanente do GovPulse. Coleta semanal (ritmo do catálogo)
dos temas que alimentam decisão de quem vende ao governo, com:

- licença registrada por conjunto — nenhum conjunto entra na fila de
  módulos sem licença declarada e compatível registrada no manifesto;
- frescor declarado pelo próprio catálogo (atualizado / desatualizado /
  não verificável), nunca presumido;
- diff entre coletas: conjunto novo, alterado, licença mudada e
  conjunto que sumiu — o histórico é a defesa de método;
- fila de módulos pontuada por relevância ao cliente do GovPulse,
  frescor e licença, para decisão humana, não automação cega.

Acesso: API oficial do Portal exige chave gratuita de perfil
consumidor (Minha Conta em dados.gov.br). A chave vem da variável de
ambiente DADOS_GOV_BR_API_KEY e nunca é gravada em arquivo, manifesto
ou histórico. Sem chave, a coleta registra falha e a última base boa
permanece (ver store.py). Também aceita arquivo JSON local exportado
do catálogo, para spike e teste sem rede.
"""
import json
import os
import re
import time
import unicodedata
import urllib.parse
import urllib.request

PORTAL_API = "https://dados.gov.br/dados/api/publico/conjuntos-dados"
FONTE = "portal-dados-abertos"
UA = "govpulse/0.1 (dados abertos; contato via GitHub)"

# Temas que encostam na decisão do cliente do GovPulse. Termo fora
# desta lista só entra com justificativa — catálogo é máquina de
# distração sem critério.
TEMAS = [
    "contratos", "licitações", "compras públicas", "sanções",
    "empresas inidôneas", "emendas parlamentares", "transferências",
    "obras públicas", "notas fiscais eletrônicas", "convênios",
    "preços", "fornecedores",
]

# Licenças que permitem reúso comercial com atribuição. Qualquer outra
# (incl. "não especificada") bloqueia a fila até conferência humana.
LICENCAS_OK = ("cc0", "cc-zero", "cczero", "cc-by", "cc by",
               "creative commons attribution",
               "creative commons atribuicao",
               "public domain", "domínio público", "odbl", "odc-by",
               "odc-pddl", "other-pd")


def _norm(texto):
    t = unicodedata.normalize("NFKD", str(texto or ""))
    return "".join(c for c in t if not unicodedata.combining(c)).lower()


def licenca_status(licenca):
    """ok | conferir | ausente — portão da fila de módulos."""
    lic = _norm(licenca).strip()
    if not lic or "not specified" in lic or "not-specified" in lic \
            or "notspecified" in lic \
            or "nao especificada" in lic or "nenhuma" in lic:
        return "ausente"
    if any(p in lic for p in LICENCAS_OK):
        return "ok"
    return "conferir"


def frescor(estado_catalogo, ultima_alteracao_arquivo=""):
    """Frescor como o catálogo declara; sem declaração, não verificável."""
    e = _norm(estado_catalogo)
    if "desatualizado" in e:
        return "desatualizado"
    if "nao verificavel" in e or "não verificável" in str(estado_catalogo):
        return "nao_verificavel"
    if ultima_alteracao_arquivo:
        return "declarado"
    return "nao_verificavel"


def _primeiro(bruto, *chaves):
    for c in chaves:
        v = bruto.get(c)
        if v not in (None, "", []):
            return v
    return ""


def normalizar_conjunto(bruto, tema=""):
    """Conjunto do catálogo -> registro prata. None sem chave/título.

    Aceita os formatos da API pública do Portal e do CKAN, porque o
    catálogo já migrou de plataforma uma vez e pode migrar de novo.
    """
    # API real: listagem traz id (uuid), nome (slug), title,
    # nomeOrganizacao, isAtualizado; detalhe traz titulo, organizacao,
    # licenca (código, ex. other-pd), recursos e atualizado (texto).
    slug = str(_primeiro(bruto, "nome", "name", "slug")).strip()
    chave = slug or str(_primeiro(bruto, "id", "identificador")).strip()
    titulo = str(_primeiro(bruto, "titulo", "title")).strip()
    if not chave or not titulo:
        return None
    org = (bruto.get("organization") or bruto.get("organizacao")
           or bruto.get("nomeOrganizacao") or {})
    if isinstance(org, dict):
        orgao = org.get("title") or org.get("nome") or org.get("name") or ""
    else:
        orgao = str(org)
    licenca = str(_primeiro(bruto, "license_title", "license_id",
                            "licenca", "license")).strip()
    recursos = bruto.get("resources") or bruto.get("recursos") or []
    formatos = sorted({str(r.get("format") or r.get("formato") or "").upper()
                       for r in recursos if isinstance(r, dict)} - {""})
    estado = str(_primeiro(bruto, "atualizado", "estado", "situacao",
                           "state"))
    ult_bruto = str(_primeiro(
        bruto, "dataUltimaAtualizacaoArquivo", "ultimaAtualizacaoDados",
        "ultima_alteracao_arquivo", "metadata_modified",
        "data_ultima_alteracao")).strip()
    m = re.match(r"(\d{2})/(\d{2})/(\d{4})", ult_bruto)
    ult_arquivo = (f"{m.group(3)}-{m.group(2)}-{m.group(1)}" if m
                   else ult_bruto[:10])
    return {
        "chave": chave,
        "id": str(bruto.get("id") or ""),
        "titulo": titulo[:280],
        "orgao": str(orgao).strip(),
        "tema_busca": tema,
        "licenca": licenca,
        "licenca_status": licenca_status(licenca),
        "frescor": frescor(estado, ult_arquivo),
        "ultima_alteracao_arquivo": ult_arquivo,
        "periodicidade": str(_primeiro(bruto, "periodicidade",
                                       "frequencia_atualizacao") or ""),
        "formatos": formatos,
        "recursos": len(recursos),
        "url": f"https://dados.gov.br/dados/conjuntos-dados/{chave}",
    }


def _get_json(url, chave_api, timeout=40):
    headers = {"User-Agent": UA, "Accept": "application/json"}
    if chave_api:
        # Cabeçalho oficial da API do Portal (não confundir com
        # "chave-api-dados", que é do Portal da Transparência).
        headers["chave-api-dados-abertos"] = chave_api
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def _extrair_lista(payload):
    if isinstance(payload, list):
        return payload
    for caminho in (("result", "results"), ("dados",), ("conjuntos",),
                    ("results",), ("data",)):
        atual = payload
        for passo in caminho:
            atual = atual.get(passo) if isinstance(atual, dict) else None
        if isinstance(atual, list):
            return atual
    return []


def coletar_catalogo(temas=None, chave_api=None, max_por_tema=50,
                     pausa=0.6, buscar=None, detalhar=None):
    """Busca conjuntos por tema na API do Portal.

    Parâmetro oficial de busca: `nomeConjuntoDados` (página 1; a API
    devolve 15 por página). A listagem não traz licença nem recursos:
    cada conjunto novo é detalhado em `/conjuntos-dados/{nome}` para
    licença, frescor declarado e formatos — sem detalhe, a fila
    nasceria toda bloqueada por licença ausente.

    `buscar(tema)` e `detalhar(nome)` injetáveis para teste/spike sem
    rede e para o fluxo de credencial do cofre. Sem chave e sem
    `buscar`, levanta erro claro — nunca finge coleta.
    """
    temas = temas or TEMAS
    chave_api = chave_api or os.environ.get("DADOS_GOV_BR_API_KEY", "")
    if buscar is None and not chave_api:
        raise RuntimeError(
            "API do dados.gov.br exige chave gratuita de perfil "
            "consumidor: defina DADOS_GOV_BR_API_KEY (Minha Conta em "
            "dados.gov.br) ou use --arquivo com exportação do catálogo")
    if detalhar is None and buscar is None:
        def detalhar(nome):
            return _get_json(PORTAL_API + "/" +
                             urllib.parse.quote(nome), chave_api)
    registros, vistos, meta_temas = [], set(), []
    for tema in temas:
        if buscar is not None:
            payload = buscar(tema)
        else:
            params = {"nomeConjuntoDados": tema, "pagina": 1}
            payload = _get_json(PORTAL_API + "?" +
                                urllib.parse.urlencode(params), chave_api)
            time.sleep(pausa)
        lote = _extrair_lista(payload)[:max_por_tema]
        novos = detalhes = falhas_detalhe = 0
        for bruto in lote:
            reg = normalizar_conjunto(bruto, tema=tema)
            if not reg or reg["chave"] in vistos:
                continue
            vistos.add(reg["chave"])
            if detalhar is not None:
                try:
                    detalhe = detalhar(reg["chave"])
                    enriquecido = normalizar_conjunto(
                        {**bruto, **detalhe}, tema=tema)
                    if enriquecido:
                        reg = enriquecido
                        detalhes += 1
                except Exception:
                    falhas_detalhe += 1  # fica o registro da listagem
                time.sleep(pausa / 2)
            registros.append(reg)
            novos += 1
        meta_temas.append({"tema": tema, "retornados": len(lote),
                           "aproveitados": novos,
                           "detalhes": detalhes,
                           "falhas_detalhe": falhas_detalhe})
    return registros, meta_resumo(registros, meta_temas)


def meta_resumo(registros, meta_temas=None):
    """Resumo p/ manifesto: licença por conjunto fica no snapshot;
    aqui vão as contagens e o mapa chave -> licença."""
    contagem = {"ok": 0, "conferir": 0, "ausente": 0}
    for r in registros:
        contagem[r["licenca_status"]] += 1
    return {
        "temas": meta_temas or [],
        "licencas": contagem,
        "licenca_por_conjunto": {r["chave"]: r["licenca"] or "(ausente)"
                                 for r in registros},
        "frescor": {f: sum(1 for r in registros if r["frescor"] == f)
                    for f in ("declarado", "desatualizado",
                              "nao_verificavel")},
    }


def diff(anteriores, atuais):
    """O que mudou entre coletas: novo, alterado, licença, sumiu."""
    antes = {r["chave"]: r for r in anteriores}
    agora = {r["chave"]: r for r in atuais}
    saida = {"novos": [], "alterados": [], "licenca_mudou": [],
             "sumiram": []}
    for chave, reg in agora.items():
        velho = antes.get(chave)
        if velho is None:
            saida["novos"].append(chave)
            continue
        if reg["licenca"] != velho.get("licenca", ""):
            saida["licenca_mudou"].append(
                {"chave": chave, "de": velho.get("licenca", ""),
                 "para": reg["licenca"]})
        campos = ("titulo", "frescor", "ultima_alteracao_arquivo",
                  "recursos", "formatos")
        if any(reg.get(c) != velho.get(c) for c in campos):
            saida["alterados"].append(chave)
    saida["sumiram"] = [c for c in antes if c not in agora]
    return saida


def fila_modulos(registros):
    """Fila pontuada para decisão humana. Licença ausente = fora.

    Pontos: licença ok (+2), frescor declarado (+2) ou não verificável
    (0) ou desatualizado (-2), formato de máquina CSV/JSON/API (+1),
    recursos >= 1 (+1). Ordena do maior para o menor.
    """
    fila = []
    for r in registros:
        if r["licenca_status"] == "ausente":
            continue
        pontos, motivos = 0, []
        if r["licenca_status"] == "ok":
            pontos += 2
            motivos.append("licença permite reúso com atribuição")
        else:
            motivos.append("licença a conferir antes de usar")
        if r["frescor"] == "declarado":
            pontos += 2
            motivos.append("frescor declarado pelo catálogo")
        elif r["frescor"] == "desatualizado":
            pontos -= 2
            motivos.append("catálogo marca desatualizado")
        else:
            motivos.append("frescor não verificável")
        if {"CSV", "JSON", "API", "ZIP+CSV"} & set(r["formatos"]):
            pontos += 1
            motivos.append("formato de máquina")
        if r["recursos"] >= 1:
            pontos += 1
        fila.append({"chave": r["chave"], "titulo": r["titulo"],
                     "orgao": r["orgao"], "tema_busca": r["tema_busca"],
                     "licenca": r["licenca"],
                     "licenca_status": r["licenca_status"],
                     "frescor": r["frescor"], "pontos": pontos,
                     "motivos": motivos, "url": r["url"],
                     "proximo_passo": "spike de coleta + conferir licença "
                                      "no metadado antes de virar módulo"})
    return sorted(fila, key=lambda x: (-x["pontos"], x["titulo"]))
