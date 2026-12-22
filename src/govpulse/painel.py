"""Painel estático do GovPulse: Pulso, Vencimentos, Mercado, Método.

HTML único, sem dependência, gerado dos dados coletados. Barra de
fontes no topo com origem, data de coleta e idade do dado: se a
coleta parar, o painel diz que parou — nunca finge tempo real.
"""
import html
import json
from datetime import date

from . import marketshare, vencimentos


def _brl(v):
    return "R$ " + f"{float(v or 0):,.2f}".replace(",", "X") \
        .replace(".", ",").replace("X", ".")


def _esc(v):
    return html.escape(str(v or ""))


def gerar(snapshot, manifesto, hoje=None):
    hoje = hoje or date.today()
    registros = (snapshot or {}).get("registros", [])
    grupos = vencimentos.classificar(registros, hoje)
    share = marketshare.share_por_categoria(registros)
    fontes = (manifesto or {}).get("fontes", {})
    barra = " · ".join(
        f"{_esc(nome)}: {_esc(f.get('registros', 0))} registros, "
        f"coletado em {_esc((f.get('coletado_em') or '')[:10])} "
        f"({_esc(f.get('estado', '?'))})"
        for nome, f in fontes.items()) or "sem coleta registrada"

    cards = "".join(
        f'<div class="card"><b>{len(grupos[k])}</b><span>{rotulo}</span>'
        f'<small>{_brl(vencimentos.resumo_janela(grupos[k])["valor_total"])}</small></div>'
        for k, rotulo in [("ate_90", "vencem em até 90 dias"),
                          ("ate_180", "vencem em 91–180 dias"),
                          ("ate_365", "vencem em 181–365 dias"),
                          ("vencidos_90d", "venceram nos últimos 90 dias")])

    linhas_venc = "".join(
        f"<tr><td>{r['dias_para_vencer']}d</td><td>{_esc(r['vigencia_fim'])}</td>"
        f"<td>{_esc(r['categoria'])}</td><td>{_esc(r['orgao'])} ({_esc(r['uf'])})</td>"
        f"<td>{_esc(r['fornecedor'])}</td><td class='num'>{_brl(r['valor_global'])}</td>"
        f"<td><code>{_esc(r['chave'])}</code></td></tr>"
        for k in ("ate_90", "ate_180", "ate_365") for r in grupos[k][:60])

    blocos_mercado = ""
    for categoria, dados in list(share.items())[:8]:
        tops = "".join(
            f"<tr><td>{_esc(t['nome'])}</td><td><code>{_esc(t['cnpj'])}</code></td>"
            f"<td class='num'>{_brl(t['valor'])}</td>"
            f"<td class='num'>{t['share_valor'] * 100:.1f}%</td>"
            f"<td class='num'>{t['contratos']}</td></tr>"
            for t in dados["top"][:5])
        blocos_mercado += (
            f"<h3>{_esc(categoria)} — {_brl(dados['total_valor'])} em "
            f"{dados['total_contratos']} contratos · "
            f"{dados['fornecedores_distintos']} fornecedores · "
            f"concentração {dados['concentracao']} (HHI {dados['hhi']})</h3>"
            f"<table><tr><th>Fornecedor</th><th>CNPJ</th><th>Valor</th>"
            f"<th>Share</th><th>Contratos</th></tr>{tops}</table>")

    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8">
<title>GovPulse — inteligência viva sobre o mercado público brasileiro</title>
<style>
body{{font-family:system-ui,sans-serif;margin:2rem auto;max-width:1100px;
padding:0 1rem;color:#14213d;background:#fbfbf8}}
header{{border-bottom:3px solid #c9a227;padding-bottom:.6rem}}
.fontes{{font-size:.85rem;color:#555}}
nav button{{margin-right:.4rem;padding:.45rem .9rem;border:1px solid #14213d;
background:#fff;border-radius:999px;cursor:pointer}}
nav button.ativo{{background:#14213d;color:#fff}}
section{{display:none}} section.ativa{{display:block}}
.cards{{display:flex;gap:1rem;flex-wrap:wrap;margin:1rem 0}}
.card{{background:#fff;border:1px solid #ddd;border-radius:12px;
padding:1rem;min-width:200px;display:flex;flex-direction:column}}
.card b{{font-size:1.8rem}} table{{border-collapse:collapse;width:100%;
background:#fff;font-size:.88rem;margin:.6rem 0 1.4rem}}
th,td{{border-bottom:1px solid #e5e5e0;padding:.4rem .5rem;text-align:left}}
.num{{text-align:right}} code{{font-size:.78rem}}
</style></head><body>
<header><h1>GovPulse</h1>
<p>Inteligência viva sobre o mercado público brasileiro — contratos que
vencem, demanda provável e quem ganha cada categoria, só com dados
abertos (PNCP / Compras.gov.br).</p>
<p class="fontes">Fontes: {barra} · referência: {hoje.isoformat()}</p></header>
<nav>
<button class="ativo" onclick="aba(this,'pulso')">Pulso</button>
<button onclick="aba(this,'vencimentos')">Vencimentos</button>
<button onclick="aba(this,'mercado')">Mercado</button>
<button onclick="aba(this,'metodo')">Método</button></nav>

<section id="pulso" class="ativa"><h2>Pulso</h2>
<div class="cards">{cards}</div>
<p>{len(registros)} contratos na base coletada. Vencimento é demanda
<b>provável</b>, não garantia: contrato pode ser prorrogado, rescindido
ou não se repetir.</p></section>

<section id="vencimentos"><h2>Vencimentos (90/180/365 dias)</h2>
<table><tr><th>Em</th><th>Fim da vigência</th><th>Categoria</th>
<th>Órgão</th><th>Fornecedor atual</th><th>Valor global</th>
<th>Chave PNCP</th></tr>{linhas_venc}</table></section>

<section id="mercado"><h2>Mercado — share por categoria</h2>
{blocos_mercado}
<p>Share e concentração (HHI) descrevem estrutura de mercado dentro da
janela coletada; não são juízo sobre nenhum fornecedor.</p></section>

<section id="metodo"><h2>Método</h2>
<p>Coletores validados de fontes públicas sem chave (PNCP e
Compras.gov.br Dados Abertos), manifesto de fontes com origem, data e
idade do dado, histórico append-only e última base boa mantida em
falha de coleta. Só CNPJ, órgão e agregados: fornecedor pessoa física
nunca é identificado. Cada linha carrega a chave PNCP para leitura do
registro original. Defasagem declarada: o painel mostra a data da
coleta, não finge tempo real. Licença MIT.</p></section>

<script>
function aba(botao,id){{
  document.querySelectorAll('section').forEach(s=>s.classList.remove('ativa'));
  document.querySelectorAll('nav button').forEach(b=>b.classList.remove('ativo'));
  document.getElementById(id).classList.add('ativa');
  botao.classList.add('ativo');
}}
</script></body></html>"""


def gerar_arquivo(snapshot, manifesto, destino, hoje=None):
    with open(destino, "w", encoding="utf-8") as f:
        f.write(gerar(snapshot, manifesto, hoje))
    return destino
