import os
import sys
import tempfile
import unittest
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from govpulse import collect, marketshare, painel, store, vencimentos

HOJE = date(2026, 12, 21)


def reg(chave, fim, valor=1000.0, categoria="Serviços",
        fornecedor_cnpj="11111111000111", orgao_cnpj="22222222000122",
        uf="DF"):
    return {"chave": chave, "vigencia_fim": fim, "valor_global": valor,
            "categoria": categoria, "fornecedor_cnpj": fornecedor_cnpj,
            "fornecedor": "Fornecedor " + fornecedor_cnpj[:4],
            "orgao_cnpj": orgao_cnpj, "orgao": "Órgão", "uf": uf,
            "objeto": "", "vigencia_inicio": "", "assinatura": "",
            "municipio": "", "ata": ""}


class TestNormalizacao(unittest.TestCase):
    def test_contrato_pj(self):
        bruto = {"numeroControlePNCP": "123-2-000001/2026",
                 "dataVigenciaFim": "2027-06-30",
                 "niFornecedor": "11.111.111/0001-11",
                 "nomeRazaoSocialFornecedor": "Empresa X",
                 "orgaoEntidade": {"cnpj": "22222222000122",
                                   "razaoSocial": "Órgão Y"},
                 "unidadeOrgao": {"ufSigla": "DF"},
                 "categoriaProcesso": {"nome": "Compras"},
                 "valorGlobal": 5000}
        r = collect.normalizar_contrato(bruto)
        self.assertEqual(r["fornecedor_cnpj"], "11111111000111")
        self.assertEqual(r["categoria"], "Compras")

    def test_pessoa_fisica_nunca_identificada(self):
        bruto = {"numeroControlePNCP": "123-2-000002/2026",
                 "dataVigenciaFim": "2027-01-31",
                 "niFornecedor": "12345678901",
                 "nomeRazaoSocialFornecedor": "Nome de Pessoa"}
        r = collect.normalizar_contrato(bruto)
        self.assertEqual(r["fornecedor_cnpj"], "")
        self.assertNotIn("Nome de Pessoa", r["fornecedor"])

    def test_sem_chave_ou_vigencia_descarta(self):
        self.assertIsNone(collect.normalizar_contrato({}))
        self.assertIsNone(collect.normalizar_contrato(
            {"numeroControlePNCP": "x"}))


class TestVencimentos(unittest.TestCase):
    def test_janelas(self):
        registros = [reg("a", "2027-02-01"), reg("b", "2027-05-01"),
                     reg("c", "2027-11-01"), reg("d", "2028-06-01"),
                     reg("e", "2026-11-15"), reg("f", "2020-01-01")]
        g = vencimentos.classificar(registros, HOJE)
        self.assertEqual([r["chave"] for r in g["ate_90"]], ["a"])
        self.assertEqual([r["chave"] for r in g["ate_180"]], ["b"])
        self.assertEqual([r["chave"] for r in g["ate_365"]], ["c"])
        self.assertEqual([r["chave"] for r in g["alem_365"]], ["d"])
        self.assertEqual([r["chave"] for r in g["vencidos_90d"]], ["e"])

    def test_resumo(self):
        r = vencimentos.resumo_janela(
            [reg("a", "2027-02-01", 100.0), reg("b", "2027-02-02", 300.0)])
        self.assertEqual(r["valor_total"], 400.0)
        self.assertEqual(r["por_categoria"]["Serviços"]["contratos"], 2)


class TestMarketShare(unittest.TestCase):
    def test_share_e_hhi(self):
        registros = [reg("a", "2027-01-01", 750.0),
                     reg("b", "2027-01-01", 250.0,
                         fornecedor_cnpj="33333333000133")]
        s = marketshare.share_por_categoria(registros)["Serviços"]
        self.assertEqual(s["top"][0]["share_valor"], 0.75)
        self.assertEqual(s["hhi"], 6250)
        self.assertEqual(s["concentracao"], "alta")

    def test_recorrencia(self):
        registros = [reg("a", "2027-01-01"),
                     reg("b", "2027-01-01",
                         orgao_cnpj="44444444000144")]
        self.assertEqual(marketshare.recorrencia(registros)[0]["orgaos"], 2)


class TestStore(unittest.TestCase):
    def test_falha_preserva_ultima_base_boa(self):
        with tempfile.TemporaryDirectory() as base:
            aceita, _ = store.registrar_coleta(
                base, "pncp-contratos", "url", "janela",
                [reg("a", "2027-01-01")], {})
            self.assertTrue(aceita)
            aceita, motivo = store.registrar_coleta(
                base, "pncp-contratos", "url", "janela", [], {},
                estado="falha", erro="rede fora")
            self.assertFalse(aceita)
            snap = store.ler_json(os.path.join(base, "pncp-contratos.json"))
            self.assertEqual(len(snap["registros"]), 1)
            manifesto = store.ler_json(os.path.join(base, "manifest.json"))
            fonte = manifesto["fontes"]["pncp-contratos"]
            self.assertEqual(fonte["estado"], "ok")
            self.assertEqual(fonte["ultima_tentativa"]["estado"], "falha")
            self.assertTrue(os.listdir(os.path.join(base, "historico")))

    def test_coleta_vazia_recusada(self):
        ok, _ = store.validar_snapshot([])
        self.assertFalse(ok)
        ok, _ = store.validar_snapshot([reg("a", "2027-01-01"),
                                        reg("a", "2027-01-01")])
        self.assertFalse(ok)


class TestPainel(unittest.TestCase):
    def test_quatro_abas_e_barra_de_fontes(self):
        html = painel.gerar(
            {"registros": [reg("a", "2027-02-01")]},
            {"fontes": {"pncp-contratos": {"registros": 1,
                                           "coletado_em": "2026-12-21",
                                           "estado": "ok"}}},
            hoje=HOJE)
        for aba in ("Pulso", "Vencimentos", "Mercado", "Método"):
            self.assertIn(aba, html)
        self.assertIn("coletado em 2026-12-21", html)
        self.assertIn("demanda", html)


if __name__ == "__main__":
    unittest.main()
