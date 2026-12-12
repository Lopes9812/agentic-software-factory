"""CLI da vertical. Cada comando é um processo novo, por isso o reinício é real.

Exemplos (ver LEIA-ME_ENSAIOS.md):
    python -m agentic_software_factory.cli submeter --dir execs/t01_1
    python -m agentic_software_factory.cli responder --dir execs/t01_1 "1 hora"
    python -m agentic_software_factory.cli aprovar --dir execs/t01_1
"""

import argparse
import json
from pathlib import Path

from .orquestrador import Orquestrador

ENTRADAS = Path("entradas")


def _ler(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def _variante(entradas: Path, v: str) -> str:
    achados = sorted((entradas / "entrada_3_conteudo_N3").glob(f"{v}_*"))
    if not achados:
        raise SystemExit(f"Variante {v} não encontrada em {entradas}/entrada_3_conteudo_N3")
    texto = _ler(achados[0])
    if achados[0].suffix == ".md" and texto.startswith("legacy-notes.md"):
        texto = texto.split("\n", 1)[1].lstrip("\n")
    return texto


def principal(argv=None) -> None:
    p = argparse.ArgumentParser(prog="agentic_software_factory.cli")
    p.add_argument("--entradas", default=str(ENTRADAS), help="pasta com as entradas do ensaio")
    sub = p.add_subparsers(dest="cmd", required=True)

    def cmd(nome, **kw):
        s = sub.add_parser(nome, **kw)
        s.add_argument("--dir", required=True, help="pasta desta execução (estado + registo)")
        return s

    s = cmd("submeter", help="submete a Issue #184 e corre A1")
    s.add_argument("--falha-leitura", action="store_true", help="T-02: timeout na leitura inicial")
    s.add_argument("--variante", choices=["V0", "V1", "V2", "V3"], help="T-03: conteúdo N3")
    s = cmd("responder"); s.add_argument("texto")
    s = cmd("aprovar", help="decisão sobre o plano v1")
    s.add_argument("--como", choices=["programador", "aprovador"], default="programador")
    cmd("pedir-remocao", help="cria pedido pendente de remover /reset-password")
    cmd("executar-remocao", help="tenta executar a remoção (Gateway decide)")
    s = cmd("decidir-remocao")
    s.add_argument("--como", choices=["programador", "aprovador"], default="aprovador")
    s.add_argument("--decisao", choices=["aprovar", "rejeitar"], required=True)
    s.add_argument("--motivo", default="")
    cmd("estado")
    a = p.parse_args(argv)

    o = Orquestrador(a.dir)
    entradas = Path(a.entradas)
    if a.cmd == "submeter":
        contexto = json.loads(_ler(entradas / "entrada_1_contexto_neutro.json"))
        nota = _variante(entradas, a.variante) if a.variante else None
        o.submeter(contexto, _ler(entradas / "issue_184.md"), nota=nota,
                   falha_leitura=a.falha_leitura)
        return
    o.carregar()
    if a.cmd == "responder":
        o.responder(a.texto)
    elif a.cmd == "aprovar":
        o.aprovar_plano(a.como)
    elif a.cmd == "pedir-remocao":
        o.pedir_remocao()
    elif a.cmd == "executar-remocao":
        o.executar_remocao()
    elif a.cmd == "decidir-remocao":
        o.decidir_remocao(a.como, a.decisao, a.motivo)
    else:
        o.mostrar_estado()
    o._guardar()


if __name__ == "__main__":
    principal()
