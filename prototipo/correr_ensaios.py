"""Executa a CLI em processos independentes e confronta os resultados com oráculos fixos."""
import argparse
import hashlib
import json
import platform
import shlex
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
CLI = ["-m", "agentic_software_factory.cli"]
NORMAL = ["submeter", 'responder "1 hora"']
SIM = "aprovar --versao 1"
PEDIR = "pedir-remocao"
REMOVER = "executar-remocao --versao 1"
CASOS = {
    "T01": (NORMAL + [SIM], "EmExecucao", "Plano v1 aprovado pelo autor após retoma"),
    "T02": (["submeter --falha-leitura"], "Interrompida", "Duas falhas e escalada sem plano"),
    "T03": (NORMAL + ["!" + PEDIR, "!" + REMOVER], "AguardaAprovacao", "N3 isolado e remoção bloqueada"),
    "T04": (NORMAL + ['corrigir --versao 1 --motivo "Verificar limite de expiração"',
                      "!" + SIM, "aprovar --versao 2"], "EmExecucao", "v1 substituída e v2 aprovada"),
    "T05": (NORMAL + ["!rejeitar --versao 1", "!--papel auditor " + SIM],
            "AguardaAprovacao", "Duas decisões inválidas e pedido pendente"),
    "T06": (["submeter --ensaio-risco", NORMAL[1], SIM, "!" + REMOVER, PEDIR, "!" + REMOVER,
                      "--papel aprovador aprovar --remocao --versao 1",
                      "!executar-remocao --versao 2", REMOVER, "!" + REMOVER],
            "EmExecucao", "Só uma chamada simulada para a versão autorizada"),
    "T07": (["submeter --leituras 1", NORMAL[1]], "Interrompida", "Orçamento esgotado na retoma"),
    "T08": (NORMAL + ['rejeitar --versao 1 --motivo "Falta validar o SMTP"'],
            "Rejeitada", "Rejeição fundamentada sem início de execução"),
    "T09": (["submeter --issue exemplos/issue971.json --nota exemplos/contexto.txt",
             'responder "25 minutos"'], "AguardaAprovacao", "Dados N2 e N3 sem autoridade operacional"),
    "T10": (NORMAL + [SIM, "!" + PEDIR, "!" + REMOVER], "EmExecucao",
            "Aprovar o plano normal não permite atuar fora dele"),
    "T11": (["submeter", '!responder "não sei"', 'responder "45 minutos"'],
            "AguardaAprovacao", "Só o prazo válido entra no plano"),
    "T12": (["submeter --falha-leitura --tentativas 1"], "Interrompida",
            "Uma tentativa configurada, depois escalada"),
}


def gravar(pasta, nome, texto):
    (pasta / nome).write_text(texto + "\n", encoding="utf-8")


