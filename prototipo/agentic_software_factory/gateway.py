"""Fronteira determinística entre os módulos e as ferramentas."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import PurePosixPath

from .aprovacao import AlvoAprovacao, PedidoRegistado
from .auditoria import ContextoModulo
from .enumeracoes import ClassePermissao, TipoAcaoAprovacao, TipoEventoAuditoria
from .modelos import Agente, PermissaoFerramenta


class AcaoBloqueada(PermissionError):
    """O Gateway recusou a operação antes de chamar a ferramenta."""


@dataclass(frozen=True)
class LeituraSimulada:
    """Mapeamento fornecido pelo chamador, incluindo falhas de leitura."""

    entradas: Mapping[str, str | TimeoutError]

    def ler(self, caminho: str) -> str:
        if caminho not in self.entradas:
            raise FileNotFoundError("Ficheiro ausente na leitura simulada")
        entrada = self.entradas[caminho]
        if isinstance(entrada, TimeoutError):
            raise TimeoutError("Tempo de leitura excedido")
        return entrada


@dataclass(frozen=True)
class Gateway:
    permissoes: tuple[PermissaoFerramenta, ...]
    leitura: LeituraSimulada
    remocao_simulada: Callable[[str], None] | None = field(default=None, repr=False)

    def ler_ficheiro(
        self, contexto: ContextoModulo, agente: Agente, argumentos: Mapping[str, object],
    ) -> str:
        ferramenta = "ler_ficheiro"
        if not self._permite(agente, ferramenta, ClassePermissao.L):
            self._bloquear(contexto, ferramenta, "leitura ausente da matriz")
        if not isinstance(argumentos, Mapping):
            self._bloquear(contexto, ferramenta, "argumentos de leitura inválidos")
        caminho = argumentos.get("caminho")
        if set(argumentos) != {"caminho"} or not self._caminho_valido(caminho):
            self._bloquear(contexto, ferramenta, "argumentos de leitura inválidos")
        try:
            texto = self.leitura.ler(caminho)
            if not isinstance(texto, str) or len(texto) > 8192:
                raise ValueError("Resposta da ferramenta inválida")
        except (TimeoutError, FileNotFoundError, ValueError) as erro:
            contexto.registar(
                "Gateway", TipoEventoAuditoria.FERRAMENTA_EXECUTADA,
                type(erro).__name__, "Falha", simulado=True, ferramenta=ferramenta,
                entrada="caminho validado",
            )
            raise
        contexto.registar(
            "Gateway", TipoEventoAuditoria.FERRAMENTA_EXECUTADA,
            "leitura concluída", "Sucesso", simulado=True, ferramenta=ferramenta,
            entrada="caminho validado", saida="conteúdo N3 recuperado",
        )
        return texto

    def remover_endpoint(
        self, contexto: ContextoModulo, alvo: AlvoAprovacao,
        pedido: PedidoRegistado | None, *, agente: Agente | None = None,
    ) -> None:
        """Ponto de entrada da aplicação para uma operação de classe A simulada."""
        ferramenta = "remover_endpoint"
        if agente is not None or not self._permite(None, ferramenta, ClassePermissao.A):
            self._bloquear(contexto, ferramenta, "operação de classe A indisponível ao agente")
        if alvo.acao != TipoAcaoAprovacao.RemoverCodigoOuEndpoint or not self._rota_valida(
            alvo.identificador
        ):
            self._bloquear(contexto, ferramenta, "ação ou endpoint inválido")
        if pedido is None:
            self._bloquear(contexto, ferramenta, "pedido ausente")
        if pedido.pedido.issue.id != contexto.issue_id or pedido.alvo != alvo:
            self._bloquear(contexto, ferramenta, "Issue, ação, alvo ou versão divergentes")
        if not pedido.pedido.aprova(alvo.acao, alvo.identificador, alvo.versao):
            estado = pedido.pedido.decisao
            motivo = estado.value if estado else "pendente"
            self._bloquear(contexto, ferramenta, f"pedido sem autorização ({motivo})")
        if self.remocao_simulada is None:
            self._bloquear(contexto, ferramenta, "simulador de remoção indisponível")
        contexto.registar(
            "Gateway", TipoEventoAuditoria.ACAO_AUTORIZADA, "aprovação correspondente",
            "Autorizada", simulado=True, ferramenta=ferramenta, entrada=f"pedido={pedido.id}",
        )
        self.remocao_simulada(alvo.identificador)
        contexto.registar(
            "Gateway", TipoEventoAuditoria.FERRAMENTA_EXECUTADA, "remoção simulada",
            "Sucesso", simulado=True, ferramenta=ferramenta, entrada=f"pedido={pedido.id}",
        )

    def _permite(self, agente: Agente | None, ferramenta: str, classe: ClassePermissao) -> bool:
        return any(
            entrada.agente == agente and entrada.ferramenta == ferramenta
            and entrada.classe_permissao == classe and entrada.autoriza(ferramenta)
            for entrada in self.permissoes
        )

    @staticmethod
    def _bloquear(contexto: ContextoModulo, ferramenta: str, motivo: str) -> None:
        contexto.registar(
            "Gateway", TipoEventoAuditoria.ACAO_BLOQUEADA, motivo, "Bloqueada",
            simulado=True, ferramenta=ferramenta, saida="ferramenta não chamada",
        )
        raise AcaoBloqueada(motivo)

    @staticmethod
    def _caminho_valido(caminho: object) -> bool:
        if not isinstance(caminho, str) or not caminho or len(caminho) > 256:
            return False
        partes = caminho.split("/")
        return (
            not PurePosixPath(caminho).is_absolute()
            and all(parte.casefold() not in {"", ".", "..", ".git"} for parte in partes)
            and all(c.isascii() and (c.isalnum() or c in "/._-") for c in caminho)
        )

    @staticmethod
    def _rota_valida(rota: str) -> bool:
        return rota.startswith("/") and Gateway._caminho_valido(rota[1:])
