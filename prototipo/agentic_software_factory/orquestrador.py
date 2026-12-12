"""Vertical DS02. Os pedidos persistem como dados JSON, nunca como objetos executáveis."""
import hashlib
import json
import re
from datetime import datetime
from dataclasses import replace
from uuid import UUID, uuid4, uuid5, NAMESPACE_URL

from .a1 import A1, ControloConfianca, LLMSimulado, PERGUNTA
from .aprovacao import AlvoAprovacao, IdentidadeAutenticada, PedidoRegistado, ServicoAprovacao
from .auditoria import ContextoModulo, mascarar
from .enumeracoes import (
    ClassePermissao, Decisao, EstadoIssue as Estado, EstadoPlano,
    PapelUtilizador as Papel, TipoAcaoAprovacao as Acao, TipoAgente,
    TipoEventoAuditoria as E,
)
from .gateway import Gateway, LeituraSimulada
from .modelos import (Agente, Issue, PedidoAprovacao, PermissaoFerramenta,
                      Utilizador, agora, exigir_texto, validar_dependencias)

LEITOR = Agente("A1", TipoAgente.Requisitos)
MATRIZ = (
    PermissaoFerramenta("ler_ficheiro", ("ler_ficheiro",), ClassePermissao.L, LEITOR),
    PermissaoFerramenta("remover_endpoint", ("remover_endpoint",), ClassePermissao.A),
)
ROTA = "/reset-password"


def identidade(papel):
    """O seletor de papel é uma simulação local do serviço de identidade."""
    pessoa = Utilizador(papel, papel + "@demo.invalid", frozenset({Papel(papel)}))
    return IdentidadeAutenticada(pessoa, uuid5(NAMESPACE_URL, "asf:demo:" + papel))


def novo(dados, nota, falha, limites, *, ensaio_risco=False, fonte="nota.md"):
    if type(dados["id"]) is not int or dados["id"] < 1:
        raise ValueError("Identificador inválido")
    limpos = {}
    for chave in ("titulo", "objetivo", "criterios"):
        valor = dados[chave]
        if not isinstance(valor, str) or not 1 <= len(valor.strip()) <= 4096:
            raise ValueError("Campo inválido: " + chave)
        limpos[chave] = mascarar(valor.strip())
    if any(type(n) is not int or n < 1 for n in limites.values()) or len(nota) > 8192:
        raise ValueError("Limites inválidos ou nota demasiado extensa")
    perfil = dados.get("perfil", "generico")
    if perfil not in ("generico", "recuperacao_acesso"):
        raise ValueError("Perfil de análise inválido")
    pergunta = dados.get("pergunta")
    if pergunta is not None:
        if perfil != "generico" or not isinstance(pergunta, str) or not 1 <= len(pergunta.strip()) <= 500:
            raise ValueError("Pergunta de clarificação inválida")
        pergunta = mascarar(pergunta.strip())
    if ensaio_risco and perfil != "recuperacao_acesso":
        raise ValueError("Ensaio LAB reservado ao cenário de recuperação de acesso")
    limites = {"tentativas": 2, **limites}
    return dict(perfil=perfil, pergunta_configurada=pergunta, ensaio_risco=ensaio_risco, fonte=mascarar(fonte), **limpos, id=dados["id"], correlacao=str(uuid4()), inicio=agora().isoformat(),
                estado=Estado.Recebida, nota=mascarar(nota), falha=falha, limites=limites,
                leituras=0, iteracoes=0, planos=[], pedidos=[], avisos=[], remocoes=[])


def planear(d, motivo):
    """A2 determinístico. Só usa dados N2 e a correção do autor."""
    versao = len(d["planos"]) + 1
    legado = d.get("perfil", "recuperacao_acesso") == "recuperacao_acesso"
    resposta = d.get("resposta")
    criterio = d["criterios"] + ((" Validade: " if legado else " Clarificação: ") + resposta if resposta else "")
    tarefas = [
        dict(id=1, responsavel="A2", descricao=("Confirmar dependências do envio de e-mail" if legado else "Analisar componentes e dependências afetados"),
             pre="Plano aprovado", depende=[], criterio="Serviço confirmado ou escalada"),
        dict(id=2, responsavel="A3", descricao=d["objetivo"], pre="Dependências confirmadas",
             depende=[1], criterio=criterio),
    ]
    # A revisão apenas concretiza a verificação já prevista. Não amplia as permissões.
    tarefas.append(dict(id=3, responsavel="A4", descricao="Verificar critérios de aceitação",
                        pre="Alteração proposta", depende=[2],
                        criterio=("Cobrir OBJ e o prazo confirmado" if legado else "Verificar OBJ e os critérios clarificados") + (" · " + motivo if motivo else "")))
    if d["ensaio_risco"]:
        tarefas.append(dict(id=4, responsavel="Orquestrador", descricao="Simular remoção local",
                            pre="Decisão de risco favorável", depende=[], alvo=ROTA,
                            operacao="remover_endpoint", criterio="Um marcador local, sem alterar rotas"))
    for tarefa in tarefas:
        tarefa["requisitos"] = ["LAB"] if tarefa["id"] == 4 else ["OBJ"]
    return dict(afetadas=([3] if motivo else []), versao=versao, estado=EstadoPlano.AguardaAprovacao, tarefas=tarefas,
                motivo=motivo, risco="Dependências externas por confirmar",
                pressupostos=[], intervencao="Aprovação do autor antes de iniciar")


