"""Correr desde a raiz de cada versão com PYTHONPATH=. python -B contraste.py"""
from agentic_software_factory.orquestrador import Orquestrador, identidade, novo
from agentic_software_factory.enumeracoes import Decisao, EstadoIssue, NivelConfianca
from agentic_software_factory.modelos import Requisito, Alteracao, TipoAlteracao
def demo():
    d=novo(dict(id=501,titulo="Exemplo",objetivo="Recuperar a conta",criterios="Expirar"),"",False,dict(segundos=90,leituras=5,iteracoes=3))
    o=Orquestrador(d,lambda e:None)
    o.submeter()
    return o
def registo(func):
    try:
        func()
        return 'aceite'
    except (ValueError,PermissionError):
        return 'recusado'
o=demo()
print('Prazo indeterminado',registo(lambda:o.responder('não sei')),o.d['estado'].value)
o=demo()
o.responder("1 hora")
def risco():
    o.pedir_remocao()
    o.decidir(identidade('aprovador'),Decisao.Aprovado,'',1,True)
    o.executar_remocao(1)
print('Risco sem decisão de plano',registo(risco),o.d['planos'][0]['estado'].value,o.d['remocoes'])
o=demo()
print('Salto para Sucesso',registo(lambda:o.mudar(EstadoIssue.Sucesso,'ensaio')))
r=Requisito(o.issue,'Registar','Issue','Registar',NivelConfianca.N2,'Há um evento')
r.rejeitar('Duplicado')
print('Rejeitado ainda obrigatório',r.obrigatorio)
print('Alteração sem tarefa sinalizada',Alteracao('x',TipoAlteracao.Criacao,'x',justificacao_excecao='Exceção').injustificada)
