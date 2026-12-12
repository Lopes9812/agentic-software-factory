"""Serviço de aprovação humana para DA03 e DE03."""

from dataclasses import dataclass, field
from uuid import UUID, uuid4

from .auditoria import ContextoModulo, mascarar
from .enumeracoes import Decisao, PapelUtilizador, TipoAcaoAprovacao, TipoEventoAuditoria
from .modelos import PedidoAprovacao, Utilizador, exigir_texto


@dataclass(frozen=True)
class AlvoAprovacao:
    acao: TipoAcaoAprovacao
    identificador: str
    versao: int

    def __post_init__(self) -> None:
        if not isinstance(self.acao, TipoAcaoAprovacao):
            raise ValueError("Ação inválida")
        if self.acao == TipoAcaoAprovacao.AcaoNaoClassificada:
            raise PermissionError("Classificar a ação antes de criar o pedido")
        exigir_texto(self.identificador, "Identificador do alvo")
        if type(self.versao) is not int or self.versao < 1:
            raise ValueError("Versão inválida")


@dataclass(frozen=True)
class IdentidadeAutenticada:
    """Identidade verificada pela aplicação e referência opaca para auditoria."""

    utilizador: Utilizador
    referencia: UUID

    def __post_init__(self) -> None:
        if not isinstance(self.utilizador, Utilizador) or not isinstance(self.referencia, UUID):
            raise TypeError("É necessária uma identidade autenticada")


@dataclass(frozen=True)
class PedidoRegistado:
    pedido: PedidoAprovacao
    id: UUID = field(default_factory=uuid4)

    @property
    def alvo(self) -> AlvoAprovacao:
        return AlvoAprovacao(
            self.pedido.tipo_acao, self.pedido.objeto_id, self.pedido.versao_alvo,
        )


class ServicoAprovacao:
    def registar(
        self, contexto: ContextoModulo, pedido: PedidoAprovacao,
    ) -> PedidoRegistado:
        AlvoAprovacao(pedido.tipo_acao, pedido.objeto_id, pedido.versao_alvo)
        if pedido.issue.id != contexto.issue_id or pedido.decisao is not None:
            raise ValueError("É necessário um pedido pendente da mesma Issue")
        registo = PedidoRegistado(pedido)
        contexto.registar(
            "Aprovação", TipoEventoAuditoria.PEDIDO_APROVACAO_CRIADO,
            "pedido criado", "Pendente", entrada=self._metadados(registo),
        )
        return registo

    def decidir(
        self, contexto: ContextoModulo, registo: PedidoRegistado,
        alvo: AlvoAprovacao, identidade: IdentidadeAutenticada,
        decisao: Decisao, motivo: str,
    ) -> None:
        pedido = registo.pedido
        papel = (
            PapelUtilizador.programador
            if pedido.tipo_acao in (TipoAcaoAprovacao.AprovarPlano, TipoAcaoAprovacao.ValidarRequisito)
            else PapelUtilizador.aprovador
        )
        metadados = self._metadados(registo)
        try:
            if pedido.issue.id != contexto.issue_id or alvo != registo.alvo:
                raise ValueError("Issue, ação, alvo ou versão divergentes")
            if not isinstance(identidade, IdentidadeAutenticada):
                raise PermissionError("Identidade autenticada em falta")
            pedido.decidir(decisao, motivo, identidade.utilizador)
        except (ValueError, PermissionError) as erro:
            contexto.registar(
                "Aprovação", TipoEventoAuditoria.ACAO_BLOQUEADA, str(erro),
                pedido.decisao.value if pedido.decisao else "Pendente", entrada=metadados,
            )
            raise
        tipo = {
            Decisao.Aprovado: TipoEventoAuditoria.APROVACAO_CONCEDIDA,
            Decisao.Rejeitado: TipoEventoAuditoria.APROVACAO_REJEITADA,
            Decisao.CorrecaoSolicitada: TipoEventoAuditoria.CORRECAO_SOLICITADA,
        }[decisao]
        contexto.registar(
            "Aprovação", tipo, "decisão registada", decisao.value,
            entrada=metadados,
            saida=f"decisor={identidade.referencia} papel={papel.value} "
                  f"instante={pedido.data_decisao.isoformat()} "
                  f"motivo={mascarar(motivo) if motivo.strip() else 'dispensado'}",
        )

    @staticmethod
    def _metadados(registo: PedidoRegistado) -> str:
        return (
            f"pedido={registo.id} ação={registo.alvo.acao.value} "
            f"alvo={mascarar(registo.alvo.identificador)} versão={registo.alvo.versao}"
        )