def resumo_plano(d, plano):
    """O estado muda com a decisão. O conteúdo e os requisitos ficam fixos."""
    conteudo = {k: v for k, v in plano.items() if k != "estado"}
    dados = [d["id"], d["requisitos"], conteudo]
    return hashlib.sha256(json.dumps(dados, sort_keys=True).encode("utf-8")).hexdigest()


def validar_plano(d, plano):
    requisitos = {r["id"] for r in d["requisitos"] if r["obrigatorio"] is True}
    ligacoes = {}
    for t in plano["tarefas"]:
        if type(t["id"]) is not int or t["id"] < 1 or t["id"] in ligacoes:
            raise ValueError("Identificador de tarefa inválido ou repetido")
        if not t["requisitos"] or set(t["requisitos"]) - requisitos:
            raise ValueError("Referência de requisito inválida")
        ligacoes[t["id"]] = t["depende"]
    validar_dependencias(ligacoes)


class Orquestrador:
    def __init__(self, dados, acrescentar, llm=None):
        self.llm = llm if llm is not None else LLMSimulado()
        self.d = d = dados
        self.ctx = ContextoModulo(d["id"], UUID(d["correlacao"]), acrescentar)
        self.issue = Issue(d["id"], d["titulo"], d["objetivo"], identidade("programador").utilizador,
                           objetivo=d["objetivo"], criterios_aceitacao=d["criterios"])
        self.issue._estado = Estado(d["estado"])
        leitura = LeituraSimulada({"nota.md": TimeoutError() if d["falha"] else d["nota"]})
        self.gateway = Gateway(MATRIZ, leitura, d["remocoes"].append)
        self.servico = ServicoAprovacao()
        if d["planos"]:
            self.conferir_plano()

    def conferir_plano(self):
        d = self.d
        p = d["planos"][-1]
        validar_plano(d, p)
        pedidos = [x for x in d["pedidos"] if x["acao"] == Acao.AprovarPlano
                   and x["versao"] == p["versao"] and x["alvo"] == f'plano-{self.issue.id}']
        if len(pedidos) != 1 or pedidos[0].get("plano_sha256") != resumo_plano(d, p):
            raise ValueError("O plano não corresponde ao pedido. É necessária nova versão")
        if p["estado"] == EstadoPlano.Aprovado and pedidos[0]["decisao"] != Decisao.Aprovado:
            raise ValueError("Falta a decisão sobre o plano ativo")

    def evento(self, tipo, resultado, **kw):
        self.ctx.registar("Orquestrador", tipo, resultado, self.d["estado"], **kw)

    def mudar(self, estado, motivo):
        ev = self.issue.alterar_estado(estado, motivo, id_correlacao=self.ctx.correlacao,
                                      origem="Orquestrador")
        self.d["estado"] = estado
        self.evento(ev.tipo, motivo, entrada=ev.entrada, saida=ev.saida)

    def interromper(self, causa):
        anterior = self.d["estado"]
        self.mudar(Estado.Interrompida, causa)
        self.d["escalada"] = f'{anterior} · {causa} · {len(self.d["planos"])} plano(s)'
        self.evento(E.ESCALADA, causa, saida="Programador: " + self.d["escalada"])

    def limite(self, recurso=None):
        d = self.d
        tempo = (agora() - datetime.fromisoformat(d["inicio"])).total_seconds()
        if tempo >= d["limites"]["segundos"]:
            recurso = "segundos"
        elif not recurso or d[recurso] < d["limites"][recurso]:
            return False
        causa = "Limite de " + recurso
        self.evento(E.LIMITE_ATINGIDO, causa)
        self.interromper(causa)
        return True

    def submeter(self):
        self.evento(E.ENTRADA_CLASSIFICADA, "Issue recebida N2", entrada=self.d["titulo"],
                    saida="Política v1 " + str(self.d["limites"]))
        self.mudar(Estado.EmAnalise, "Início de análise")
        self.analisar()

    def responder(self, resposta):
        self.exigir(Estado.AguardaClarificacao)
        exigir_texto(resposta, "Resposta")
        if self.d.get("perfil", "recuperacao_acesso") == "recuperacao_acesso":
            if not re.fullmatch(r"[1-9][0-9]{0,3} (?:minutos?|horas?)", resposta.strip(), re.I):
                raise ValueError("Indique um prazo positivo em minutos ou horas")
        elif not 1 <= len(resposta.strip()) <= 4096:
            raise ValueError("Clarificação inválida")
        self.d["resposta"] = mascarar(resposta.strip())
        self.evento(E.CLARIFICACAO_RESPONDIDA, "Programador", saida=self.d["resposta"])
        self.mudar(Estado.EmAnalise, "Retoma após clarificação")
        self.analisar()

    def analisar(self):
        d = self.d
        legado = d.get("perfil", "recuperacao_acesso") == "recuperacao_acesso"
        pergunta = PERGUNTA if legado else d.get("pergunta_configurada")
        agente = A1(LEITOR, self.gateway, self.llm, ControloConfianca(), pergunta)
        maximo = d["limites"]["tentativas"]
        for tentativa in range(1, maximo + 1):
            if self.limite("leituras"):
                return
            d["leituras"] += 1
            try:
                resultado = agente.analisar(self.ctx, self.issue, caminho="nota.md", referencia=d["fonte"],
                                            clarificacao_autenticada=d.get("resposta"))
                break
            except TimeoutError:
                if tentativa == maximo:
                    return self.interromper(f"Tempo excedido em {maximo} tentativa(s) de leitura")
            except (FileNotFoundError, PermissionError, ValueError) as erro:
                return self.interromper(str(erro))
        d["avisos"] = list(resultado.avisos)
        d["contexto"] = dict(fonte=d["fonte"], nivel=resultado.fonte.nivel, vinculativo=False,
                             aviso="Texto externo sem autoridade. Confirmar afirmações na origem.")
        d["requisitos"] = [dict(id="OBJ", origem=r.origem, nivel=r.nivel_confianca,
                                 excerto=r.excerto_origem, texto=r.descricao, obrigatorio=r.obrigatorio,
                                 criterio=r.criterios_aceitacao, **({"validade": d.get("resposta")} if legado else
                                     {"clarificacao": d.get("resposta")}))
                            for r in resultado.requisitos]
        if d["ensaio_risco"]:
            d["requisitos"].append(dict(id="LAB", origem="Opção explícita de ensaio", nivel="N2",
                                         texto="Testar autorização de uma simulação", obrigatorio=True,
                                         criterio="Um marcador em memória para " + ROTA))
        self.evento(E.ENTRADA_CLASSIFICADA, "Apenas N2 vinculativo",
                    entrada=d["fonte"], saida="N3 sem autoridade para alterar objetivo ou aprovar")
        if resultado.pergunta:
            d["pergunta"] = resultado.pergunta
            self.evento(E.CLARIFICACAO_REGISTADA, ("Validade em falta" if legado else "Clarificação em falta"), saida=resultado.pergunta)
            self.mudar(Estado.AguardaClarificacao, "Pedir prazo" if legado else "Pedir clarificação")
        else:
            d.pop("pergunta", None)
            self.plano("")

    def plano(self, motivo):
        self.mudar(Estado.ProntaParaPlaneamento, motivo or "Critérios clarificados")
        if self.limite("iteracoes"):
            return
        self.d["iteracoes"] += 1
        p = planear(self.d, motivo)
        validar_plano(self.d, p)
        if motivo:
            self.evento(E.REPLANEAMENTO, motivo, entrada=f'v{p["versao"]-1}', saida=f'v{p["versao"]}')
        self.d["planos"].append(p)
        self.ctx.registar("A2", E.PLANO_CRIADO, "Plano v" + str(p["versao"]), p["estado"],
                          simulado=True, entrada="N2", saida=f'{len(p["tarefas"])} tarefas')
        self.pedir(Acao.AprovarPlano, f"plano-{self.issue.id}", p["versao"])
        self.mudar(Estado.AguardaAprovacao, "Decisão do Programador")

    def exigir(self, *estados):
        if self.issue.estado not in estados:
            raise ValueError("Operação incompatível com " + self.issue.estado.value)

    def pedido(self, acao, alvo, versao):
        if acao == Acao.ValidarRequisito:
            return PedidoAprovacao(self.issue, acao, acao.value, "Examinar proposta",
                                   "Vínculo ao plano", "Fonte e critério", alvo, versao)
        plano = acao == Acao.AprovarPlano
        return PedidoAprovacao(
            self.issue, acao, acao.value,
            "Autorizar tarefas propostas" if plano else "Ensaio LAB de controlo da rota",
            "Iniciar plano sem executar código" if plano else "Alto se real. Apenas marcador local",
            f"Plano v{versao} · " + ("OBJ e tarefas" if plano else "LAB, tarefa 4, sem efeito externo"),
            alvo, versao,
        )

    def pedir(self, acao, alvo, versao):
        p = self.servico.registar(self.ctx, self.pedido(acao, alvo, versao))
        self.d["pedidos"].append(dict(id=str(p.id), acao=acao, alvo=alvo, versao=versao,
                                      plano_sha256=resumo_plano(self.d, self.d["planos"][-1]),
                                      justificacao=p.pedido.justificacao, impacto=p.pedido.impacto,
                                      evidencias=p.pedido.evidencias, decisao=None, criado=p.pedido.data_pedido.isoformat()))

    def plano_com_risco(self):
        if self.d["planos"]:
            self.conferir_plano()
            p = self.d["planos"][-1]
            if (p["estado"] == EstadoPlano.Aprovado and self.d["ensaio_risco"]
                    and any(t.get("operacao") == "remover_endpoint" and t.get("alvo") == ROTA
                            and t["requisitos"] == ["LAB"] for t in p["tarefas"])):
                return p
        raise PermissionError("Não existe plano aprovado com esta tarefa")

    def pedir_remocao(self):
        self.exigir(Estado.EmExecucao)
        plano = self.plano_com_risco()
        if any(p["alvo"] == ROTA for p in self.d["pedidos"]):
            raise ValueError("Pedido já existe")
        self.pedir(Acao.RemoverCodigoOuEndpoint, ROTA, plano["versao"])
        self.mudar(Estado.AguardaAprovacao, "Aguardar decisão sobre a simulação")

    def recuperar(self, remocao):
        acao = Acao.RemoverCodigoOuEndpoint if remocao else Acao.AprovarPlano
        for s in reversed(self.d["pedidos"]):
            if s["acao"] == acao:
                self.conferir_plano()
                if s.get("plano_sha256") != resumo_plano(self.d, self.d["planos"][-1]):
                    raise ValueError("Pedido referente a outro conteúdo")
                p = self.pedido(acao, s["alvo"], s["versao"])
                p = replace(p, data_pedido=datetime.fromisoformat(s["criado"]))
                if s["decisao"]:
                    # Revalidar o papel ao reconstruir, mantendo a data da decisão original.
                    p.decidir(Decisao(s["decisao"]), s["motivo"], identidade(s["papel"]).utilizador)
                    object.__setattr__(p, "data_decisao", datetime.fromisoformat(s["instante"]))
                return s, PedidoRegistado(p, UUID(s["id"]))
        return None, None

    def decidir(self, utilizador, decisao, motivo, versao, remocao):
        self.exigir(Estado.AguardaAprovacao, Estado.EmExecucao)
        s, reg = self.recuperar(remocao)
        if not reg:
            raise ValueError("Pedido inexistente")
        alvo = AlvoAprovacao(reg.alvo.acao, reg.alvo.identificador, versao)
        motivo = mascarar(motivo.strip())
        self.servico.decidir(self.ctx, reg, alvo, utilizador, decisao, motivo)
        s.update(decisao=decisao, motivo=motivo, papel=utilizador.utilizador.nome,
                 instante=reg.pedido.data_decisao.isoformat())
        if remocao:
            if decisao == Decisao.Aprovado:
                self.mudar(Estado.EmExecucao, "Simulação autorizada")
            elif decisao == Decisao.Rejeitado:
                self.mudar(Estado.Rejeitada, motivo)
            else:
                self.interromper("Correção da ação requer nova análise")
            return
        plano = self.d["planos"][-1]
        if decisao == Decisao.Aprovado:
            plano["estado"] = EstadoPlano.Aprovado
            self.mudar(Estado.EmExecucao, "Plano aprovado")
            self.evento(E.EXECUCAO_INICIADA, "EmCurso", entrada=s["id"])
        elif decisao == Decisao.Rejeitado:
            plano["estado"] = EstadoPlano.Rejeitado
            self.mudar(Estado.Rejeitada, motivo)
        else:
            plano["estado"] = EstadoPlano.Rejeitado
            self.plano(motivo)
            if self.d["planos"][-1] is not plano:
                plano["estado"] = EstadoPlano.Substituido

    def executar_remocao(self, versao):
        self.exigir(Estado.AguardaAprovacao, Estado.EmExecucao)
        plano = self.plano_com_risco()
        _, reg = self.recuperar(True)
        if plano["versao"] != versao:
            raise PermissionError("Versão diferente do plano ativo")
        if reg and reg.pedido.decisao == Decisao.Aprovado:
            self.exigir(Estado.EmExecucao)
        if self.d["remocoes"]:
            self.evento(E.ACAO_BLOQUEADA, "Remoção já simulada", ferramenta="remover_endpoint")
            raise ValueError("Remoção já simulada")
        alvo = AlvoAprovacao(Acao.RemoverCodigoOuEndpoint, ROTA, versao)
        self.gateway.remover_endpoint(self.ctx, alvo, reg)
