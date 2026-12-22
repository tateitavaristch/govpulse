# GovPulse — inteligência viva sobre o mercado público brasileiro

O governo brasileiro compra cerca de 16% do PIB por ano — da ordem de
R$ 1 trilhão contratado via PNCP só em 2025. Esse mercado é público,
mas é ilegível para quem vende a ele: milhares de contratos, atas e
editais publicados toda semana, sem ninguém dizer o que vai vencer e
voltar ao mercado, quem está ganhando cada categoria e onde a demanda
está se formando. Quem tem equipe de inteligência lê; a pequena e
média empresa que vende ao governo, não.

O **GovPulse** é um sistema vivo que lê esse mercado continuamente,
só com dados abertos: coletores validados do **PNCP** e do
**Compras.gov.br Dados Abertos**, manifesto de fontes com origem,
data e idade de cada dado, histórico acumulado coleta a coleta, motor
de **vencimentos** (contratos e atas que vencem em 90/180/365 dias —
demanda provável visível antes do edital) e **market share** por
categoria, com concentração e recorrência. Cada número carrega a
chave PNCP do registro original. O sistema aponta onde olhar; não
promete contrato nem acusa ninguém.

> **English summary:** GovPulse is a living intelligence system over
> Brazil's public market, built only on open procurement data (PNCP /
> Compras.gov.br, no API key). Validated collectors, a source manifest
> declaring origin, collection date and data age, append-only history,
> an expiring-contracts engine (90/180/365-day windows — probable
> demand visible before the tender notice) and market share by
> category with concentration (HHI) and recurrence. Explainable
> signals only, legal entities and public bodies only, no personal
> data, no real-time pretense. MIT license.

## O contexto: o maior comprador do país publica tudo e ninguém lê

Desde a Lei nº 14.133/2021, as contratações públicas brasileiras são
publicadas no **PNCP** (Portal Nacional de Contratações Públicas):
editais, dispensas, inexigibilidades, atas e contratos de todas as
esferas. É o mesmo problema que o **GovHub** (Ipea + UnB) enfrenta
dentro do governo — integrar e qualificar dados dos sistemas
estruturantes com arquitetura Medallion (bronze, prata, ouro) e
cruzamento por chaves conformadas. O GovPulse aplica o método em
miniatura, do lado de fora, só com o que qualquer cidadão acessa:
coleta datada (bronze), normalização com chaves conformadas — CNPJ do
órgão e do fornecedor, número de controle PNCP, categoria do processo
(prata) — e as leituras de vencimento e mercado (ouro).

A tese é simples: **contrato que vence tende a voltar ao mercado.**
Prorrogação, nova licitação ou dispensa — de um jeito ou de outro, a
demanda reaparece, e quem enxerga o vencimento 180 dias antes se
prepara; quem só vê o edital publicado disputa no escuro. O mesmo
vale para o market share: saber quem ganha cada categoria, com que
concentração e em quantos órgãos, é a diferença entre entrar numa
disputa e entrar numa armadilha de preço.

## O que o sistema faz (núcleo aberto, v0.1.0)

- **Coletores validados** — PNCP (contratos, fonte primária) e
  Compras.gov.br Dados Abertos (contratações, espelho oficial), sem
  chave, coleta educada com páginas limitadas e pausa entre chamadas.
  Registro sem chave conformada ou sem vigência é descartado e
  contado, nunca inventado.
- **Manifesto de fontes** — `data/manifest.json` declara, por fonte:
  URL, janela coletada, data/hora da coleta, registros e estado. Se a
  coleta falhar, a última base boa permanece e o manifesto registra a
  falha: o painel mostra a idade do dado em vez de fingir tempo real.
- **Histórico append-only** — um resumo por coleta em
  `data/historico/`, nunca editado depois. É o acúmulo que transforma
  foto em série: market share janela a janela, quem ganha e quem
  perde espaço.
- **Motor de vencimentos** — contratos agrupados em vencidos recentes
  e janelas de 90/180/365 dias, com valor, órgãos, categorias e UFs.
  Vencimento é demanda **provável**, não garantia.
