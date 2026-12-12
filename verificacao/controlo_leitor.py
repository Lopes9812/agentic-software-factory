"""Verifica o leitor em cópias temporárias. Correr a partir da pasta prototipo."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

def ensaio(nome, alterar=None):
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp) / 'copia'
        shutil.copytree('evidencias', base)
        if alterar:
            alterar(base)
        r = subprocess.run([sys.executable, '-B', 'verificar_evidencias.py', str(base)],
                           capture_output=True, text=True, encoding='utf-8')
        if alterar is None:
            if r.returncode != 0:
                raise RuntimeError(r.stderr)
            print(nome, '· aceite')
        else:
            if r.returncode != 1 or 'Evidência recusada' not in r.stderr:
                raise RuntimeError(nome + ' · ' + r.stderr)
            print(nome, '·', r.stderr.strip())

def mudar(base, caminho, funcao):
    f = base / caminho
    obj = json.loads(f.read_text(encoding="utf-8"))
    funcao(obj)
    f.write_text(json.dumps(obj, ensure_ascii=False),encoding="utf-8")

def truncar(f):
    linhas = f.read_text(encoding="utf-8").splitlines()
    f.write_text("\n".join(linhas[1:]) + "\n", encoding="utf-8")

ensaio('Série original')
ensaio('Falta T12', lambda b: mudar(b, "resultados.json", lambda o: o.pop()))
ensaio('Falta uma fonte', lambda b: truncar(b / 'fontes.sha256'))
ensaio('Falta uma verificação', lambda b: truncar(b / 'T02/verificacao.md'))
ensaio('Falta um evento', lambda b: truncar(b / 'T07/registo.jsonl'))
ensaio('Tarefa diferente em V2', lambda b: mudar(b, "T03-V2/estado.json",
       lambda o: o['planos'][0]['tarefas'][0].update(descricao="Texto alterado")))
ensaio('Versão da decisão alterada', lambda b: mudar(b, "T06/estado.json",
       lambda o: o['pedidos'][1].update(versao=2)))

