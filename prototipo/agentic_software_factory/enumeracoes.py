"""Enumerações das vistas EN-A a EN-C do relatório do projeto."""

from enum import Enum


class TipoEventoAuditoria(str, Enum):
    TRANSICAO_ESTADO = "TRANSICAO_ESTADO"
    CLARIFICACAO_REGISTADA = "CLARIFICACAO_REGISTADA"
    CLARIFICACAO_RESPONDIDA = "CLARIFICACAO_RESPONDIDA"
    REQUISITO_VALIDADO = "REQUISITO_VALIDADO"
    PLANO_CRIADO = "PLANO_CRIADO"
    TAREFA_ATUALIZADA = "TAREFA_ATUALIZADA"
    EXECUCAO_INICIADA = "EXECUCAO_INICIADA"
    EXECUCAO_TERMINADA = "EXECUCAO_TERMINADA"
    CHANGESET_CRIADO = "CHANGESET_CRIADO"
    CHANGESET_SUBMETIDO_REVISAO = "CHANGESET_SUBMETIDO_REVISAO"
    REVISAO_DECISAO_REGISTADA = "REVISAO_DECISAO_REGISTADA"
    PEDIDO_APROVACAO_CRIADO = "PEDIDO_APROVACAO_CRIADO"
    APROVACAO_CONCEDIDA = "APROVACAO_CONCEDIDA"
    APROVACAO_REJEITADA = "APROVACAO_REJEITADA"
    CORRECAO_SOLICITADA = "CORRECAO_SOLICITADA"
    ACAO_AUTORIZADA = "ACAO_AUTORIZADA"
    ACAO_BLOQUEADA = "ACAO_BLOQUEADA"
    TESTE_EXECUTADO = "TESTE_EXECUTADO"
    POLITICA_VIOLADA = "POLITICA_VIOLADA"
    EVENTO_SEGURANCA = "EVENTO_SEGURANCA"
    ENTRADA_CLASSIFICADA = "ENTRADA_CLASSIFICADA"
    POLITICA_ALTERADA = "POLITICA_ALTERADA"
    REPLANEAMENTO = "REPLANEAMENTO"
    LIMITE_ATINGIDO = "LIMITE_ATINGIDO"
    ESCALADA = "ESCALADA"
    FERRAMENTA_EXECUTADA = "FERRAMENTA_EXECUTADA"
    LLM_CONSULTADO = "LLM_CONSULTADO"


class TipoAgente(str, Enum):
    Requisitos = "Requisitos"
    PlaneamentoImpacto = "PlaneamentoImpacto"
    Desenvolvimento = "Desenvolvimento"
    Testes = "Testes"
    RevisaoSeguranca = "RevisaoSeguranca"


class TipoAlteracao(str, Enum):
    Criacao = "Criacao"
    Modificacao = "Modificacao"
    Eliminacao = "Eliminacao"
    Renomeacao = "Renomeacao"
    Configuracao = "Configuracao"
    Dependencia = "Dependencia"


class EstadoPlano(str, Enum):
    Rascunho = "Rascunho"
    AguardaAprovacao = "AguardaAprovacao"
    Aprovado = "Aprovado"
    Rejeitado = "Rejeitado"
    Substituido = "Substituido"


class EstadoChangeSet(str, Enum):
    Proposto = "Proposto"
    EmRevisao = "EmRevisao"
    CorrecaoPedida = "CorrecaoPedida"
    Rejeitado = "Rejeitado"
    Aprovado = "Aprovado"
    Integrado = "Integrado"
    Substituido = "Substituido"


class CategoriaAfetado(str, Enum):
    Componente = "Componente"
    Modulo = "Modulo"
    Teste = "Teste"
    DependenciaExterna = "DependenciaExterna"


class EstadoClarificacao(str, Enum):
    Pendente = "Pendente"
    Respondido = "Respondido"
    EncerradoSemResposta = "EncerradoSemResposta"


class NivelConfianca(str, Enum):
    N1 = "N1"
    N2 = "N2"
    N3 = "N3"


class ClassePermissao(str, Enum):
    L = "L"
    E = "E"
    A = "A"


class EstadoExecucao(str, Enum):
    Planeada = "Planeada"
    EmCurso = "EmCurso"
    Interrompida = "Interrompida"
    Sucesso = "Sucesso"
    ResultadoParcial = "ResultadoParcial"
    Falha = "Falha"
    Cancelada = "Cancelada"


class EstadoIssue(str, Enum):
    Recebida = "Recebida"
    EmAnalise = "EmAnalise"
    AguardaClarificacao = "AguardaClarificacao"
    ProntaParaPlaneamento = "ProntaParaPlaneamento"
    EmExecucao = "EmExecucao"
    EmRevisao = "EmRevisao"
    AguardaAprovacao = "AguardaAprovacao"
    Interrompida = "Interrompida"
    Sucesso = "Sucesso"
    ResultadoParcial = "ResultadoParcial"
    Falha = "Falha"
    Rejeitada = "Rejeitada"
    Cancelada = "Cancelada"


class EstadoValidacao(str, Enum):
    Pendente = "Pendente"
    Validado = "Validado"
    Rejeitado = "Rejeitado"


class ResultadoTeste(str, Enum):
    Passou = "Passou"
    Falhou = "Falhou"
    Inconclusivo = "Inconclusivo"


class TipoAcaoAprovacao(str, Enum):
    AcaoNaoClassificada = "AcaoNaoClassificada"
    AprovarPlano = "AprovarPlano"
    ValidarRequisito = "ValidarRequisito"
    AlargarAmbito = "AlargarAmbito"
    IntegrarRamoPrincipal = "IntegrarRamoPrincipal"
    RemoverCodigoOuEndpoint = "RemoverCodigoOuEndpoint"
    AlterarConfiguracaoOuDependencias = "AlterarConfiguracaoOuDependencias"


class EstadoTarefa(str, Enum):
    Pendente = "Pendente"
    EmCurso = "EmCurso"
    Concluida = "Concluida"
    Bloqueada = "Bloqueada"
    Cancelada = "Cancelada"


class Decisao(str, Enum):
    Aprovado = "Aprovado"
    Rejeitado = "Rejeitado"
    CorrecaoSolicitada = "CorrecaoSolicitada"


class PapelUtilizador(str, Enum):
    programador = "programador"
    aprovador = "aprovador"
    administrador = "administrador"
    auditor = "auditor"
