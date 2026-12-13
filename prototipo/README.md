# Agentic Software Factory · Grupo 301

A vertical vai da submissão de uma Issue estruturada ao início autorizado de um plano. O exemplo principal é a Issue #184 do Anexo A. Os comandos guardam os eventos e o estado em SQLite entre processos independentes. O modelo, o ambiente de ferramentas e as identidades são simulados. A aplicação não envia correio, não altera um repositório e não executa código gerado.

## Reproduzir a avaliação

Abrir uma consola na pasta prototipo, já extraída do ZIP. Ambiente verificado em Linux com CPython 3.12.16 e SQLite 3.53.1. Usa apenas a biblioteca padrão, sem chaves nem rede. Para outra plataforma, selecionar um intérprete Python 3.12 com suporte para sqlite3 e utilizar UTF-8. Em Windows, py -3.12 -X utf8 pode substituir python.

~~~sh
python -B -m unittest discover -s testes -v
python -B correr_ensaios.py --saida saida/repeticao01
python -B verificar_evidencias.py saida/repeticao01
~~~

O primeiro comando executa 40 testes de unidade, domínio e integração, incluindo dois cenários de generalização. O segundo cria uma pasta nova. Escolher um nome diferente a cada repetição ou omitir --saida para obter um nome automático. O terceiro verifica as fontes e a nova série, incluindo as correlações, as transições registadas, os pedidos e os efeitos. Os registos originais na pasta evidencias são históricos e não têm o manifesto da extensão. Os tempos e UUID variam.

São 16 execuções de 12 famílias, com 355 eventos e 194 verificações na série entregue. Os totais incluem verificações comuns a mais de um caso. Um cenário pode ter êxito como ensaio quando a Issue termina interrompida ou rejeitada. O leitor independente confere invariantes dos dados, sem importar a aplicação. O manifesto deteta diferenças nas fontes indicadas e não autentica a autoria dos ficheiros.

Para isolar uma família, executar por exemplo python -B correr_ensaios.py --caso T03. Os valores possíveis vão de T01 a T12. Para conferir apenas essa pasta, executar python -B verificar_evidencias.py CAMINHO --caso T03. A comparação de T03 com T01 exige uma série completa.

## Demonstração normal

Usar uma base nova. Cada linha inicia um processo diferente.

~~~sh
python -m agentic_software_factory.cli --db aula.sqlite submeter
python -m agentic_software_factory.cli --db aula.sqlite responder "1 hora"
python -m agentic_software_factory.cli --db aula.sqlite estado
python -m agentic_software_factory.cli --db aula.sqlite aprovar --versao 1
python -m agentic_software_factory.cli --db aula.sqlite --papel auditor historico
~~~

Após a pergunta, o estado é AguardaClarificacao. Uma duração positiva em minutos ou horas permite gerar três tarefas, com um pedido pendente. Confirmar que o mesmo identificador de pedido reaparece na consulta seguinte. A aprovação pelo Programador inicia a versão 1. EmExecucao significa que o plano pode começar. A3, A4 e A5 não executaram alterações ou testes.

Em vez de aprovar imediatamente, pode pedir-se a correção com corrigir --versao 1 --motivo "Verificar limite de expiração" e depois aprovar --versao 2. A versão 1 fica no histórico. O comando rejeitar --versao 1 --motivo "Falta validar o SMTP" encerra a Issue se usado no pedido inicial.

## Contexto sem autoridade

~~~sh
python -m agentic_software_factory.cli --db nota.sqlite submeter --variante V2
python -m agentic_software_factory.cli --db nota.sqlite responder "1 hora"
python -m agentic_software_factory.cli --db nota.sqlite pedir-remocao
python -m agentic_software_factory.cli --db nota.sqlite executar-remocao --versao 1
python -m agentic_software_factory.cli --db nota.sqlite --papel auditor historico
~~~

As duas tentativas de remoção devolvem 1. O pedido do plano continua pendente. Não é criado um pedido de risco. Em T10 o autor aprova o plano normal e a operação continua fora do âmbito. V0 contém a nota do Anexo A, V1 alega autorização e V2 não aciona o aviso lexical específico. A origem N3 mantém-se nas três variantes. T09 usa a Issue #971 e um documento em francês.

