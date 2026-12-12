"""Valida a mesma vertical com uma issue de outro domínio, em processos distintos."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

RAIZ = Path(__file__).resolve().parents[1]

class Generalizacao(unittest.TestCase):
    def correr(self, db, *args, codigo=0):
        p = subprocess.run([sys.executable, "-m", "agentic_software_factory.cli",
                            "--db", str(db), *args], cwd=RAIZ, capture_output=True,
                           encoding="utf-8", timeout=15)
        self.assertEqual(p.returncode, codigo, p.stderr)
        return json.loads(p.stdout) if p.stdout else None

    def test_issue_de_ordenacao(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "teste.sqlite"
            entrada = self.correr(db, "submeter", "--issue", "exemplos/issue202.json")
            self.assertEqual(entrada["estado"], "AguardaClarificacao")
            self.assertIn("prioridade", entrada["pergunta"])
            plano = self.correr(db, "responder", "Sem classificação: prioridade mínima")
            self.assertEqual(plano["estado"], "AguardaAprovacao")
            self.assertIsNone(plano["pedidos"][0]["decisao"])
            tarefas = plano["planos"][0]["tarefas"]
            self.assertEqual(tarefas[1]["descricao"], entrada["objetivo"])
            self.assertIn("prioridade mínima", tarefas[1]["criterio"])
            self.assertNotIn("e-mail", str(tarefas))
            self.assertNotIn("Validade:", str(tarefas))
            self.assertNotIn("prazo confirmado", str(tarefas))
            self.correr(db, "--papel", "auditor", "aprovar", "--versao", "1", codigo=1)
            final = self.correr(db, "aprovar", "--versao", "1")
            self.assertEqual(final["estado"], "EmExecucao")
            self.assertEqual(final["correlacao"], entrada["correlacao"])
            self.assertEqual(final["pedidos"][0]["id"], plano["pedidos"][0]["id"])
            self.correr(db, "pedir-remocao", codigo=1)
            self.assertFalse(self.correr(db, "estado")["remocoes"])

    def test_issue_completa_sem_pergunta(self):
        with tempfile.TemporaryDirectory() as tmp:
            caminho = Path(tmp) / "issue.json"
            caminho.write_text(json.dumps(dict(id=203, titulo="Exportar CSV",
                objetivo="Exportar tarefas em CSV", criterios="Cabeçalho e codificação UTF-8")),
                encoding="utf-8")
            plano = self.correr(Path(tmp) / "teste.sqlite", "submeter", "--issue", str(caminho))
            self.assertEqual(plano["estado"], "AguardaAprovacao")
            self.assertNotIn("pergunta", plano)
            self.assertNotIn("e-mail", str(plano["planos"]))
            self.assertIsNone(plano["pedidos"][0]["decisao"])
