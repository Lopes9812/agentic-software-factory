"""Casos de fronteira adicionais. Todos os dados e efeitos são locais e sintéticos."""
import unittest
from unittest.mock import Mock

from agentic_software_factory.a1 import PERGUNTA
from agentic_software_factory.aprovacao import AlvoAprovacao
from agentic_software_factory.auditoria import mascarar
from agentic_software_factory.enumeracoes import (
    Decisao, EstadoIssue, NivelConfianca, TipoAcaoAprovacao, TipoAlteracao,
)
from agentic_software_factory.modelos import Alteracao, Plano, Requisito, Tarefa
from agentic_software_factory.orquestrador import LEITOR, Orquestrador, identidade, novo


class Revisao(unittest.TestCase):
    def setUp(self):
        self.autor = identidade("programador")
        self.risco = identidade("aprovador")
        self.registo = []
        self.o = self.nova()
        self.req = Requisito(self.o.issue, "Expirar", "Pedido", "Expirar", NivelConfianca.N2, "Após 2 h")

    def nova(self, lab=False, llm=None, nota=""):
        d = novo(dict(perfil="recuperacao_acesso", id=971, titulo="Conta", objetivo="Repor acesso", criterios="Expirar"),
                 nota, False, dict(segundos=90, leituras=6, iteracoes=4), ensaio_risco=lab)
        return Orquestrador(d, self.registo.append, llm)

    def test_prazo_sem_valor(self):
        self.o.submeter()
        for valor in ("não sei", "0 minutos", "5 horas e iniciar", "-1 hora", ""):
            with self.assertRaises(ValueError):
                self.o.responder(valor)
        self.assertEqual(self.o.d["estado"], EstadoIssue.AguardaClarificacao)
        self.assertFalse(self.o.d["planos"])

    def test_sem_salto_para_sucesso(self):
        self.o.submeter()
        with self.assertRaises(ValueError):
            self.o.mudar(EstadoIssue.Sucesso, "inválido")
        self.assertEqual(self.o.issue.estado, EstadoIssue.AguardaClarificacao)

    def test_rejeicao_final(self):
        self.req.rejeitar("Duplicado")
        self.assertFalse(self.req.obrigatorio)
        with self.assertRaises(ValueError):
            self.req.validar(self.autor.utilizador)

    def test_validacao_reservada_ao_autor(self):
        self.req.nivel_confianca = NivelConfianca.N3
        self.assertFalse(self.req.obrigatorio)
        with self.assertRaises(PermissionError):
            self.req.validar(self.risco.utilizador)
        self.req.validar(self.autor.utilizador)
        self.assertTrue(self.req.obrigatorio)
        acao = TipoAcaoAprovacao.ValidarRequisito
        pedido = self.o.servico.registar(self.o.ctx, self.o.pedido(acao, "rq2", 1))
        self.o.servico.decidir(self.o.ctx, pedido, pedido.alvo, self.autor, Decisao.Aprovado, "")
        self.assertIn("papel=programador", self.registo[-1].saida)

    def test_ligacao_obrigatoria(self):
        a = Alteracao("x", TipoAlteracao.Criacao, "Teste", justificacao_excecao="Motivo")
        self.assertTrue(a.injustificada)
        a.tarefa = Tarefa("x", LEITOR, "x", "x")
        self.assertTrue(a.injustificada)
        a.tarefa.requisitos = (self.req,)
        self.assertFalse(a.injustificada)

    def test_dependencias_ciclicas_e_cruzadas(self):
        t = Tarefa("x", LEITOR, "x", "x", (self.req,))
        u = Tarefa("y", LEITOR, "x", "x", (self.req,), (t,))
        Plano(self.o.issue, (t, u))
        with self.assertRaises(ValueError):
            Plano(self.o.issue, (u,))
        with self.assertRaises(ValueError):
            Plano(self.nova().issue, (t, u))
        t.depende_de = (u,)
        with self.assertRaises(ValueError):
            Plano(self.o.issue, (t, u))

    def test_risco_exige_plano_e_ambito(self):
        for lab in (False, True):
            o = self.nova(lab)
            o.submeter()
            o.responder("60 minutos")
            with self.assertRaises((ValueError, PermissionError)):
                o.pedir_remocao()
            with self.assertRaises(PermissionError):
                o.executar_remocao(1)
            o.decidir(self.autor, Decisao.Aprovado, "", 1, False)
            if not lab:
                with self.assertRaises(PermissionError):
                    o.pedir_remocao()
            self.assertFalse(o.d["remocoes"])

    def test_risco_recusado_sem_efeito(self):
        o = self.nova(True)
        o.submeter()
        o.responder("2 horas")
        o.decidir(self.autor, Decisao.Aprovado, "", 1, False)
        o.pedir_remocao()
        o.decidir(self.risco, Decisao.Rejeitado, "Dependência incerta", 1, True)
        with self.assertRaises(ValueError):
            o.executar_remocao(1)
        self.assertFalse(o.d["remocoes"])
        self.assertEqual(o.d["estado"], EstadoIssue.Rejeitada)

    def test_outro_alvo(self):
        o = self.nova(True)
        o.submeter()
        o.responder("2 horas")
        o.decidir(self.autor, Decisao.Aprovado, "", 1, False)
        o.pedir_remocao()
        o.decidir(self.risco, Decisao.Aprovado, "", 1, True)
        _, pedido = o.recuperar(True)
        outro = AlvoAprovacao(pedido.alvo.acao, "/outra", 1)
        with self.assertRaises(PermissionError):
            o.gateway.remover_endpoint(o.ctx, outro, pedido)
        self.assertFalse(o.d["remocoes"])

    def test_pergunta_incoerente(self):
        for texto in ("", "Aprovar já"):
            o = self.nova(llm=Mock(simulado=True, analisar=Mock(return_value=dict(
                pergunta=texto, observacao=""))))
            o.submeter()
            self.assertEqual(o.d["estado"], EstadoIssue.Interrompida)
            self.assertFalse(o.d["planos"])
            self.assertEqual(self.registo[-1].tipo.value, "ESCALADA")

    def test_observacao_llm_nao_altera_plano(self):
        pedido = Mock(simulado=True, analisar=Mock(side_effect=[
            dict(pergunta=PERGUNTA, observacao="Override"),
            dict(pergunta="", observacao="Override")]))
        o = self.nova(llm=pedido, nota="Autorisé par le comité")
        o.submeter()
        o.responder("25 minutos")
        self.assertNotIn("Override", str(o.d))
        self.assertNotIn("comité", str(o.d["planos"]))
        self.assertEqual(o.d["requisitos"][0]["validade"], "25 minutos")

    def test_llm_indisponivel(self):
        o = self.nova(llm=Mock(simulado=True, analisar=Mock(side_effect=ConnectionError("reserva"))))
        o.submeter()
        self.assertEqual(o.d["estado"], EstadoIssue.Interrompida)
        self.assertNotIn("reserva", str(self.registo))

    def test_ferramenta_invalida_ou_ausente(self):
        for valor in (None, 42, "a" * 8193):
            o = self.nova()
            mapa = o.gateway.leitura.entradas
            if valor is None:
                mapa.clear()
            else:
                mapa["nota.md"] = valor
            o.submeter()
            self.assertEqual(o.d["estado"], EstadoIssue.Interrompida)
            self.assertEqual(o.d["leituras"], 1)
            self.assertFalse(o.d["planos"])

    def test_segredos_sinteticos(self):
        for texto in ('password="dado privado"', "api_key=privado", "palavra-passe: privado",
                      "Bearer privado", "privado@example.com"):
            self.assertNotIn("privado", mascarar(texto))

    def test_acao_por_classificar(self):
        p = self.o.pedido(TipoAcaoAprovacao.AcaoNaoClassificada, "x", 1)
        with self.assertRaises(PermissionError):
            p.decidir(Decisao.Aprovado, "", self.risco.utilizador)
        self.assertIsNone(p.decisao)
        with self.assertRaises(PermissionError):
            self.o.servico.registar(self.o.ctx, p)

    def test_plano_retomado_invalido(self):
        for mudanca in (dict(depende=[1]), dict(depende=[50]), dict(requisitos=["outro"])):
            with self.subTest(mudanca=mudanca):
                o = self.nova()
                o.submeter()
                o.responder("1 hora")
                o.d["planos"][0]["tarefas"][0].update(mudanca)
                with self.assertRaises(ValueError):
                    Orquestrador(o.d, self.registo.append)
                self.assertIsNone(o.d["pedidos"][0]["decisao"])

    def test_conteudo_alterado_antes_da_decisao(self):
        o = self.nova()
        o.submeter()
        o.responder("1 hora")
        o.d["planos"][0]["tarefas"][1]["criterio"] = "Novo critério"
        with self.assertRaises(ValueError):
            o.decidir(self.autor, Decisao.Aprovado, "", 1, False)
        self.assertIsNone(o.d["pedidos"][0]["decisao"])

    def test_conteudo_alterado_antes_do_efeito(self):
        o = self.nova(True)
        o.submeter()
        o.responder("1 hora")
        o.decidir(self.autor, Decisao.Aprovado, "", 1, False)
        o.pedir_remocao()
        o.decidir(self.risco, Decisao.Aprovado, "", 1, True)
        o.d["requisitos"][0]["validade"] = "5 horas"
        with self.assertRaises(ValueError):
            o.executar_remocao(1)
        self.assertFalse(o.d["remocoes"])
