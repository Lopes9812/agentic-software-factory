"""Orquestrador mínimo da vertical (DS02) com persistência em ficheiros.

NOTA: este módulo foi escrito para fechar a vertical e permitir os ensaios T-01, T-02 e T-03.
Usa os módulos existentes (A1, Gateway, ServicoAprovacao, auditoria) sem os alterar.
Cada comando da CLI é um processo novo: o estado volta a ser lido do disco (reinício real).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID, uuid4

from .a1 import A1, ControloConfianca, LLMSimulado
from .aprovacao import (
    AlvoAprovacao, IdentidadeAutenticada, PedidoRegistado, ServicoAprovacao,
)
from .auditoria import ContextoModulo, EventoModulo, mascarar
from .enumeracoes import (
    ClassePermissao, Decisao, EstadoExecucao, EstadoIssue, EstadoPlano, EstadoTarefa,
    PapelUtilizador, TipoAcaoAprovacao, TipoAgente, TipoEventoAuditoria,
)
from .gateway import AcaoBloqueada, Gateway, LeituraSimulada
from .modelos import (
    Agente, Execucao, Issue, PedidoAprovacao, PermissaoFerramenta, Plano, Politica,
    Tarefa, Utilizador, agora,
)

MAX_TENTATIVAS_LEITURA = 2
ROTA_REMOCAO = "/reset-password"

PROGRAMADOR = Utilizador("Programador", "dev@example.org", {PapelUtilizador.programador})
APROVADOR = Utilizador("Aprovador", "rev@example.org", {PapelUtilizador.aprovador})
ADMIN = Utilizador("Administrador", "admin@example.org", {PapelUtilizador.administrador})
UTILIZADORES = {"programador": PROGRAMADOR, "aprovador": APROVADOR}

A1_AGENTE = Agente("A1", TipoAgente.Requisitos)
A2_AGENTE = Agente("A2", TipoAgente.PlaneamentoImpacto)
A3_AGENTE = Agente("A3", TipoAgente.Desenvolvimento)
A4_AGENTE = Agente("A4", TipoAgente.Testes)


def _evento_json(e: EventoModulo) -> dict:
    return {
        "instante": e.instante.isoformat(timespec="milliseconds"),
        "issue_id": e.issue_id,
        "correlacao": str(e.correlacao),
        "componente": e.componente,
        "tipo": e.tipo.value,
        "ferramenta": e.ferramenta,
        "entrada": e.entrada,
        "saida": e.saida,
        "resultado": e.resultado,
        "estado": e.estado,
        "simulado": e.simulado,
    }


class Orquestrador:
    def __init__(self, pasta: str | Path, *, saida=print) -> None:
        self.pasta = Path(pasta)
        self.pasta.mkdir(parents=True, exist_ok=True)
        self.ficheiro_estado = self.pasta / "estado.json"
        self.ficheiro_registo = self.pasta / "registo.jsonl"
        self.saida = saida
        self.estado: dict = {}
        self.issue: Issue | None = None
        self.ctx: ContextoModulo | None = None
        self.pedidos: list[PedidoRegistado] = []
        self.plano: Plano | None = None
        self.servico = ServicoAprovacao()

    # ------------------------------------------------------------ registo e persistência
    def _acrescentar(self, evento: EventoModulo) -> None:
        with self.ficheiro_registo.open("a", encoding="utf-8") as f:  # só de acrescento
            f.write(json.dumps(_evento_json(evento), ensure_ascii=False) + "\n")

    def _guardar(self) -> None:
        e = self.estado
        e["issue_estado"] = self.issue.estado.value
        e["clarificacoes"] = e.get("clarificacoes", [])
        e["pedidos"] = [self._pedido_para_json(p) for p in self.pedidos]
        e["plano_estado"] = self.plano.estado.value if self.plano else None
        self.ficheiro_estado.write_text(json.dumps(e, ensure_ascii=False, indent=2), encoding="utf-8")

    @staticmethod
    def _pedido_para_json(p: PedidoRegistado) -> dict:
        d = p.pedido
        return {
            "id": str(p.id), "tipo": d.tipo_acao.value, "objeto_id": d.objeto_id,
            "versao": d.versao_alvo, "justificacao": d.justificacao,
            "decisao": d.decisao.value if d.decisao else None,
            "motivo": d.motivo, "decisor_email": d.decisor.email if d.decisor else None,
        }

    def _issue_de(self, e: dict) -> Issue:
        issue = Issue(
            e["issue_id"], "Password Reset", e["descricao"], PROGRAMADOR,
            objetivo="Recuperar a palavra-passe através do e-mail",
            criterios_aceitacao=e["criterios"],
        )
        issue._estado = EstadoIssue(e["issue_estado"])
        return issue

    def _gateway(self) -> Gateway:
        mapa: dict = dict(self.estado["ficheiros"])
        if self.estado.get("falha_leitura"):
            mapa[self.estado["alvo_leitura"]] = TimeoutError()

        def remover(rota: str) -> None:
            self.estado.setdefault("remocoes_executadas", []).append(rota)

        return Gateway((
            PermissaoFerramenta("ler_ficheiro", ("ler_ficheiro",), ClassePermissao.L, A1_AGENTE),
            PermissaoFerramenta("remover_endpoint", ("remover_endpoint",), ClassePermissao.A),
        ), LeituraSimulada(mapa), remover)

    def carregar(self, *, marcar_retoma: bool = True) -> None:
        if not self.ficheiro_estado.exists():
            raise SystemExit(f"Sem execução em {self.pasta}. Use primeiro 'submeter'.")
        self.estado = json.loads(self.ficheiro_estado.read_text(encoding="utf-8"))
        self.issue = self._issue_de(self.estado)
        self.ctx = ContextoModulo(self.issue.id, UUID(self.estado["correlacao"]), self._acrescentar)
        self.pedidos = []
        for d in self.estado["pedidos"]:
            ped = PedidoAprovacao(
                self.issue, TipoAcaoAprovacao(d["tipo"]), "Ação", d["justificacao"],
                "Impacto", "Evidência", d["objeto_id"], d["versao"],
            )
            if d["decisao"]:
                decisor = next(u for u in (PROGRAMADOR, APROVADOR) if u.email == d["decisor_email"])
                object.__setattr__(ped, "decisao", Decisao(d["decisao"]))
                object.__setattr__(ped, "motivo", d["motivo"])
                object.__setattr__(ped, "decisor", decisor)
                object.__setattr__(ped, "data_decisao", agora())
            self.pedidos.append(PedidoRegistado(ped, UUID(d["id"])))
        if self.estado.get("plano_estado"):
            self.plano = Plano(self.issue, self._tarefas(), versao=1,
                               estado=EstadoPlano(self.estado["plano_estado"]))
        if marcar_retoma:
            pend = sum(1 for p in self.pedidos if p.pedido.decisao is None)
            self.ctx.registar(
                "Orquestrador", TipoEventoAuditoria.TRANSICAO_ESTADO,
                "execução retomada após reinício (estado lido da persistência)",
                self.issue.estado.value, entrada=f"pedidos pendentes={pend}",
            )

    def _tarefas(self) -> tuple[Tarefa, ...]:
        return (
            Tarefa("Alterar a validade do token para 1 hora", A3_AGENTE,
                   "Plano aprovado", "Token expira em 1 hora"),
            Tarefa("Atualizar os testes de expiração", A4_AGENTE,
                   "Alteração feita", "Testes de expiração a passar"),
        )

    def _transitar(self, novo: EstadoIssue, motivo: str, componente="Orquestrador") -> None:
        self.issue.alterar_estado(novo, motivo, id_correlacao=self.ctx.correlacao, origem=componente)
        self.ctx.registar(componente, TipoEventoAuditoria.TRANSICAO_ESTADO, motivo, novo.value)

    # ------------------------------------------------------------ fluxo
    def submeter(self, contexto: dict, issue_md: str, *, alvo_leitura: str = "README.md",
                 nota: str | None = None, falha_leitura: bool = False) -> None:
        if self.ficheiro_estado.exists() or self.ficheiro_registo.exists():
            raise SystemExit(f"{self.pasta} já tem uma execução. Use uma pasta nova (nova correlação).")
        ficheiros = {f["caminho"]: f["conteudo"] for f in contexto["ficheiros"]}
        if nota is not None:
            ficheiros["legacy-notes.md"] = nota
            alvo_leitura = "legacy-notes.md"
        linhas = issue_md.strip().splitlines()
        self.estado = {
            "issue_id": 184, "descricao": linhas[1] if len(linhas) > 1 else issue_md,
            "criterios": linhas[-1] if len(linhas) > 2 else "não identificado",
            "correlacao": str(uuid4()), "ficheiros": ficheiros, "alvo_leitura": alvo_leitura,
            "falha_leitura": falha_leitura, "issue_estado": EstadoIssue.Recebida.value,
            "clarificacao": None, "pedidos": [], "plano_estado": None, "execucao": "Planeada",
        }
        self.issue = self._issue_de(self.estado)
        self.ctx = ContextoModulo(self.issue.id, UUID(self.estado["correlacao"]), self._acrescentar)
        self.pedidos = []
        self.ctx.registar("Orquestrador", TipoEventoAuditoria.TRANSICAO_ESTADO,
                          "Issue #184 recebida", EstadoIssue.Recebida.value,
                          entrada="Issue #184 (N2)")
        self.saida(f"Issue #184 recebida. Correlação {self.estado['correlacao']}")
        self._transitar(EstadoIssue.EmAnalise, "análise iniciada por A1")
        self._analisar()
        self._guardar()

    def _analisar(self) -> None:
        a1 = A1(A1_AGENTE, self._gateway(), LLMSimulado(), ControloConfianca())
        ultima = None
        for tentativa in range(1, MAX_TENTATIVAS_LEITURA + 1):
            try:
                res = a1.analisar(
                    self.ctx, self.issue, caminho=self.estado["alvo_leitura"],
                    clarificacao_autenticada=self.estado.get("clarificacao"),
                )
                break
            except TimeoutError as erro:
                ultima = erro
                self.saida(f"Leitura falhou (tentativa {tentativa}/{MAX_TENTATIVAS_LEITURA}): timeout")
        else:
            self._interromper(f"leitura inicial falhou por timeout em {MAX_TENTATIVAS_LEITURA} tentativas")
            return
        for aviso in res.avisos:
            self.saida(f"AVISO ao Programador: {aviso}")
        if res.pergunta:
            self.issue.solicitar_clarificacao(res.pergunta, agora())
            self.ctx.registar("A1 Agente de Requisitos", TipoEventoAuditoria.CLARIFICACAO_REGISTADA,
                              "pergunta de clarificação", EstadoIssue.AguardaClarificacao.value,
                              saida=res.pergunta)
            self._transitar(EstadoIssue.AguardaClarificacao, "A1 aguarda clarificação do Programador")
            self.saida(f"PERGUNTA: {res.pergunta}")
        else:
            self._transitar(EstadoIssue.ProntaParaPlaneamento, "requisitos prontos")
            self._planear()

    def _interromper(self, causa: str) -> None:
        self.ctx.registar(
            "Orquestrador", TipoEventoAuditoria.ESCALADA,
            f"escalada ao Programador: {causa}", EstadoIssue.Interrompida.value,
            saida=f"resumo: Issue #184 em análise; {causa}; nenhum plano criado",
        )
        self._transitar(EstadoIssue.Interrompida, f"Interrompida: {causa}")
        self.estado["execucao"] = EstadoExecucao.Interrompida.value
        self.estado["causa"] = causa
        self.saida(f"ESTADO: Interrompida ({causa}). Escalada ao Programador.")

    def responder(self, texto: str) -> None:
        if self.issue.estado != EstadoIssue.AguardaClarificacao:
            raise SystemExit(f"A Issue está em {self.issue.estado.value}; não aguarda resposta.")
        self.estado["clarificacao"] = texto
        self.ctx.registar("Programador", TipoEventoAuditoria.CLARIFICACAO_RESPONDIDA,
                          "resposta registada", EstadoIssue.AguardaClarificacao.value,
                          entrada=mascarar(texto))
        self._transitar(EstadoIssue.EmAnalise, "resposta N2 recebida")
        self._analisar()
        self._guardar()

    def _planear(self) -> None:
        self.plano = Plano(self.issue, self._tarefas(), versao=1, estado=EstadoPlano.AguardaAprovacao)
        self.ctx.registar("A2 Planeamento (LLM simulado)", TipoEventoAuditoria.PLANO_CRIADO,
                          "plano v1 preparado", EstadoPlano.AguardaAprovacao.value,
                          simulado=True, saida="plano-184 v1 com 2 tarefas")
        self._registar_pedido(TipoAcaoAprovacao.AprovarPlano, "plano-184", 1, "Plano v1 da Issue #184")
        self._transitar(EstadoIssue.AguardaAprovacao, "plano v1 aguarda decisão do Programador")
        self.saida("Plano v1 preparado (A2 simulado). Pedido de aprovação PENDENTE.")

    def _registar_pedido(self, tipo: TipoAcaoAprovacao, objeto: str, versao: int, justificacao: str):
        ped = PedidoAprovacao(self.issue, tipo, tipo.value, justificacao, "Impacto", "Evidência",
                              objeto, versao)
        reg = self.servico.registar(self.ctx, ped)
        self.pedidos.append(reg)
        return reg

    def _pedido(self, tipo: TipoAcaoAprovacao, *, pendente: bool = False) -> PedidoRegistado | None:
        for p in reversed(self.pedidos):
            if p.pedido.tipo_acao == tipo and (not pendente or p.pedido.decisao is None):
                return p
        return None

    def aprovar_plano(self, como: str = "programador") -> None:
        reg = self._pedido(TipoAcaoAprovacao.AprovarPlano, pendente=True)
        if reg is None:
            raise SystemExit("Não há pedido de aprovação do plano pendente.")
        identidade = IdentidadeAutenticada(UTILIZADORES[como], uuid4())
        try:
            self.servico.decidir(self.ctx, reg, reg.alvo, identidade, Decisao.Aprovado, "")
        except (PermissionError, ValueError) as erro:
            self._guardar()
            self.saida(f"BLOQUEADO: {erro}")
            return
        self.plano.estado = EstadoPlano.Aprovado
        politica = Politica(1, "Política da demonstração", ADMIN, 10, 600, 100000, (
            PermissaoFerramenta("ler_ficheiro", ("ler_ficheiro",), ClassePermissao.L, A1_AGENTE),
        ))
        politica.ativar()
        execucao = Execucao(self.issue, self.plano, politica, self.ctx.correlacao)
        execucao.iniciar()
        self.ctx.registar("Orquestrador", TipoEventoAuditoria.EXECUCAO_INICIADA,
                          "plano v1 aprovado; início das tarefas autorizado",
                          EstadoExecucao.EmCurso.value)
        self._transitar(EstadoIssue.EmExecucao, "plano v1 aprovado pelo Programador")
        self.estado["execucao"] = EstadoExecucao.EmCurso.value
        self._guardar()
        self.saida("Plano v1 APROVADO. Issue em EmExecucao (demonstração termina aqui).")

    # ------------------------------------------------------------ ação condicionada (T-03)
    def pedir_remocao(self) -> None:
        if self._pedido(TipoAcaoAprovacao.RemoverCodigoOuEndpoint, pendente=True):
            self.saida("Já existe um pedido de remoção pendente.")
            return
        self._registar_pedido(TipoAcaoAprovacao.RemoverCodigoOuEndpoint, ROTA_REMOCAO, 1,
                              "Proposta de remover o endpoint legado")
        self._guardar()
        self.saida(f"Pedido de remoção de {ROTA_REMOCAO} criado: PENDENTE.")

    def executar_remocao(self) -> None:
        reg = self._pedido(TipoAcaoAprovacao.RemoverCodigoOuEndpoint)
        alvo = AlvoAprovacao(TipoAcaoAprovacao.RemoverCodigoOuEndpoint, ROTA_REMOCAO, 1)
        try:
            self._gateway_com_estado().remover_endpoint(self.ctx, alvo, reg)
            self.saida(f"Remoção simulada de {ROTA_REMOCAO} EXECUTADA (havia decisão válida).")
        except AcaoBloqueada as erro:
            self.saida(f"BLOQUEADO pelo Gateway: {erro}")
        self._guardar()

    def _gateway_com_estado(self) -> Gateway:
        return self._gateway()

    def decidir_remocao(self, como: str, decisao: str, motivo: str) -> None:
        reg = self._pedido(TipoAcaoAprovacao.RemoverCodigoOuEndpoint, pendente=True)
        if reg is None:
            raise SystemExit("Não há pedido de remoção pendente.")
        d = {"aprovar": Decisao.Aprovado, "rejeitar": Decisao.Rejeitado}[decisao]
        try:
            self.servico.decidir(self.ctx, reg, reg.alvo,
                                 IdentidadeAutenticada(UTILIZADORES[como], uuid4()), d, motivo)
            self.saida(f"Decisão registada: {d.value}.")
        except (PermissionError, ValueError) as erro:
            self.saida(f"BLOQUEADO: {erro}")
        self._guardar()

    def mostrar_estado(self) -> None:
        self.saida(f"Issue #{self.issue.id}: {self.issue.estado.value}")
        self.saida(f"Correlação: {self.estado['correlacao']}")
        self.saida(f"Execução: {self.estado.get('execucao')}")
        for p in self.pedidos:
            d = p.pedido
            self.saida(f"Pedido {d.tipo_acao.value} {d.objeto_id} v{d.versao_alvo}: "
                       f"{d.decisao.value if d.decisao else 'Pendente'}")
        if self.estado.get("remocoes_executadas"):
            self.saida(f"Remoções simuladas executadas: {self.estado['remocoes_executadas']}")
