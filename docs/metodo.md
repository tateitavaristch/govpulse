# Método — GovPulse

## Fontes

| Fonte | O que traz | Acesso |
|---|---|---|
| PNCP — `pncp.gov.br/api/consulta/v1/contratos` | Contratos publicados, com vigência, valor global, órgão, fornecedor (CNPJ), categoria do processo e chave de controle | Público, sem chave |
| Compras.gov.br Dados Abertos — `dadosabertos.compras.gov.br/modulo-contratacoes` | Contratações da Lei 14.133 por modalidade (espelho oficial do PNCP) | Público, sem chave |
| Portal Brasileiro de Dados Abertos — `dados.gov.br/dados/api/publico/conjuntos-dados` | Catálogo federado de metadados: conjuntos, órgão, licença, periodicidade, frescor declarado | Chave gratuita de perfil consumidor (`DADOS_GOV_BR_API_KEY`, só em variável de ambiente) |

Coleta educada: páginas limitadas, pausa entre chamadas, User-Agent
identificado, sem contornar limites da fonte. Se uma fonte oscilar, a
coleta registra a falha no manifesto e a última base boa permanece —
nunca se inventa número para preencher buraco.

## Camadas

- **Bronze** — resposta bruta da fonte, na janela declarada.
- **Prata** — registros normalizados com chaves conformadas: número de
  controle PNCP (chave do contrato), CNPJ do órgão, CNPJ do
  fornecedor, categoria do processo, UF/município. Registro sem chave
  ou sem fim de vigência é descartado e contado no manifesto.
  Fornecedor pessoa física é agregado e nunca identificado.
- **Ouro** — leituras: janelas de vencimento (90/180/365 dias),
  market share por categoria com HHI e recorrência entre órgãos.

## Validação antes de sobrescrever

Uma coleta só substitui a base se passar no portão mínimo: não vazia,
todas as chaves presentes e únicas. Gravação atômica (temporário +
rename). O manifesto (`data/manifest.json`) guarda, por fonte, URL,
janela, data/hora da coleta, contagem, estado e a última tentativa em
caso de falha. O histórico (`data/historico/`) é append-only: um
resumo por coleta, nunca editado.

## Ritmo honesto

Contratos e contratações mudam diariamente; o desenho é coleta diária
dessas fontes e leituras recalculadas a cada coleta. O catálogo do
dados.gov.br muda devagar; a descoberta é semanal e alimenta a fila de
módulos (`data/fila-modulos.json`), nunca o painel direto: conjunto
novo só vira módulo após spike de coleta e licença conferida no
metadado, registrada no manifesto. Licença ausente ou não especificada
bloqueia a fila — metadado não é dado, e licença heterogênea se resolve
conjunto a conjunto. O painel declara
a data da coleta na barra de fontes. Sistema vivo não é tempo real:
é sistema que sabe a idade do próprio dado e diz quando parou.

## Ética do sinal

Vencimento é demanda provável, não promessa de contrato. Market share
e concentração descrevem estrutura de mercado, não conduta de
fornecedor. Toda linha carrega a chave PNCP para leitura do registro
original, e toda leitura admite explicações legítimas. Só CNPJ, órgão
e agregados; nenhum dado pessoal; nenhum dado interno de governo —
apenas o que qualquer cidadão acessa nas bases abertas.
