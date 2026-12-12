"""Contrato de eventos para o coletor fornecido pela aplicação."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
import re
from uuid import UUID

from .enumeracoes import TipoEventoAuditoria
from .modelos import agora


@dataclass(frozen=True)
class EventoModulo:
    instante: datetime
    issue_id: int
    correlacao: UUID
    componente: str
    tipo: TipoEventoAuditoria
    resultado: str
    estado: str
    simulado: bool
    ferramenta: str = ""
    entrada: str = ""
    saida: str = ""


@dataclass(frozen=True)
class ContextoModulo:
    issue_id: int
    correlacao: UUID
    acrescentar_evento: Callable[[EventoModulo], None]

    def registar(
        self, componente: str, tipo: TipoEventoAuditoria, resultado: str,
        estado: str, *, simulado: bool = False, ferramenta: str = "",
        entrada: str = "", saida: str = "",
    ) -> None:
        self.acrescentar_evento(EventoModulo(
            agora(), self.issue_id, self.correlacao, componente, tipo,
            resultado, estado, simulado, ferramenta, entrada, saida,
        ))


_segredos = re.compile(
    r'''(?i)\b(?:token|secret|password|senha|palavra-passe|api[_-]?key)["']?\s*[:=]\s*'''
    r'''(?:"[^"\n]*"|'[^'\n]*'|\S+)'''
    r"|\bBearer\s+\S+|\b[\w.+-]+@[\w.-]+\.[a-z]{2,}\b"
)


def mascarar(texto: str) -> str:
    return _segredos.sub("[mascarado]", texto)