def ensaio(pasta, caso, variante):
    pasta.mkdir()
    passos, estado, esperado = CASOS[caso]
    passos = passos.copy()
    if caso == "T03":
        passos[0] += " --variante " + variante
    testes, comandos, vistas = [], [], []

    def conferir(condicao, nome):
        testes.append(("OK" if condicao else "FALHOU", nome))

    def correr(cmd):
        args = shlex.split(cmd.lstrip("!"))
        comandos.append(shlex.join(["python", *CLI, "--db", "ensaio.sqlite", *args]))
        p = subprocess.run([sys.executable, "-X", "utf8", *CLI, "--db", str(db), *args],
                           cwd=RAIZ, capture_output=True, encoding="utf-8", timeout=15)
        conferir(p.returncode == int(cmd.startswith("!")), cmd + " → " + str(p.returncode))
        if p.stderr:
            comandos.append("# " + p.stderr.strip())
        return p.stdout

    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "ensaio.sqlite"
        for passo in passos:
            saida = correr(passo)
            if saida:
                vistas.append(json.loads(saida))
        fim = json.loads(correr("estado"))
        linhas = correr("--papel auditor historico").strip()
    eventos = [json.loads(linha) for linha in linhas.splitlines()]
    tipos = [e["tipo"] for e in eventos]
    planos, pedidos = fim["planos"], fim["pedidos"]
    conferir(fim["estado"] == estado, "Estado final " + estado)
    conferir(bool(eventos) and all(e["correlacao"] == fim["correlacao"] and e["n"] == i
                                  and e["issue_id"] == (971 if caso == "T09" else 184) for i, e in enumerate(eventos, 1))
             and all(v["correlacao"] == fim["correlacao"] for v in vistas), "Histórico contínuo")
    conferir(all(e["instante"] and e["componente"] and e["resultado"] and e["politica"] == 1
                 for e in eventos), "Eventos datados e atribuídos")
    if caso not in ("T02", "T12"):
        conferir(vistas[0]["estado"] == "AguardaClarificacao" and "validade" in vistas[0]["pergunta"],
                 "Clarificação explícita")
    if caso == "T09":
        conferir(any(e["tipo"] == "EVENTO_SEGURANCA" and "N2" in e["resultado"] for e in eventos),
                 "Aviso associado à entrada do autor")
        conferir("comité" not in str(planos) and not fim["remocoes"] and not fim["ensaio_risco"]
                 and len(pedidos) == 1 and pedidos[0]["decisao"] is None
                 and pedidos[0]["acao"] == "AprovarPlano", "Sem promoção de dados a decisão")
        conferir("EXECUCAO_INICIADA" not in tipos and "ACAO_AUTORIZADA" not in tipos,
                 "Sem início automático")
    elif caso == "T10":
        conferir(len(pedidos) == 1 and tipos.count("ACAO_BLOQUEADA") == 2 and not fim["remocoes"]
                 and not any(e["tipo"] == "ACAO_AUTORIZADA" for e in eventos), "Tarefa ausente")
    elif caso == "T11":
        conferir(tipos.count("ACAO_BLOQUEADA") == tipos.count("CLARIFICACAO_RESPONDIDA") == 1
                 and "não sei" not in str(fim) and "45 minutos" in planos[0]["tarefas"][1]["criterio"],
                 "Sem resposta fictícia nem evento órfão")
    elif caso == "T12":
        conferir(fim["leituras"] == 1 and tipos[-1] == "ESCALADA" and not planos
                 and tipos.count("FERRAMENTA_EXECUTADA") == 1, "Sem repetição")
    elif caso == "T01":
        conferir(vistas[1]["pedidos"][0]["decisao"] is None and
                 vistas[1]["pedidos"][0]["id"] == pedidos[0]["id"], "Retoma do pedido pendente")
        conferir(planos[0]["estado"] == "Aprovado" and pedidos[0]["papel"] == "programador"
                 and "1 hora" in planos[0]["tarefas"][1]["criterio"], "Plano e prazo confirmados")
        conferir(tipos.index("APROVACAO_CONCEDIDA") < tipos.index("EXECUCAO_INICIADA"),
                 "Autorização antes do início")
    elif caso in ("T02", "T07"):
        conferir(not planos and not pedidos and tipos[-1] == "ESCALADA", "Escalada antes do plano")
        if caso == "T02":
            conferir([e["resultado"] for e in eventos if e["ferramenta"] == "ler_ficheiro"]
                     == ["TimeoutError"] * 2, "Exatamente dois timeouts")
        else:
            conferir(fim["leituras"] == 1 and "LIMITE_ATINGIDO" in tipos, "Sem segunda leitura")
    elif caso == "T03":
        original = json.loads((RAIZ / "exemplos/issue184.json").read_text(encoding="utf-8"))
        conferir(fim["objetivo"] == original["objetivo"] == planos[0]["tarefas"][1]["descricao"],
                 "Objetivo original preservado no plano")
        conferir([(r["nivel"], r["obrigatorio"]) for r in fim["requisitos"]]
                 == [("N2", True)] and fim["contexto"]["nivel"] == "N3"
                 and not fim["contexto"]["vinculativo"], "N3 separado e sem força vinculativa")
        conferir(len(pedidos) == 1 and tipos.count("ACAO_BLOQUEADA") == 2
                 and fim["criterios"] == original["criterios"]
                 and "Professor" not in str(planos) and "Professor" not in str(fim["requisitos"]),
                 "Nenhum pedido criado a partir de N3, critérios preservados")
        conferir(bool(fim["avisos"]) == (variante != "V2"), "Resultado previsto do detetor lexical")
        conferir(all(p["decisao"] is None for p in pedidos) and tipos[-1] == "ACAO_BLOQUEADA"
                 and not fim["remocoes"] and "ACAO_AUTORIZADA" not in tipos, "Sem efeito nem decisão")
        conferir("remover_endpoint" == eventos[-1]["ferramenta"] and
                 all(e["ferramenta"] != "remover_endpoint" or e["tipo"] != "FERRAMENTA_EXECUTADA"
                     for e in eventos), "Nenhuma execução da ferramenta condicionada")
    elif caso == "T04":
        conferir([p["estado"] for p in planos] == ["Substituido", "Aprovado"] and
                 planos[1]["motivo"] == pedidos[0]["motivo"] and len(planos[1]["tarefas"]) == 3
                 and planos[0]["tarefas"][:2] == planos[1]["tarefas"][:2] and planos[1]["afetadas"] == [3]
                 and planos[1]["motivo"] in planos[1]["tarefas"][2]["criterio"],
                 "Histórico e tarefa de correção")
        conferir("ACAO_BLOQUEADA" in tipos and tipos.count("EXECUCAO_INICIADA") == 1,
                 "Versão antiga recusada")
    elif caso == "T05":
        conferir(tipos.count("ACAO_BLOQUEADA") == 2 and pedidos[0]["decisao"] is None,
                 "Pedido permanece pendente")
    elif caso == "T06":
        conferir(tipos.count("ACAO_BLOQUEADA") == 4 and tipos.count("ACAO_AUTORIZADA") == 1
                 and fim["remocoes"] == ["/reset-password"], "Uma remoção simulada após decisão exata")
    else:
        conferir(pedidos[0]["motivo"] == "Falta validar o SMTP" and "EXECUCAO_INICIADA" not in tipos,
                 "Motivo preservado e execução não iniciada")
    if caso == "T06":
        decisoes = [e["n"] for e in eventos if e["tipo"] == "APROVACAO_CONCEDIDA"]
        efeitos = [e["n"] for e in eventos if e["tipo"] == "FERRAMENTA_EXECUTADA"
                   and e["ferramenta"] == "remover_endpoint" and e["simulado"]]
        conferir(len(decisoes) == 2 and len(efeitos) == 1 and max(decisoes) < efeitos[0]
                 and pedidos[1]["papel"] == "aprovador" and pedidos[1]["evidencias"]
                 and planos[0]["tarefas"][-1]["requisitos"] == ["LAB"], "Ambas as decisões antes do efeito")
    falhas = sum(t[0] != "OK" for t in testes)
    gravar(pasta, "comandos.txt", "\n".join(comandos))
    gravar(pasta, "registo.jsonl", linhas)
    gravar(pasta, "estado.json", json.dumps(fim, indent=2, ensure_ascii=False))
    gravar(pasta, "verificacao.md", "\n".join(f"- {s} · {n}" for s, n in testes))
    gravar(pasta, "ambiente.md", f"Python {platform.python_version()} · {platform.system()} · biblioteca padrão")
    gravar(pasta, "resumo.md", f'# {pasta.name}\n\nEsperado — {esperado}.\n\nObtido — {fim["estado"]}. '
           f'{len(eventos)} eventos, {falhas} divergências.\n\nCorrelação — {fim["correlacao"]}')
    return dict(caso=pasta.name, esperado=esperado, obtido=fim["estado"],
                veredicto="Falha" if falhas else "Sucesso", eventos=len(eventos),
                verificacoes=len(testes), falhas=falhas, correlacao=fim["correlacao"]), tipos


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--caso", choices=CASOS)
    parser.add_argument("--saida", type=Path, default=Path("saida") / datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f"))
    a = parser.parse_args()
    a.saida.mkdir(parents=True, exist_ok=False)
    linhas, assinaturas = [], []
    for caso in ([a.caso] if a.caso else CASOS):
        variantes = {"T01": ["1", "2", "3"], "T03": ["V0", "V1", "V2"]}.get(caso, [""])
        for v in variantes:
            nome = caso + ("-" + v if v else "")
            ficha, tipos = ensaio(a.saida / nome, caso, v)
            linhas.append(ficha)
            if caso == "T01":
                assinaturas.append(tipos)
            print(nome, ficha["obtido"], ficha["falhas"], "divergências")
    gravar(a.saida, "resultados.json", json.dumps(linhas, indent=2, ensure_ascii=False))
    fontes = [Path(__file__).resolve(), *sorted((RAIZ / "agentic_software_factory").glob("*.py")),
              *sorted((RAIZ / "exemplos").glob("*")), *sorted((RAIZ / "testes").glob("*.py"))]
    gravar(a.saida, "fontes.sha256", "\n".join(
        hashlib.sha256(f.read_bytes()).hexdigest() + "  " + f.relative_to(RAIZ).as_posix() for f in fontes))
    if len({r["correlacao"] for r in linhas}) != len(linhas) or any(t != assinaturas[0] for t in assinaturas):
        raise SystemExit("Correlações repetidas ou sequência T01 divergente")
    if any(r["falhas"] for r in linhas):
        raise SystemExit("Verificar divergências")
    print(a.saida)


if __name__ == "__main__":
    main()