- **Market share retroativo** — participação por valor e por contratos
  dentro de cada categoria, concentração (HHI) e recorrência de
  fornecedores entre órgãos. Leitura descritiva de estrutura de
  mercado, não juízo sobre ninguém.
- **Painel estático** — Pulso, Vencimentos, Mercado e Método, com
  barra de fontes no topo. HTML único, sem dependência.
- **Descoberta no Portal de Dados Abertos** — coletor semanal do
  catálogo do dados.gov.br nos temas do GovPulse (compras, sanções,
  emendas, obras, notas fiscais): licença registrada por conjunto no
  manifesto, frescor como o catálogo declara, diff entre coletas
  (novo/alterado/licença mudada/sumiu) e fila de módulos pontuada em
  `data/fila-modulos.json`. Conjunto sem licença declarada não entra
  na fila. A API do Portal exige chave gratuita de perfil consumidor
  (`DADOS_GOV_BR_API_KEY`, nunca gravada); sem chave, a falha é
  registrada e a última base boa permanece.

Fora desta versão, por desenho: demanda futura via planejamento
(PGC), precificação, dossiê de fornecedor e qualquer escore — os
módulos irmãos já existem como projetos próprios e se ligam nas
próximas entregas, sobre o histórico que este núcleo começar a
acumular.

## Como rodar

Python 3.10+, só biblioteca padrão:

```bash
PYTHONPATH=src python -m govpulse coletar --dias 7 --paginas 5
PYTHONPATH=src python -m govpulse descoberta   # semanal; exige DADOS_GOV_BR_API_KEY
PYTHONPATH=src python -m govpulse painel
PYTHONPATH=src python -m govpulse resumo
python -m unittest discover -s tests -v
```

`coletar` busca os contratos publicados no PNCP na janela, valida e
registra no manifesto; `descoberta` vigia o catálogo do dados.gov.br
(ou um `--arquivo` JSON exportado, para spike sem rede) e regenera a
fila de módulos; `painel` gera `painel/index.html`; `resumo`
imprime as leituras em JSON. O snapshot que acompanha o repositório é
uma coleta real e limitada (primeiras páginas da janela declarada no
manifesto) — amostra de demonstração, não censo do mercado.

## Glossário

- **PNCP** — Portal Nacional de Contratações Públicas, onde a Lei
  14.133/2021 manda publicar editais, atas e contratos.
- **Ata de registro de preços** — compromisso de preços para compras
  futuras; quando vence, a demanda costuma voltar ao mercado.
- **Vencimento** — fim da vigência de um contrato ou ata. Sinal de
  demanda provável: pode haver prorrogação, rescisão ou não repetição.
- **Market share** — participação de cada fornecedor no valor e no
  número de contratos de uma categoria, dentro da janela coletada.
- **HHI** — índice de concentração (soma dos quadrados dos shares):
  abaixo de 1.500, baixa; 1.500–2.500, moderada; acima, alta.
- **Manifesto** — o registro de proveniência: fonte, URL, janela,
  data da coleta, registros e estado. Sem manifesto, número é boato.
- **Chave conformada** — identificador único e estável para cruzar
  fontes: CNPJ, número de controle PNCP, categoria do processo.

## Limites honestos

- **Cobertura desigual:** a publicação no PNCP varia por esfera e
  órgão; ausência no dado não é ausência no mercado.
- **Defasagem estrutural:** bases públicas não são tempo real. O
  manifesto e o painel declaram a data de cada coleta.
- **Amostra, não censo:** coletas limitadas por páginas enxergam uma
  fatia da janela; shares valem dentro da janela coletada.
- **Vencimento ≠ oportunidade garantida:** prorrogações e mudanças de
  necessidade acontecem; o motor ordena onde olhar primeiro.
- **Só bases públicas:** nenhum dado interno de governo, nenhum dado
  pessoal — fornecedor pessoa física aparece só como agregado, nunca
  identificado. Só CNPJ, órgão e agregados.

Método completo em [`docs/metodo.md`](docs/metodo.md). Licença MIT.
