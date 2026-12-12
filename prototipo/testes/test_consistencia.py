"""Provas independentes da consola e do domínio. Não executam um projeto gerado."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from agentic_software_factory import cli
from agentic_software_factory.arquivo import abrir
from agentic_software_factory.enumeracoes import (
    ClassePermissao, Decisao, EstadoChangeSet, EstadoPlano,
    NivelConfianca, TipoAgente, TipoAlteracao,
)
from agentic_software_factory.modelos import (
    Agente, Alteracao, ChangeSet, Execucao, Issue, PermissaoFerramenta,
    Plano, Politica, Requisito, Tarefa,
)
from agentic_software_factory.orquestrador import identidade, MATRIZ, Orquestrador


class Dominio(unittest.TestCase):
    def setUp(self):
        self.issue = Issue(811, "Acesso", "Repor", identidade("programador").utilizador)
        self.autor = Agente("A3", TipoAgente.Desenvolvimento)
        self.revisor = Agente("A5", TipoAgente.RevisaoSeguranca)
        r = Requisito(self.issue, "Prazo", "Issue", "Expirar", NivelConfianca.N2, "60 min")
        self.t = Tarefa("Prazo", self.autor, "Plano aprovado", "Testar", (r,))
        self.a = Alteracao("token.py", TipoAlteracao.Modificacao, "Prazo", self.t)

    def proposta(self, revisor=None, ramo="teste-811"):
        return ChangeSet(self.issue, ramo, self.autor, revisor or self.revisor, (self.a,))

    def test_papeis_distintos_e_ramo(self):
        for revisor in (self.autor, Agente("A3", TipoAgente.RevisaoSeguranca),
                        Agente("A6", TipoAgente.Desenvolvimento)):
            with self.assertRaises(ValueError):
                self.proposta(revisor)
        for ramo in ("main", "refs/heads/main"):
            with self.assertRaises(ValueError):
                self.proposta(ramo=ramo)

    def test_parecer_sobre_elo_em_falta(self):
        cs = self.proposta()
        cs.submeter_revisao()
        self.a.tarefa = None
        with self.assertRaises(ValueError):
            cs.registar_parecer(Decisao.Aprovado, "Revisão de teste")
        self.assertEqual(cs.estado, EstadoChangeSet.EmRevisao)
        cs.registar_parecer(Decisao.CorrecaoSolicitada, "Ligar a uma tarefa")
        self.assertEqual(cs.estado, EstadoChangeSet.CorrecaoPedida)

    def test_parecer_e_ambito(self):
        cs = self.proposta()
        cs.submeter_revisao()
        self.a.fora_do_ambito = True
        with self.assertRaises(ValueError):
            cs.registar_parecer(Decisao.Aprovado, "Revisão")
        self.a.fora_do_ambito = False
        cs.registar_parecer(Decisao.Aprovado, "Âmbito reposto no exemplo")
        self.assertEqual(cs.estado, EstadoChangeSet.Aprovado)

    def test_politica_obrigatoria(self):
        admin = identidade("administrador").utilizador
        politica = Politica(1, "Local", admin, 3, 60, 25, MATRIZ)
        plano = Plano(self.issue, (self.t,), estado=EstadoPlano.Aprovado)
        execucao = Execucao(self.issue, plano, politica)
        with self.assertRaises(ValueError):
            execucao.iniciar()
        politica.ativar()
        execucao.iniciar()
        self.assertIsNotNone(execucao.data_inicio)

    def test_permissao_de_risco_sem_agente(self):
        with self.assertRaises(ValueError):
            PermissaoFerramenta("operacao", ("operacao",), ClassePermissao.A, self.autor)
        with self.assertRaises(ValueError):
            PermissaoFerramenta("operacao", (), ClassePermissao.L, self.autor)
        self.assertFalse(PermissaoFerramenta("ler", ("ler",), ClassePermissao.L,
                                            self.autor, ativa=False).autoriza("ler"))


class Transacoes(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.db = str(Path(pasta.name) / "teste.sqlite")

    def comando(self, *args, codigo=0):
        saida = io.StringIO()
        with patch("sys.argv", ["cli", "--db", self.db, *args]), \
                contextlib.redirect_stdout(saida), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(), codigo)
        return json.loads(saida.getvalue()) if saida.getvalue() else None

    def test_falha_apos_eventos_intermedios(self):
        self.comando("submeter")
        with abrir(self.db) as ar:
            anterior = ar.carregar()
            eventos = list(ar.historico())
        with patch.object(Orquestrador, "pedir", side_effect=ValueError("Recusa de teste")):
            self.comando("responder", "1 hora", codigo=1)
        with abrir(self.db) as ar:
            final = list(ar.historico())
            self.assertEqual(anterior, ar.carregar())
            self.assertEqual(eventos, final[:-1])
            self.assertEqual(final[-1]["tipo"], "ACAO_BLOQUEADA")

    def test_vistas_e_historico(self):
        self.comando("submeter")
        plano = self.comando("responder", "2 horas")
        self.assertIn("planos", plano)
        self.assertNotIn("nota", plano)
        self.assertIn("planos", self.comando("--papel", "auditor", "estado"))
        self.assertEqual(self.comando("--papel", "aprovador", "estado")["pedidos"], [])
        self.assertNotIn("planos", self.comando("--papel", "administrador", "estado"))
        self.comando("--papel", "administrador", "historico", codigo=1)
