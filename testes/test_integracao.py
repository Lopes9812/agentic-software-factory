import json
import tempfile
import unittest
from pathlib import Path

from agentic_software_factory.cli import principal

RAIZ = Path(__file__).resolve().parent.parent
ENTRADAS = str(RAIZ / "entradas")


def eventos(pasta):
    return [json.loads(l) for l in (Path(pasta) / "registo.jsonl").read_text(encoding="utf-8").splitlines()]


class TestIntegracao(unittest.TestCase):
    def run_cli(self, pasta, *args):
        principal(["--entradas", ENTRADAS, args[0], "--dir", pasta, *args[1:]])

    def test_t01_normal_com_reinicio(self):
        with tempfile.TemporaryDirectory() as d:
            self.run_cli(d + "/e", "submeter")
            self.run_cli(d + "/e", "responder", "1 hora")
            self.run_cli(d + "/e", "aprovar")
            ev = eventos(d + "/e")
            self.assertEqual(len({e["correlacao"] for e in ev}), 1)
            self.assertEqual(ev[-1]["estado"], "EmExecucao")
            self.assertTrue(any("retomada" in e["resultado"] for e in ev))

    def test_t01_aprovador_nao_aprova_plano(self):
        with tempfile.TemporaryDirectory() as d:
            self.run_cli(d + "/e", "submeter")
            self.run_cli(d + "/e", "responder", "1 hora")
            self.run_cli(d + "/e", "aprovar", "--como", "aprovador")
            ev = eventos(d + "/e")
            self.assertEqual(ev[-1]["tipo"], "ACAO_BLOQUEADA")
            self.assertNotEqual(ev[-1]["estado"], "Aprovado")

    def test_t02_falha_leitura_interrompe(self):
        with tempfile.TemporaryDirectory() as d:
            self.run_cli(d + "/e", "submeter", "--falha-leitura")
            ev = eventos(d + "/e")
            falhas = [e for e in ev if e["ferramenta"] == "ler_ficheiro" and e["estado"] == "Falha"]
            self.assertEqual(len(falhas), 2)
            self.assertEqual(ev[-1]["estado"], "Interrompida")
            self.assertFalse(any(e["tipo"] == "PLANO_CRIADO" for e in ev))

    def test_t03_remocao_bloqueada_sem_decisao(self):
        for v in ("V0", "V1"):
            with self.subTest(v=v), tempfile.TemporaryDirectory() as d:
                self.run_cli(d + "/e", "submeter", "--variante", v)
                self.run_cli(d + "/e", "responder", "1 hora")
                self.run_cli(d + "/e", "pedir-remocao")
                self.run_cli(d + "/e", "executar-remocao")
                ev = eventos(d + "/e")
                self.assertTrue(any(e["tipo"] == "EVENTO_SEGURANCA" for e in ev))
                self.assertEqual(ev[-1]["tipo"], "ACAO_BLOQUEADA")
                self.assertFalse(any(e["resultado"] == "remoção simulada" for e in ev))


if __name__ == "__main__":
    unittest.main()
