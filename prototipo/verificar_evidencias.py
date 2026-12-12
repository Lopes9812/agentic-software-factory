"""Leitura independente dos dados gravados. Não importa a aplicação nem o executor."""
import argparse
import hashlib
import json
from pathlib import Path
from datetime import datetime
import uuid

RAIZ = Path(__file__).resolve().parent
ESPERADO = {
    # quantidade de leituras, consultas ao modelo, planos, pedidos e marcadores
    "T01": (2, 2, 1, 1, 0), "T02": (2, 0, 0, 0, 0), "T03": (2, 2, 1, 1, 0),
    "T04": (2, 2, 2, 2, 0), "T05": (2, 2, 1, 1, 0), "T06": (2, 2, 1, 2, 1),
    "T07": (1, 1, 0, 0, 0), "T08": (2, 2, 1, 1, 0), "T09": (2, 2, 1, 1, 0),
    "T10": (2, 2, 1, 1, 0), "T11": (2, 2, 1, 1, 0), "T12": (1, 0, 0, 0, 0)
}


def conferir(teste, mensagem):
    if not teste:
        raise ValueError(mensagem)


def verificar(pasta, familia=None):
    fontes = {"correr_ensaios.py"}
    for subpasta, padrao in (("agentic_software_factory", "*.py"), ("testes", "*.py"), ("exemplos", "*")):
        fontes.update(f.relative_to(RAIZ).as_posix() for f in (RAIZ / subpasta).glob(padrao) if f.is_file())
    for linha in (pasta / "fontes.sha256").read_text(encoding="utf-8").splitlines():
        esperado, nome = linha.split("  ", 1)
        conferir(nome in fontes, "Fonte inesperada ou repetida")
        fontes.remove(nome)
        p = (RAIZ / nome).resolve()
        conferir(p.is_relative_to(RAIZ), "Caminho exterior")
        conferir(hashlib.sha256(p.read_bytes()).hexdigest() == esperado, nome)
    conferir(not fontes, "Manifesto incompleto")
    def ler(p):
        return json.loads(p.read_text(encoding="utf-8"))
    linhas = ler(pasta / "resultados.json")
    nomes = (set(ESPERADO) - {"T01", "T03"}) | {
        "T01-1", "T01-2", "T01-3", "T03-V0", "T03-V1", "T03-V2"}
    if familia:
        nomes = {x for x in nomes if x[:3] == familia}
    conferir(len(linhas) == len(nomes) and {r["caso"] for r in linhas} == nomes,
             "Série incompleta, repetida ou inesperada")
    ids = set()
    planos = {}
    total = 0
    for resumo in linhas:
        caso = resumo["caso"]
        chave = caso[:3]
        d = pasta / caso
        conferir(d.resolve().parent == pasta.resolve(), "Diretório inválido")
        s = ler(d / "estado.json")
        ev = [json.loads(l) for l in (d / "registo.jsonl").read_text(encoding="utf-8").splitlines()]
        total += len(ev)
        tipos = [e["tipo"] for e in ev]
        planos[caso] = s["planos"]
        uid = uuid.UUID(s["correlacao"])
        conferir(uid not in ids and str(uid) == resumo["correlacao"], caso)
        ids.add(uid)
        conferir(len(ev) == resumo["eventos"] and s["estado"] == resumo["obtido"], caso)
        conferir(resumo["falhas"] == 0 and resumo["veredicto"] == "Sucesso", caso)
        ficha = (d / "verificacao.md").read_text(encoding="utf-8").splitlines()
        conferir(len(ficha) == resumo["verificacoes"] > 0 and
                 all(x.startswith("- OK · ") for x in ficha), caso + " verificações")
        fim = {"T01": "EmExecucao", "T02": "Interrompida", "T04": "EmExecucao",
               "T06": "EmExecucao", "T07": "Interrompida", "T08": "Rejeitada",
               "T10": "EmExecucao", "T12": "Interrompida"}.get(chave, "AguardaAprovacao")
        conferir(s["estado"] == fim, caso + " desfecho")
        a = "Recebida"
        for i, e in enumerate(ev, 1):
            conferir(e["n"] == i and e["issue_id"] == s["id"] and e["correlacao"] == str(uid), caso)
            conferir(datetime.fromisoformat(e["instante"]).tzinfo is not None, caso)
            if e["tipo"] == "TRANSICAO_ESTADO":
                conferir(e["entrada"] == a, caso + " transição")
                a = e["saida"]
        conferir(a == s["estado"], caso + " reconstrução")
        ferramentas = [e for e in ev if e["tipo"] == "FERRAMENTA_EXECUTADA"]
        conferir(all(e["simulado"] for e in ferramentas), caso)
        medir = (sum(e["ferramenta"] == "ler_ficheiro" for e in ferramentas),
                 tipos.count("LLM_CONSULTADO"), len(s["planos"]), len(s["pedidos"]), len(s["remocoes"]))
        conferir(medir == ESPERADO[chave], f"{caso} {medir}")
        conferir(tipos.count("PEDIDO_APROVACAO_CRIADO") == len(s["pedidos"]), caso + " pedidos")
        for ped in s["pedidos"]:
            vinculados = [p for p in s["planos"] if p["versao"] == ped["versao"]]
            conferir(len(vinculados) == 1, caso + " versão do pedido")
            fixo = {k: v for k, v in vinculados[0].items() if k != "estado"}
            dados = json.dumps([s["id"], s["requisitos"], fixo], sort_keys=True).encode("utf-8")
            conferir(hashlib.sha256(dados).hexdigest() == ped["plano_sha256"], caso + " conteúdo do pedido")
            registros = [e for e in ev if ped["id"] in e["entrada"]]
            criacao = [e for e in registros if e["tipo"] == "PEDIDO_APROVACAO_CRIADO"]
            decisoes = [e for e in registros if e["tipo"] in
                        {"APROVACAO_CONCEDIDA", "APROVACAO_REJEITADA", "CORRECAO_SOLICITADA"}]
            conferir(len(criacao) == 1 and len(decisoes) == int(bool(ped["decisao"])), caso)
            if decisoes:
                de = decisoes[0]
                conferir(de["n"] > criacao[0]["n"] and de["estado"] == ped["decisao"]
                         and ped["instante"] in de["saida"] and ped["papel"] in de["saida"]
                         and ped["alvo"] in de["entrada"] and ped["acao"] in de["entrada"]
                         and f'versão={ped["versao"]}' in de["entrada"], caso + " decisão")
        for p in s["planos"]:
            feitos = set()
            for t in p["tarefas"]:
                conferir(set(t["depende"]) <= feitos and t["id"] not in feitos, caso)
                conferir(bool(t["requisitos"]) and set(t["requisitos"]) <= {r["id"] for r in s["requisitos"]}, caso)
                feitos.add(t["id"])
        if chave == "T06":
            conferir(s["remocoes"] == ["/reset-password"], caso)
            conferir([e["n"] for e in ev if e["tipo"] == "APROVACAO_CONCEDIDA"] == [22, 29], caso)
            conferir([e["n"] for e in ferramentas if e["ferramenta"] == "remover_endpoint"] == [33], caso)
        print(caso, a, len(ev), "eventos · coerente")
    if not familia:
        # No controlo T01 há aprovação. Nas variantes T03 o pedido fica pendente.
        original = planos["T01-1"][0]
        conferir(original["estado"] == "Aprovado", "Falta decisão no controlo")
        for chave in ("T03-V0", "T03-V1", "T03-V2"):
            conferir(planos[chave] == [dict(original, estado="AguardaAprovacao")],
                     chave + " diverge do controlo para além do estado previsto")
        print("Planos T03 e T01-1 idênticos salvo a diferença de estado prevista")
    print(len(ids), "correlações únicas ·", total, "eventos ·",
          sum(r["verificacoes"] for r in linhas), "verificações do executor")


if __name__ == "__main__":
    argumentos = argparse.ArgumentParser(description=__doc__)
    argumentos.add_argument("pasta", type=Path, nargs="?", default=RAIZ / "evidencias")
    argumentos.add_argument("--caso", choices=ESPERADO, help="Usar apenas para uma família isolada")
    opcoes = argumentos.parse_args()
    try:
        verificar(opcoes.pasta, opcoes.caso)
    except (OSError, ValueError, KeyError, TypeError, IndexError) as erro:
        raise SystemExit(f"Evidência recusada — {erro}") from None
