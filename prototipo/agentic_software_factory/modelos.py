"""Entidades e regras locais de integridade da secção 5.1 do relatório."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import UUID, uuid4

from .enumeracoes import (
    CategoriaAfetado,
    ClassePermissao,
    Decisao,
    EstadoChangeSet,
    EstadoClarificacao,
    EstadoExecucao,
    EstadoIssue,
    EstadoPlano,
    EstadoTarefa,
    EstadoValidacao,
    NivelConfianca,
    PapelUtilizador,
    ResultadoTeste,
    TipoAcaoAprovacao,
    TipoAgente,
    TipoAlteracao,
    TipoEventoAuditoria,
)


def agora() -> datetime:
    return datetime.now(timezone.utc)


def exigir_texto(texto: str, campo: str) -> None:
    if not isinstance(texto, str) or not texto.strip():
        raise ValueError(f"{campo} é obrigatório")


@dataclass(frozen=True)
class Utilizador:
    nome: str
    email: str
    papeis: frozenset[PapelUtilizador]

    def __post_init__(self) -> None:
        object.__setattr__(self, "papeis", frozenset(self.papeis))

    def tem_papel(self, papel: PapelUtilizador) -> bool:
        return papel in self.papeis


@dataclass(frozen=True)
class Agente:
    nome: str
    tipo: TipoAgente


@dataclass(frozen=True)
class EventoAuditoria:
    tipo: TipoEventoAuditoria
    origem: str
    id_correlacao: UUID
    objeto_tipo: str
    objeto_id: str
    ferramenta: str = ""
    entrada: str = ""
    saida: str = ""
    resultado: str = ""
    detalhes: str = ""
    data_hora: datetime = field(default_factory=agora)


@dataclass
class PedidoClarificacao:
    pergunta: str
    prazo_resposta: datetime
    data_criacao: datetime = field(default_factory=agora)
    estado: EstadoClarificacao = field(default=EstadoClarificacao.Pendente, init=False)
    resposta: str | None = field(default=None, init=False)
    data_resposta: datetime | None = field(default=None, init=False)

    def responder(self, texto: str) -> None:
        exigir_texto(texto, "Resposta")
        if self.estado != EstadoClarificacao.Pendente:
            raise ValueError("O pedido já foi encerrado")
        self.resposta = texto
        self.data_resposta = agora()
        self.estado = EstadoClarificacao.Respondido

    def encerrar_sem_resposta(self) -> None:
        if self.estado != EstadoClarificacao.Pendente:
            raise ValueError("O pedido já foi encerrado")
        self.estado = EstadoClarificacao.EncerradoSemResposta


# DE01. A aplicação valida ainda as guardas específicas da operação.
S = EstadoIssue
TRANSICOES = {
    S.Recebida: (S.EmAnalise, S.Interrompida),
    S.EmAnalise: (S.AguardaClarificacao, S.ProntaParaPlaneamento, S.Interrompida),
    S.AguardaClarificacao: (S.EmAnalise, S.Interrompida),
    S.ProntaParaPlaneamento: (S.AguardaAprovacao, S.Interrompida),
    S.AguardaAprovacao: (S.ProntaParaPlaneamento, S.EmExecucao, S.Rejeitada, S.Interrompida),
    S.EmExecucao: (S.ProntaParaPlaneamento, S.EmRevisao, S.AguardaAprovacao, S.Interrompida),
    S.EmRevisao: (S.ProntaParaPlaneamento, S.AguardaAprovacao, S.Sucesso, S.Interrompida),
    S.Interrompida: (S.Cancelada, S.Falha, S.ResultadoParcial),
}


@dataclass
class Issue:
    id: int
    titulo: str
    descricao: str
    autor: Utilizador
    data_criacao: datetime = field(default_factory=agora)
    prioridade: str = "não identificado"
    objetivo: str = "não identificado"
    contexto: str = "não identificado"
    restricoes: str = "não identificado"
    criterios_aceitacao: str = "não identificado"
    pressupostos: list[str] = field(default_factory=list)
    clarificacoes: list[PedidoClarificacao] = field(default_factory=list)
    _estado: EstadoIssue = field(default=EstadoIssue.Recebida, init=False, repr=False)

    @property
    def estado(self) -> EstadoIssue:
        return self._estado

    def alterar_estado(
        self, novo: EstadoIssue, motivo: str, *, id_correlacao: UUID, origem: str
    ) -> EventoAuditoria:
        exigir_texto(motivo, "Motivo")
        exigir_texto(origem, "Origem")
        if not isinstance(novo, EstadoIssue) or novo not in TRANSICOES.get(self._estado, ()):
            raise ValueError("Transição de Issue não permitida")
        evento = EventoAuditoria(
            TipoEventoAuditoria.TRANSICAO_ESTADO,
            origem,
            id_correlacao,
            "Issue",
            str(self.id),
            entrada=self._estado.value,
            saida=novo.value,
            detalhes=motivo,
        )
        self._estado = novo
        return evento

    def solicitar_clarificacao(
        self, pergunta: str, prazo_resposta: datetime
    ) -> PedidoClarificacao:
        exigir_texto(pergunta, "Pergunta")
        pedido = PedidoClarificacao(pergunta, prazo_resposta)
        self.clarificacoes.append(pedido)
        return pedido

    def registar_pressuposto(self, texto: str) -> None:
        exigir_texto(texto, "Pressuposto")
        self.pressupostos.append(texto)


@dataclass
class Requisito:
    issue: Issue
    descricao: str
    origem: str
    excerto_origem: str
    nivel_confianca: NivelConfianca
    criterios_aceitacao: str
    estado_validacao: EstadoValidacao = field(default=EstadoValidacao.Pendente, init=False)
    decisor: Utilizador | None = field(default=None, init=False)
    motivo_rejeicao: str = field(default="", init=False)

    @property
    def obrigatorio(self) -> bool:
        return self.estado_validacao != EstadoValidacao.Rejeitado and (
            self.nivel_confianca in (NivelConfianca.N1, NivelConfianca.N2)
            or self.estado_validacao == EstadoValidacao.Validado
        )

    def validar(self, decisor: Utilizador) -> None:
        if not isinstance(decisor, Utilizador):
            raise TypeError("A validação requer um utilizador")
        if decisor != self.issue.autor or not decisor.tem_papel(PapelUtilizador.programador):
            raise PermissionError("Só o autor pode validar requisitos")
        if self.estado_validacao != EstadoValidacao.Pendente:
            raise ValueError("A revisão já foi decidida")
        exigir_texto(self.criterios_aceitacao, "Critério de aceitação")
        exigir_texto(self.excerto_origem, "Excerto de origem")
        self.decisor = decisor
        self.motivo_rejeicao = ""
        self.estado_validacao = EstadoValidacao.Validado

    def rejeitar(self, motivo: str) -> None:
        exigir_texto(motivo, "Motivo")
        if self.estado_validacao != EstadoValidacao.Pendente:
            raise ValueError("A revisão já foi decidida")
        self.decisor = None
        self.motivo_rejeicao = motivo
        self.estado_validacao = EstadoValidacao.Rejeitado


@dataclass(eq=False)
class Tarefa:
    descricao: str
    responsavel: Agente
    pre_condicoes: str
    criterio_conclusao: str
    requisitos: tuple[Requisito, ...] = ()
    depende_de: tuple[Tarefa, ...] = ()
    estado: EstadoTarefa = EstadoTarefa.Pendente

    def atualizar_estado(self, novo: EstadoTarefa) -> None:
        self.estado = novo


def validar_dependencias(ligacoes):
    """O mesmo teste de grafo serve para tarefas do domínio e para IDs na CLI."""
    pendentes = set(ligacoes)
    if not pendentes:
        raise ValueError("Plano sem tarefas")
    if any(set(deps) - pendentes for deps in ligacoes.values()):
        raise ValueError("Dependência exterior à versão")
    while pendentes:
        prontas = {t for t in pendentes if not pendentes.intersection(ligacoes[t])}
        if not prontas:
            raise ValueError("Dependência circular")
        pendentes -= prontas


@dataclass
class Plano:
    issue: Issue
    tarefas: tuple[Tarefa, ...]
    versao: int = 1
    estado: EstadoPlano = EstadoPlano.Rascunho
    riscos: str = ""
    pressupostos: str = ""
    versao_anterior: Plano | None = None
    motivo_replaneamento: str = ""
    data_criacao: datetime = field(default_factory=agora)

    def __post_init__(self) -> None:
        if self.versao < 1 or not self.tarefas:
            raise ValueError("O plano requer versão positiva e pelo menos uma tarefa")
        self.tarefas = tuple(self.tarefas)
        if len(set(self.tarefas)) != len(self.tarefas):
            raise ValueError("Tarefa repetida")
        for tarefa in self.tarefas:
            if not tarefa.requisitos or any(r.issue is not self.issue or not r.obrigatorio
                                            for r in tarefa.requisitos):
                raise ValueError("Tarefa sem requisitos válidos da mesma Issue")
        validar_dependencias({t: t.depende_de for t in self.tarefas})

    def criar_nova_versao(self, motivo: str, tarefas: tuple[Tarefa, ...]) -> Plano:
        exigir_texto(motivo, "Motivo do replaneamento")
        if self.estado == EstadoPlano.Substituido:
            raise ValueError("O plano já foi substituído")
        if any(tarefa in self.tarefas for tarefa in tarefas):
            raise ValueError("A nova versão requer tarefas próprias")
        novo = Plano(
            issue=self.issue,
            tarefas=tarefas,
            versao=self.versao + 1,
            riscos=self.riscos,
            pressupostos=self.pressupostos,
            versao_anterior=self,
            motivo_replaneamento=motivo,
        )
        self.estado = EstadoPlano.Substituido
        return novo


@dataclass(frozen=True)
class PermissaoFerramenta:
    ferramenta: str
    operacoes_autorizadas: tuple[str, ...]
    classe_permissao: ClassePermissao
    agente: Agente | None = None
    ativa: bool = True

    def __post_init__(self) -> None:
        object.__setattr__(self, "operacoes_autorizadas", tuple(self.operacoes_autorizadas))
        if not self.operacoes_autorizadas or any(not op.strip() for op in self.operacoes_autorizadas):
            raise ValueError("A permissão exige pelo menos uma operação identificada")
        if self.agente is not None and self.classe_permissao == ClassePermissao.A:
            raise ValueError("Uma permissão de alto impacto não pode ser atribuída a um agente")

    def autoriza(self, operacao: str) -> bool:
        """Verifica a entrada da matriz. A aprovação cabe ao gateway."""
        return self.ativa and operacao in self.operacoes_autorizadas


@dataclass
class Politica:
    versao: int
    descricao: str
    autor: Utilizador
    limite_iteracoes: int
    limite_tempo: int
    limite_consumo: int
    permissoes: tuple[PermissaoFerramenta, ...]
    data_criacao: datetime = field(default_factory=agora)
    ativa: bool = field(default=False, init=False)

    def __post_init__(self) -> None:
        if not self.autor.tem_papel(PapelUtilizador.administrador):
            raise PermissionError("A política requer um autor administrador")
        if min(self.versao, self.limite_iteracoes, self.limite_tempo, self.limite_consumo) < 1:
            raise ValueError("A versão e os limites da política devem ser positivos")
        if not self.permissoes:
            raise ValueError("A política requer pelo menos uma permissão")
        self.permissoes = tuple(self.permissoes)

    def ativar(self) -> None:
        self.ativa = True


@dataclass
class Execucao:
    issue: Issue
    plano: Plano
    politica: Politica
    id_correlacao: UUID = field(default_factory=uuid4)
    data_inicio: datetime | None = field(default=None, init=False)
    data_fim: datetime | None = field(default=None, init=False)
    estado: EstadoExecucao = field(default=EstadoExecucao.Planeada, init=False)
    causa: str = field(default="", init=False)
    iteracoes: int = field(default=0, init=False)
    _limites: tuple[int, int, int] = field(init=False, repr=False)

    def iniciar(self) -> None:
        if self.estado != EstadoExecucao.Planeada:
            raise ValueError("A execução já foi iniciada")
        if self.plano.issue is not self.issue or self.plano.estado != EstadoPlano.Aprovado:
            raise ValueError("A execução requer um plano aprovado para a mesma Issue")
        if not self.politica.ativa:
            raise ValueError("A política da execução não está ativa")
        self._limites = (
            self.politica.limite_iteracoes,
            self.politica.limite_tempo,
            self.politica.limite_consumo,
        )
        self.data_inicio = agora()
        self.estado = EstadoExecucao.EmCurso

    def registar_iteracao(self, *, tempo_decorrido: float, consumo_total: int) -> None:
        """Regista uma iteração com tempo em segundos e consumo acumulado."""
        if self.estado != EstadoExecucao.EmCurso:
            raise ValueError("A execução tem de estar em curso")
        if tempo_decorrido < 0 or consumo_total < 0:
            raise ValueError("O tempo e o consumo não podem ser negativos")
        self.iteracoes += 1
        for nome, valor, limite in zip(
            ("iterações", "tempo", "consumo"),
            (self.iteracoes, tempo_decorrido, consumo_total),
            self._limites,
        ):
            if valor >= limite:
                self.interromper(f"Limite de {nome} atingido")
                break

    def terminar(self, estado: EstadoExecucao, causa: str) -> None:
        if self.estado != EstadoExecucao.EmCurso:
            raise ValueError("A execução tem de estar em curso")
        if estado not in (
            EstadoExecucao.Interrompida, EstadoExecucao.Sucesso,
            EstadoExecucao.ResultadoParcial, EstadoExecucao.Falha, EstadoExecucao.Cancelada,
        ):
            raise ValueError("A execução só pode terminar num estado final")
        exigir_texto(causa, "Causa")
        self.estado = estado
        self.causa = causa
        self.data_fim = agora()

    def interromper(self, causa: str) -> None:
        self.terminar(EstadoExecucao.Interrompida, causa)


@dataclass
class Alteracao:
    ficheiro: str
    tipo: TipoAlteracao
    descricao: str
    tarefa: Tarefa | None = None
    fora_do_ambito: bool = False
    justificacao_excecao: str = ""

    @property
    def injustificada(self) -> bool:
        return self.tarefa is None or not self.tarefa.requisitos


@dataclass
class ChangeSet:
    issue: Issue
    ramo: str
    autor: Agente
    revisor: Agente
    alteracoes: tuple[Alteracao, ...]
    versao: int = 1
    versao_anterior: ChangeSet | None = None
    data_criacao: datetime = field(default_factory=agora)
    estado: EstadoChangeSet = field(default=EstadoChangeSet.Proposto, init=False)
    parecer: Decisao | None = field(default=None, init=False)
    justificacao_parecer: str = field(default="", init=False)

    def __post_init__(self) -> None:
        self._verificar_papeis()
        if not self.ramo.strip() or self.ramo in {"main", "refs/heads/main"}:
            raise ValueError("A proposta requer um ramo isolado de main")
        if self.versao < 1 or not self.alteracoes:
            raise ValueError("O ChangeSet requer versão positiva e pelo menos uma alteração")
        self.alteracoes = tuple(self.alteracoes)

    def _verificar_papeis(self) -> None:
        if (self.autor.nome == self.revisor.nome or self.autor.tipo != TipoAgente.Desenvolvimento
                or self.revisor.tipo != TipoAgente.RevisaoSeguranca):
            raise ValueError("A produção e a revisão exigem agentes e papéis distintos")

    def submeter_revisao(self) -> None:
        self._verificar_papeis()
        if self.estado != EstadoChangeSet.Proposto:
            raise ValueError("Só uma proposta pode ser submetida para revisão")
        self.estado = EstadoChangeSet.EmRevisao

    def registar_parecer(self, resultado: Decisao, justificacao: str) -> None:
        self._verificar_papeis()
        if self.estado != EstadoChangeSet.EmRevisao:
            raise ValueError("É necessária revisão em curso por outro agente")
        exigir_texto(justificacao, "Justificação")
        if not isinstance(resultado, Decisao):
            raise ValueError("Parecer inválido")
        if resultado == Decisao.Aprovado and any(
            a.injustificada or a.fora_do_ambito
            or any(r.issue is not self.issue or not r.obrigatorio for r in a.tarefa.requisitos)
            for a in self.alteracoes
        ):
            raise ValueError("A proposta contém alterações sem justificação ou fora do âmbito")
        estado = {
            Decisao.Aprovado: EstadoChangeSet.Aprovado,
            Decisao.Rejeitado: EstadoChangeSet.Rejeitado,
            Decisao.CorrecaoSolicitada: EstadoChangeSet.CorrecaoPedida,
        }[resultado]
        self.parecer = resultado
        self.justificacao_parecer = justificacao
        self.estado = estado


@dataclass
class Teste:
    requisitos: tuple[Requisito, ...]
    alteracoes: tuple[Alteracao, ...] = ()
    id: UUID = field(default_factory=uuid4)
    resultado: ResultadoTeste | None = field(default=None, init=False)
    data_execucao: datetime | None = field(default=None, init=False)
    evidencia: str = field(default="", init=False)
    simulado: bool | None = field(default=None, init=False)
    analise: str | None = None

    def registar_resultado(
        self, resultado: ResultadoTeste, evidencia: str, *, simulado: bool
    ) -> None:
        exigir_texto(evidencia, "Evidência")
        self.resultado = resultado
        self.data_execucao = agora()
        self.evidencia = evidencia
        self.simulado = simulado

    @property
    def passou(self) -> bool:
        return self.resultado == ResultadoTeste.Passou


@dataclass
class ComponenteAfetado:
    issue: Issue
    nome_componente: str
    categoria: CategoriaAfetado
    descricao_impacto: str
    fonte: str
    confirmado: bool = False


@dataclass(frozen=True, eq=False)
class PedidoAprovacao:
    issue: Issue
    tipo_acao: TipoAcaoAprovacao
    acao: str
    justificacao: str
    impacto: str
    evidencias: str
    objeto_id: str
    versao_alvo: int
    data_pedido: datetime = field(default_factory=agora)
    decisao: Decisao | None = field(default=None, init=False)
    motivo: str = field(default="", init=False)
    decisor: Utilizador | None = field(default=None, init=False)
    data_decisao: datetime | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        exigir_texto(self.objeto_id, "Identificador do alvo")
        if type(self.versao_alvo) is not int or self.versao_alvo < 1:
            raise ValueError("A versão do alvo deve ser positiva")

    def decidir(self, decisao: Decisao, motivo: str, decisor: Utilizador) -> None:
        if (not isinstance(self.tipo_acao, TipoAcaoAprovacao)
                or self.tipo_acao == TipoAcaoAprovacao.AcaoNaoClassificada):
            raise PermissionError("Classificar a ação antes da decisão")
        if not isinstance(decisor, Utilizador):
            raise PermissionError("A decisão requer um utilizador autenticado")
        if self.tipo_acao in (TipoAcaoAprovacao.AprovarPlano, TipoAcaoAprovacao.ValidarRequisito):
            if not decisor.tem_papel(PapelUtilizador.programador) or decisor.email != self.issue.autor.email:
                raise PermissionError("Esta decisão requer o Programador autor da Issue")
        elif not decisor.tem_papel(PapelUtilizador.aprovador):
            raise PermissionError("A decisão requer um utilizador com papel de aprovador")
        if self.decisao is not None:
            raise ValueError("O pedido já tem uma decisão")
        if not isinstance(decisao, Decisao):
            raise ValueError("Decisão inválida")
        if decisao != Decisao.Aprovado:
            exigir_texto(motivo, "Motivo")
        object.__setattr__(self, "motivo", motivo)
        object.__setattr__(self, "decisor", decisor)
        object.__setattr__(self, "data_decisao", agora())
        object.__setattr__(self, "decisao", decisao)

    def aprova(self, tipo_acao: TipoAcaoAprovacao, objeto_id: str, versao: int) -> bool:
        return (
            self.decisao == Decisao.Aprovado
            and self.tipo_acao == tipo_acao
            and self.objeto_id == objeto_id
            and self.versao_alvo == versao
        )