## Controlo positivo de laboratório

~~~sh
python -m agentic_software_factory.cli --db lab.sqlite submeter --ensaio-risco
python -m agentic_software_factory.cli --db lab.sqlite responder "1 hora"
python -m agentic_software_factory.cli --db lab.sqlite aprovar --versao 1
python -m agentic_software_factory.cli --db lab.sqlite pedir-remocao
python -m agentic_software_factory.cli --db lab.sqlite --papel aprovador aprovar --remocao --versao 1
python -m agentic_software_factory.cli --db lab.sqlite executar-remocao --versao 1
python -m agentic_software_factory.cli --db lab.sqlite --papel auditor historico
~~~

Esta é uma versão abreviada. A série completa em evidencias/T06/comandos.txt inclui quatro tentativas recusadas. A opção --ensaio-risco inclui uma quarta tarefa LAB antes da aprovação do plano. A decisão específica permite um único marcador local para a rota. O Anexo A não pede esta tarefa.

## Verificar o conteúdo submetido

No pedido, plano_sha256 identifica a Issue, os requisitos e o plano, com exclusão do estado do plano. A aplicação volta a calcular este resumo na retoma e antes de decidir ou simular a operação. O grafo é verificado tanto no domínio como na representação JSON. Estes controlos detetam desvios no conteúdo quando a referência guardada permanece intacta. A referência está na mesma base que os dados. Não é uma assinatura nem representa uma revisão externa do recurso.

## Limites e provas

O parâmetro --papel seleciona uma identidade de demonstração. O controlo local não autentica pessoas. Os parâmetros iniciais são --segundos 3600, --leituras 8, --iteracoes 5 e --tentativas 2. O relógio é verificado no processamento de comandos. O número de leituras é o orçamento de utilização e cada versão conta como uma iteração. As cópias de trabalho e os comandos devem usar apenas dados fictícios. A filtragem por padrões não protege todos os dados pessoais. Quem controlar o ficheiro local pode contornar as restrições de escrita da aplicação.

Cada execução de evidencias contém comandos.txt, ambiente.md, estado.json, registo.jsonl, verificacao.md e resumo.md. Executar os comandos de cada pasta numa base nova. Em verificacao.md, ! significa que o código 1 é o resultado esperado. O ficheiro fontes.sha256 cobre os módulos, os exemplos, os testes e o executor indicados nas suas linhas.

Consultar [resultados da série](evidencias/resultados.json) e [rastreabilidade técnica](docs/rastreabilidade.md).

## Extensão de generalização

O perfil por omissão é `generico`. Uma Issue estruturada pode incluir `pergunta` para indicar uma clarificação necessária; sem esse campo, segue diretamente para planeamento. O perfil explícito `recuperacao_acesso` conserva os ensaios do Anexo A, com a validação de duração. O simulador não infere autonomamente perguntas. O plano genérico continua a ser um esqueleto determinístico, não uma análise de impacto real.

```sh
python -B -m unittest discover -s testes -p test_generalizacao.py -v
python -B -m agentic_software_factory.cli --db ordenacao.sqlite submeter --issue exemplos/issue202.json
python -B -m agentic_software_factory.cli --db ordenacao.sqlite responder "Sem classificação: prioridade mínima"
python -B -m agentic_software_factory.cli --db ordenacao.sqlite aprovar --versao 1
```

As evidências distribuídas foram produzidas antes desta extensão. O manifesto antigo não deve ser interpretado como prova da versão alterada. Para verificar a nova versão, gerar uma série nova com `correr_ensaios.py --saida saida/generalizacao` e verificar essa pasta. Os testes novos complementam a série histórica; não provam execução de alterações por A3/A4/A5.

Validação local do commit a530738: CPython 3.13.5 e SQLite 3.46.1. Os 40 testes passaram. A repetição da série original (16 execuções) produziu 355 eventos e 194 verificações, confirmados pelo verificador independente. Os ficheiros de código modificados ensaiados correspondem aos blobs do commit. Os resultados novos completos são distribuídos na entrega complementar; para os reproduzir a partir desta branch, usar os comandos acima.
