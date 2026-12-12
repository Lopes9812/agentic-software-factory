# Agentic Software Factory

Engenharia de Software · UTAD · Grupo 301 · 2026/2027

A aplicação demonstra a análise da Issue #184, a clarificação do prazo de validade da ligação e a aprovação de um plano. A versão estudada no relatório está em [prototipo](prototipo/README.md). O LLM e os efeitos das ferramentas são simulados.

## Relatório e artefactos

- [Relatório em PDF](Relatorio_Grupo301_Revisto.pdf) e [Word editável](Relatorio_Grupo301_Revisto.docx)
- [Pacote da entrega em duas partes](entrega/README.md) e [instruções de utilização](LEIA-ME.txt)
- [Diagramas e fontes](modelos/) e [rastreabilidade](prototipo/docs/rastreabilidade.md)
- [Resultados arquivados](prototipo/evidencias/resultados.json) e [verificação comparativa](verificacao/LEIA-ME.txt)

Para obter o ZIP original num clone do repositório, executar `python entrega/juntar.py`. Todos os ficheiros também estão disponíveis diretamente na árvore do projeto.

## Reproduzir os resultados do relatório

A partir da raiz do repositório, com Python 3.12 e SQLite disponíveis, executar os comandos pela ordem indicada.

~~~sh
cd prototipo
python -B -m unittest discover -s testes -v
python -B verificar_evidencias.py
python -B correr_ensaios.py --saida saida/repeticao01
python -B verificar_evidencias.py saida/repeticao01
~~~

A série documentada tem 38 testes automáticos e 16 execuções de 12 famílias. O leitor verifica 355 eventos e os resultados das 194 verificações do executor. Escolher um diretório de saída novo a cada repetição. As bases de dados são locais e a demonstração só usa dados fictícios.

## Outras contribuições do grupo

A implementação da raiz, com a CLI que usa a opção `--dir` e persistência em JSON, continua disponível. Para reproduzir os seus seis ensaios, seguir [LEIA-ME_ENSAIOS.md](LEIA-ME_ENSAIOS.md) na raiz. A versão revista utiliza a opção `--db` e SQLite. Os comandos e os resultados de cada implementação pertencem ao respetivo diretório.

A [matriz de conformidade](docs/revisao/Matriz_Conformidade_Grupo301.pdf) acompanha a revisão e fica separada do ZIP académico. A comparação histórica na matriz tem por referência o commit `4667ca1`, anterior às contribuições já presentes em `7d066bf`. O protocolo e o material docente encontram-se em [contexto](contexto/).
