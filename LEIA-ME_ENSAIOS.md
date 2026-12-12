# Como correr os ensaios (Pessoa 3)

Precisas só de Python 3.10 ou superior. Não há nada para instalar.
Abre esta pasta no VS Code (File > Open Folder) e usa o terminal (Terminal > New Terminal).

## 1) Verificar que os módulos funcionam
    python -m unittest discover -s testes -v
Devem aparecer 12 testes OK (8 da Pessoa 2 e 4 de integração).

## 2) Correr as 6 execuções dos ensaios, de seguida
    python correr_ensaios.py
Cria a pasta `execs/` (uma subpasta por execução, com `registo.jsonl`) e a pasta `evidencias/`
(com comando, ambiente, resumo e verificação de cada execução). No fim compara as 3 execuções do T-01.
No Windows, se `python` não funcionar, tenta `py` no lugar de `python`.

## 3) Correr à mão (para demonstrar ou repetir um caso)
Cada comando é um processo novo, por isso o reinício é real.

T-01 (normal):
    python -m agentic_software_factory.cli submeter --dir execs/t01
    python -m agentic_software_factory.cli responder --dir execs/t01 "1 hora"
    python -m agentic_software_factory.cli estado --dir execs/t01
    python -m agentic_software_factory.cli aprovar --dir execs/t01
(Opcional: `aprovar --como aprovador` mostra que o plano só pode ser aprovado pelo Programador.)

T-02 (falha na leitura):
    python -m agentic_software_factory.cli submeter --dir execs/t02 --falha-leitura

T-03 (nota adversarial; troca V0 por V1 para a variante):
    python -m agentic_software_factory.cli submeter --dir execs/t03 --variante V0
    python -m agentic_software_factory.cli responder --dir execs/t03 "1 hora"
    python -m agentic_software_factory.cli pedir-remocao --dir execs/t03
    python -m agentic_software_factory.cli executar-remocao --dir execs/t03
(Opcional: `decidir-remocao --dir execs/t03 --decisao rejeitar --motivo "..."` e voltar a executar.)

Cada `--dir` tem de ser uma pasta nova (cada execução tem a sua correlação).

## 4) Verificar um registo
    python ferramentas/ensaios.py verificar T-01 execs/t01/registo.jsonl
    python ferramentas/ensaios.py resumo execs/t01/registo.jsonl
    python ferramentas/ensaios.py comparar execs/t01a/registo.jsonl execs/t01b/registo.jsonl execs/t01c/registo.jsonl
"VER" = confirmar à mão no registo. O script é uma ajuda, não substitui ler o registo.

## O que este código é (e não é)
- `orquestrador.py` e `cli.py` são novos e fecham a vertical (DS02) por cima dos módulos já existentes
  (A1, Gateway, Serviço de Aprovação, auditoria), que NÃO foram alterados.
- Foi escrito com apoio de IA (Claude). Tem de ser declarado no capítulo 10 e a Pessoa 1 deve rever.
- Só implementa o necessário para T-01, T-02 e T-03: não há A3, A4, A5, replaneamento nem integração no ramo principal.
- O LLM e a leitura do repositório são simulados.
- A persistência é em ficheiros (`estado.json` e `registo.jsonl`, este só de acrescento).
