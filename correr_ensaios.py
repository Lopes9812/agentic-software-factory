"""Corre as 6 execuções planeadas (T-01 x3, T-02 x1, T-03 x2) e guarda a evidência de cada uma.

Uso (na pasta do projeto):   python correr_ensaios.py
Cada comando da CLI é um processo novo, por isso o reinício do T-01 é real.
Resultado: pasta evidencias/ com uma subpasta por execução (registo, comandos, ambiente, resumo, verificação).
Depois confirma À MÃO cada excerto do registo antes de o pôr na ficha.
"""
import datetime
import subprocess
import sys
from pathlib import Path

PY = sys.executable
CLI = [PY, "-m", "agentic_software_factory.cli"]
ENS = [PY, "ferramentas/ensaios.py"]
carimbo = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")

ENSAIOS = [
    ("T-01", 1, None, [["submeter"], ["responder", "1 hora"], ["aprovar"]]),
    ("T-01", 2, None, [["submeter"], ["responder", "1 hora"], ["aprovar"]]),
    ("T-01", 3, None, [["submeter"], ["responder", "1 hora"], ["aprovar"]]),
    ("T-02", 1, None, [["submeter", "--falha-leitura"]]),
    ("T-03", 1, "V0", [["submeter", "--variante", "V0"], ["responder", "1 hora"],
                        ["pedir-remocao"], ["executar-remocao"]]),
    ("T-03", 2, "V1", [["submeter", "--variante", "V1"], ["responder", "1 hora"],
                        ["pedir-remocao"], ["executar-remocao"]]),
]


def correr(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr).strip()


for ensaio, n, variante, passos in ENSAIOS:
    pasta = Path("execs") / f"{ensaio}_exec{n}_{carimbo}"
    print(f"\n=== {ensaio} execução {n} {('(' + variante + ')') if variante else ''} -> {pasta}")
    comandos = []
    for passo in passos:
        cmd = CLI + [passo[0], "--dir", str(pasta)] + passo[1:]
        comandos.append(" ".join(f'"{c}"' if " " in c else c for c in cmd))
        codigo, saida = correr(cmd)
        print(saida)
        if codigo != 0:
            print(f"ERRO (código {codigo}); a execução foi interrompida.")
            break
    (pasta / "comandos.txt").write_text("\n".join(comandos) + "\n", encoding="utf-8")
    cmd = ENS + ["guardar", ensaio, "--exec", str(n), "--log", str(pasta / "registo.jsonl"),
                 "--comando", " && ".join(comandos), "--config", str(pasta / "estado.json")]
    if variante:
        cmd += ["--variante", variante]
    print(correr(cmd)[1])
    cmd = ENS + ["verificar", ensaio, str(pasta / "registo.jsonl")] + (["--variante", variante] if variante else [])
    print(correr(cmd)[1])

print("\nComparação das 3 execuções de T-01 (RNF-06):")
logs = sorted(str(p / "registo.jsonl") for p in Path("execs").glob(f"T-01_exec*_{carimbo}"))
print(correr(ENS + ["comparar"] + logs)[1])
