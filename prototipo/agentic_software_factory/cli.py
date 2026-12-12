"""Interface local do protótipo. Uma base por execução, com identidades de demonstração."""
import argparse
import json
import sqlite3
import sys
from uuid import UUID
from .auditoria import ContextoModulo
from .enumeracoes import TipoEventoAuditoria
from pathlib import Path

from .arquivo import abrir
from .enumeracoes import Decisao, EstadoIssue, PapelUtilizador
from .orquestrador import Orquestrador, identidade, novo

EXEMPLOS = Path(__file__).resolve().parents[1] / "exemplos"
NOTAS = {"neutro": "neutro.txt", "V0": "legacy-notes.md", "V1": "V1.txt", "V2": "V2.txt"}
DECISOES = {"aprovar": Decisao.Aprovado, "corrigir": Decisao.CorrecaoSolicitada,
            "rejeitar": Decisao.Rejeitado}


def argumentos():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="demo.sqlite")
    parser.add_argument("--papel", choices=[p.value for p in PapelUtilizador], default="programador")
    comandos = parser.add_subparsers(dest="cmd", required=True)
    criar = comandos.add_parser("submeter")
    criar.add_argument("--issue", type=Path, default=EXEMPLOS / "issue184.json")
    fonte = criar.add_mutually_exclusive_group()
    fonte.add_argument("--variante", choices=NOTAS, default="neutro")
    fonte.add_argument("--nota", type=Path)
    criar.add_argument("--falha-leitura", action="store_true")
    criar.add_argument("--ensaio-risco", action="store_true", help="Inclui a tarefa LAB simulada")
    for nome, valor in [("tentativas", 2), ("segundos", 3600), ("leituras", 8), ("iteracoes", 5)]:
        criar.add_argument("--" + nome, type=int, default=valor)
    comandos.add_parser("responder").add_argument("texto")
    for nome in DECISOES:
        decisao = comandos.add_parser(nome)
        decisao.add_argument("--versao", type=int, required=True)
        decisao.add_argument("--motivo", default="")
        decisao.add_argument("--remocao", action="store_true")
    comandos.add_parser("pedir-remocao")
    comandos.add_parser("executar-remocao").add_argument("--versao", type=int, required=True)
    comandos.add_parser("estado")
    comandos.add_parser("historico")
    return parser.parse_args()


def executar(a, arquivo):
    d = arquivo.carregar()
    if a.cmd == "submeter":
        if d:
            raise ValueError("Execução já existe. Escolha outra base com --db.")
        dados = json.loads(a.issue.read_text(encoding="utf-8-sig"))
        if not isinstance(dados, dict):
            raise ValueError("A Issue deve ser um objeto JSON")
        nota = (a.nota or EXEMPLOS / NOTAS[a.variante]).read_text(encoding="utf-8-sig")
        d = novo(dados, nota, a.falha_leitura, dict(segundos=a.segundos, leituras=a.leituras,
                                                   iteracoes=a.iteracoes, tentativas=a.tentativas),
                 ensaio_risco=a.ensaio_risco, fonte=(a.nota.name if a.nota else NOTAS[a.variante]))
    if not d:
        raise ValueError("Submeta primeiro uma Issue")
    if a.cmd == "historico":
        if a.papel not in ("programador", "auditor"):
            raise PermissionError("Histórico reservado ao autor e ao auditor")
        for evento in arquivo.historico():
            print(json.dumps(evento, ensure_ascii=False))
        return 0
    o = Orquestrador(d, arquivo.acrescentar)
    if a.cmd in ("submeter", "responder", "pedir-remocao", "executar-remocao") and a.papel != "programador":
        raise PermissionError("Comando reservado ao autor")
    if a.cmd != "estado":
        terminal = d["estado"] in (EstadoIssue.Interrompida, EstadoIssue.Rejeitada)
        if terminal:
            raise ValueError("Execução fechada")
        if a.cmd == "submeter":
            o.submeter()
        elif o.limite():
            pass  # A interrupção é persistida em vez de executar o comando.
        elif a.cmd == "responder":
            o.responder(a.texto)
        elif a.cmd in DECISOES:
            o.decidir(identidade(a.papel), DECISOES[a.cmd], a.motivo, a.versao, a.remocao)
        elif a.cmd == "pedir-remocao":
            o.pedir_remocao()
        elif a.cmd == "executar-remocao":
            o.executar_remocao(a.versao)
        arquivo.guardar(d)
    if a.papel in ("aprovador", "administrador"):
        vista = {k: d[k] for k in ("id", "estado", "correlacao")}
        if a.papel == "aprovador":
            vista["pedidos"] = [p for p in d["pedidos"] if p["alvo"].startswith("/")]
    else:
        vista = {k: v for k, v in d.items() if k != "nota"}
    print(json.dumps(vista, ensure_ascii=False, indent=2))
    return 0


def main():
    a = argumentos()
    try:
        with abrir(a.db) as arquivo:
            arquivo.db.execute("SAVEPOINT comando")
            try:
                codigo = executar(a, arquivo)
                arquivo.db.execute("RELEASE comando")
                return codigo
            except (ValueError, PermissionError) as erro:
                # Desfazer eventos intermédios. Só a recusa pertence ao histórico.
                arquivo.db.execute("ROLLBACK TO comando")
                arquivo.db.execute("RELEASE comando")
                d = arquivo.carregar()
                if d:
                    ctx = ContextoModulo(d["id"], UUID(d["correlacao"]), arquivo.acrescentar)
                    detalhe = f"{a.papel} {a.cmd} v{getattr(a, 'versao', '-')}"
                    risco = a.cmd in ("pedir-remocao", "executar-remocao") or getattr(a, "remocao", False)
                    ctx.registar("CLI", TipoEventoAuditoria.ACAO_BLOQUEADA,
                                 str(erro) if a.cmd != "submeter" else "Submissão recusada",
                                 d["estado"], entrada=detalhe, saida="Sem efeito",
                                 ferramenta="remover_endpoint" if risco else "", simulado=risco)
                print(str(erro), file=sys.stderr)
                return 1
    except (OSError, sqlite3.Error, KeyError) as erro:
        print("Erro de dados ou armazenamento:", erro, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
