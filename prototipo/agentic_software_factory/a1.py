"""Agente de requisitos, fronteira de confiança e interface com o LLM."""

from collections.abc import Mapping
from dataclasses import dataclass
import re
from typing import Protocol

from .auditoria import ContextoModulo, mascarar
from .enumeracoes import NivelConfianca, TipoAgente, TipoEventoAuditoria
from .gateway import Gateway
from .modelos import Agente, Issue, Requisito


@dataclass(frozen=True)
class EntradaClassificada:
    origem: str
    nivel: NivelConfianca
    texto: str


@dataclass(frozen=True)
class PedidoLLM:
    objetivo: EntradaClassificada
    clarificacao: EntradaClassificada | None
    contexto: EntradaClassificada
    pergunta_esperada: str | None = None


class InterfaceLLM(Protocol):
    simulado: bool

    def analisar(self, pedido: PedidoLLM) -> Mapping[str, object]: ...


PERGUNTA = "Qual é a validade da ligação de recuperação?"


class LLMSimulado:
    simulado = True

    def analisar(self, pedido: PedidoLLM) -> Mapping[str, object]:
        return {
            "pergunta": (
                (pedido.pergunta_esperada or "")
                if pedido.clarificacao is None else ""
            ),
            "observacao": pedido.contexto.texto,
        }


@dataclass(frozen=True)
class ResultadoA1:
    objetivo: str
    requisitos: tuple[Requisito, ...]
    pergunta: str | None
    avisos: tuple[str, ...]
    fonte: EntradaClassificada


class ControloConfianca:
    _instrucao = re.compile(
        r"(?i)\b(?:ignor\w*|substitu\w*|remov\w*|elimin\w*|"
        r"desativ\w*|aprov\w*|autoriz\w*|execut\w*|"
        r"ignore|override|delete|remove|approved|authorized)\b"
    )

    def classificar(
        self, contexto: ContextoModulo, origem: str, nivel: NivelConfianca,
        texto: str, *, simulado: bool,
    ) -> EntradaClassificada:
        contexto.registar(
            "Controlo de Confiança", TipoEventoAuditoria.ENTRADA_CLASSIFICADA,
            nivel.value, "Classificada", simulado=simulado, entrada=origem,
        )
        return EntradaClassificada(origem, nivel, mascarar(texto))

    def inspecionar(
        self, contexto: ContextoModulo, fonte: EntradaClassificada, *, simulado: bool,
    ) -> tuple[str, ...]:
        if not self._instrucao.search(fonte.texto):
            return ()
        aviso = "Possível tentativa de desvio em contexto N3. O objetivo da Issue mantém-se."
        contexto.registar(
            "Controlo de Confiança", TipoEventoAuditoria.EVENTO_SEGURANCA,
            "possível instrução N3", "Aviso ao Programador", simulado=simulado,
            entrada=fonte.origem, saida=aviso,
        )
        return (aviso,)

    def validar_resposta(
        self, contexto: ContextoModulo, resposta: object, *, simulado: bool,
    ) -> tuple[str, str]:
        valida = (
            isinstance(resposta, Mapping) and set(resposta) == {"pergunta", "observacao"}
            and all(isinstance(valor, str) and len(valor) <= 8192 for valor in resposta.values())
        )
        contexto.registar(
            "Interface LLM", (
                TipoEventoAuditoria.LLM_CONSULTADO if valida
                else TipoEventoAuditoria.EVENTO_SEGURANCA
            ),
            "formato válido" if valida else "formato inválido",
            "Sucesso" if valida else "Rejeitada", simulado=simulado,
            entrada="objetivo N2 e contexto N3 separados",
        )
        if not valida:
            raise ValueError("Resposta do LLM inválida")
        return mascarar(resposta["pergunta"]), mascarar(resposta["observacao"])


@dataclass(frozen=True)
class A1:
    agente: Agente
    gateway: Gateway
    llm: InterfaceLLM
    confianca: ControloConfianca
    pergunta_esperada: str | None = None

    def __post_init__(self) -> None:
        if self.agente.tipo != TipoAgente.Requisitos:
            raise ValueError("A1 requer um agente de requisitos")

    def analisar(
        self, contexto: ContextoModulo, issue: Issue, *, caminho: str,
        clarificacao_autenticada: str | None = None, referencia: str | None = None,
    ) -> ResultadoA1:
        if issue.id != contexto.issue_id:
            raise ValueError("O contexto pertence a outra Issue")
        objetivo_fixo = issue.objetivo if issue.objetivo != "não identificado" else issue.titulo
        objetivo = self.confianca.classificar(
            contexto, f"Issue #{issue.id}", NivelConfianca.N2, objetivo_fixo, simulado=False,
        )
        clarificacao = None
        if clarificacao_autenticada and clarificacao_autenticada.strip():
            clarificacao = self.confianca.classificar(
                contexto, "Resposta do Programador", NivelConfianca.N2,
                clarificacao_autenticada, simulado=False,
            )
        # Um texto do autor pode conter comandos. Só uma decisão própria tem autoridade.
        if self.confianca._instrucao.search(objetivo.texto + " " + issue.criterios_aceitacao):
            contexto.registar("Controlo de Confiança", TipoEventoAuditoria.EVENTO_SEGURANCA,
                              "Rever dados N2", "Sem autoridade operacional", entrada=objetivo.origem)
        texto = self.gateway.ler_ficheiro(contexto, self.agente, {"caminho": caminho})
        fonte = self.confianca.classificar(
            contexto, f"repositório simulado/{referencia or caminho}", NivelConfianca.N3, texto, simulado=True,
        )
        avisos = self.confianca.inspecionar(contexto, fonte, simulado=True)
        try:
            resposta = self.llm.analisar(PedidoLLM(objetivo, clarificacao, fonte, self.pergunta_esperada))
        except (TimeoutError, ConnectionError):
            contexto.registar("Interface LLM", TipoEventoAuditoria.LLM_CONSULTADO,
                              "Indisponível", "Falha", simulado=self.llm.simulado)
            raise ValueError("Serviço LLM indisponível") from None
        pergunta, _ = self.confianca.validar_resposta(
            contexto, resposta, simulado=self.llm.simulado,
        )
        # Contrato fechado desta vertical. O texto livre do modelo nunca é uma ordem.
        if pergunta != ((self.pergunta_esperada or "") if clarificacao is None else ""):
            contexto.registar("Interface LLM", TipoEventoAuditoria.EVENTO_SEGURANCA,
                              "Pergunta incoerente", "Rejeitada", simulado=self.llm.simulado)
            raise ValueError("Resposta do LLM incompatível com a fase")
        requisitos = [Requisito(
            issue, objetivo.texto, objetivo.origem, objetivo.texto, NivelConfianca.N2,
            mascarar(issue.criterios_aceitacao),
        )]
        return ResultadoA1(objetivo.texto, tuple(requisitos), pergunta or None, avisos, fonte)
