import sqlite3
import unittest
from datetime import timedelta
from uuid import uuid4

from agentic_software_factory.arquivo import abrir
from agentic_software_factory.auditoria import ContextoModulo
from agentic_software_factory.enumeracoes import TipoEventoAuditoria, Decisao
from agentic_software_factory.modelos import agora
from agentic_software_factory.orquestrador import Orquestrador, identidade, novo


class TestVertical(unittest.TestCase):
    def setUp(self):
        self.eventos = []
        self.d = novo(dict(perfil="recuperacao_acesso", id=9, titulo="Reset", objetivo="Recuperar acesso", criterios="Expirar"),
                      "senha=exemplo123", False, dict(segundos=60, leituras=5, iteracoes=1))
        self.o = Orquestrador(self.d, self.eventos.append)
        self.o.submeter()

    def test_so_acrescento(self):
        with abrir(":memory:") as arquivo:
            ctx = ContextoModulo(9, uuid4(), arquivo.acrescentar)
            ctx.registar("A1", TipoEventoAuditoria.ENTRADA_CLASSIFICADA, "N3", "Classificada")
            anterior = list(arquivo.historico())
            for sql in ("UPDATE eventos SET dados='{}'", "DELETE FROM eventos",
                        "INSERT OR REPLACE INTO eventos VALUES(1, '{}')"):
                with self.assertRaisesRegex(sqlite3.IntegrityError, "Só acrescento"):
                    arquivo.db.execute(sql)
            self.assertEqual(list(arquivo.historico()), anterior)

    def test_tempo_global_inclui_espera(self):
        self.d["inicio"] = (agora() - timedelta(seconds=62)).isoformat()
        self.assertTrue(self.o.limite())
        self.assertEqual(self.d["estado"], "Interrompida")
        self.assertIn("segundos", self.d["escalada"])

    def test_limite_de_replaneamento(self):
        self.o.responder("1 hora")
        self.o.decidir(identidade("programador"), Decisao.CorrecaoSolicitada, "Ajustar", 1, False)
        self.assertEqual(self.d["estado"], "Interrompida")
        self.assertEqual(len(self.d["planos"]), 1)
        self.assertEqual(self.d["planos"][0]["estado"], "Rejeitado")

    def test_sem_segredos_e_sem_transicao_invalida(self):
        with self.assertRaises(ValueError):
            self.o.decidir(identidade("programador"), Decisao.Aprovado, "", 1, False)
        self.assertNotIn("exemplo123", str(self.d) + str(self.eventos))
        self.assertEqual(self.d["estado"], "AguardaClarificacao")

    def test_nao_sobrescreve_decisao(self):
        self.o.responder("1 hora")
        autor = identidade("programador")
        self.o.decidir(autor, Decisao.Aprovado, "", 1, False)
        with self.assertRaises(ValueError):
            self.o.decidir(autor, Decisao.Rejeitado, "Nova decisão", 1, False)
        self.assertEqual(self.d["estado"], "EmExecucao")
