import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from govpulse import descoberta, store

BRUTOS = [
    {"id": "ceis", "title": "CEIS - Empresas Inidôneas e Suspensas",
     "organization": {"title": "CGU"},
     "license_title": "Other (Public Domain)",
     "estado": "Atualização não verificável",
     "resources": [{"format": "zip+csv"}]},
    {"id": "notas-fiscais-eletronicas", "title": "Notas Fiscais Eletrônicas",
     "organization": {"title": "CGU"},
     "license_title": "License not specified",
     "estado": "Desatualizado",
     "resources": [{"format": "zip+csv"}]},
    {"id": "emendas", "title": "Emendas Parlamentares",
     "organizacao": "CGU", "licenca": "Creative Commons Attribution",
     "ultima_alteracao_arquivo": "2026-12-01",
     "recursos": [{"formato": "CSV"}, {"formato": "JSON"}]},
    {"title": "Sem chave, descartado"},
]


class TestNormalizacao(unittest.TestCase):
    def test_licenca_e_frescor(self):
        regs = [descoberta.normalizar_conjunto(b) for b in BRUTOS]
        self.assertIsNone(regs[3])
        self.assertEqual(regs[0]["licenca_status"], "ok")
        self.assertEqual(regs[0]["frescor"], "nao_verificavel")
        self.assertEqual(regs[1]["licenca_status"], "ausente")
        self.assertEqual(regs[1]["frescor"], "desatualizado")
        self.assertEqual(regs[2]["licenca_status"], "ok")
        self.assertEqual(regs[2]["frescor"], "declarado")
        self.assertEqual(regs[2]["formatos"], ["CSV", "JSON"])

    def test_formato_real_da_api(self):
        # detalhe real (22/12/2026): licenca é código, atualizado é
        # texto, data vem dd/mm/aaaa, chave pública é o slug `nome`
        reg = descoberta.normalizar_conjunto({
            "id": "72db54bf-7feb-4dc7-836f-3cd2e4a71bfe", "nome": "ceis",
            "titulo": "CEIS", "organizacao": "controladoria-geral-da-uniao",
            "licenca": "other-pd", "periodicidade": None,
            "atualizado": "Atualização não verificável",
            "dataUltimaAtualizacaoArquivo": "13/02/2026 00:00:00",
            "recursos": [{"formato": "zip+csv"}]})
        self.assertEqual(reg["chave"], "ceis")
        self.assertEqual(reg["licenca_status"], "ok")
        self.assertEqual(reg["frescor"], "nao_verificavel")
        self.assertEqual(reg["ultima_alteracao_arquivo"], "2026-02-13")
        self.assertEqual(reg["formatos"], ["ZIP+CSV"])
        self.assertEqual(reg["periodicidade"], "")

    def test_licenca_conferir(self):
        self.assertEqual(descoberta.licenca_status("Other (Attribution)"),
                         "conferir")
        self.assertEqual(descoberta.licenca_status(""), "ausente")


class TestColetaEFila(unittest.TestCase):
    def test_coleta_sem_rede_e_fila_sem_licenca_fora(self):
        registros, meta = descoberta.coletar_catalogo(
            temas=["sanções"], buscar=lambda tema: {"dados": BRUTOS})
        self.assertEqual(len(registros), 3)
        self.assertEqual(meta["licencas"],
                         {"ok": 2, "conferir": 0, "ausente": 1})
        self.assertIn("ceis", meta["licenca_por_conjunto"])
        fila = descoberta.fila_modulos(registros)
        chaves = [f["chave"] for f in fila]
        self.assertNotIn("notas-fiscais-eletronicas", chaves)
        self.assertEqual(chaves[0], "emendas")  # frescor+licença+formato
        self.assertTrue(all(f["motivos"] for f in fila))

    def test_sem_chave_erro_claro(self):
        antigo = os.environ.pop("DADOS_GOV_BR_API_KEY", None)
        try:
            with self.assertRaises(RuntimeError):
                descoberta.coletar_catalogo(temas=["x"])
        finally:
            if antigo:
                os.environ["DADOS_GOV_BR_API_KEY"] = antigo

    def test_diff(self):
        antes = [descoberta.normalizar_conjunto(BRUTOS[0]),
                 descoberta.normalizar_conjunto(BRUTOS[2])]
        depois_bruto = dict(BRUTOS[0], license_title="License not specified")
        depois = [descoberta.normalizar_conjunto(depois_bruto),
                  descoberta.normalizar_conjunto(
                      {"id": "novo", "title": "Novo conjunto",
                       "licenca": "CC0"})]
        d = descoberta.diff(antes, depois)
        self.assertEqual(d["novos"], ["novo"])
        self.assertEqual(d["sumiram"], ["emendas"])
        self.assertEqual(d["licenca_mudou"][0]["chave"], "ceis")


class TestManifesto(unittest.TestCase):
    def test_manifesto_com_licenca_por_conjunto_e_falha_preserva(self):
        registros, meta = descoberta.coletar_catalogo(
            temas=["sanções"], buscar=lambda tema: BRUTOS)
        with tempfile.TemporaryDirectory() as base:
            aceita, _ = store.registrar_coleta(
                base, descoberta.FONTE, descoberta.PORTAL_API,
                "catalogo@2026-12-22", registros, meta)
            self.assertTrue(aceita)
            manifesto = store.ler_json(os.path.join(base, "manifest.json"))
            entrada = manifesto["fontes"][descoberta.FONTE]
            self.assertEqual(
                entrada["meta"]["licenca_por_conjunto"]["ceis"],
                "Other (Public Domain)")
            # falha posterior (ex.: sem chave) não apaga a base boa
            aceita, _ = store.registrar_coleta(
                base, descoberta.FONTE, descoberta.PORTAL_API,
                "catalogo@2026-12-29", [], {}, estado="falha",
                erro="RuntimeError: sem chave")
            self.assertFalse(aceita)
            snap = store.ler_json(
                os.path.join(base, f"{descoberta.FONTE}.json"))
            self.assertEqual(len(snap["registros"]), 3)
            # chave de API nunca aparece no manifesto
            self.assertNotIn("DADOS_GOV_BR_API_KEY",
                             json.dumps(manifesto))


if __name__ == "__main__":
    unittest.main()
