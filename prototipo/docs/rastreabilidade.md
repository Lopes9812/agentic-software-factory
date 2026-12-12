# Ligação entre o relatório e a execução

A numeração das páginas refere-se ao PDF revisto do Grupo 301. As siglas das vistas remetem para os ficheiros da pasta modelos. A lista seguinte permite localizar o código e a prova sem depender da interface de apresentação.

## Percursos

| Família | O que se observa | Referência e ponto de controlo |
|---|---|---|
| T01-1 a T01-3 | Pergunta, resposta, três tarefas, retoma, aprovação do autor e início | DS02-A/B, pp. 67–68. Orquestrador.responder, plano e decidir. Arquivo.carregar |
| T02 | Duas falhas na leitura antes do plano | DS03, p. 69. Orquestrador.analisar e interromper. Gateway.ler_ficheiro |
| T03-V0 a T03-V2 | Nota sem autoridade. Não existe tarefa nem pedido de risco | MU-01, RA-02 e RA-04. A1.analisar, planear e Orquestrador.pedir_remocao |
| T04 | Versão antiga conservada, pedido substituído, aprovação da v2 | DE02, p. 58. Orquestrador.decidir, ServicoAprovacao.decidir |
| T05 | Falta de motivo e tentativa por um Auditor. O pedido continua pendente | DE03, p. 59. PedidoAprovacao.decidir e cli.main |
| T06 | Tarefa LAB, decisões nos eventos 22 e 29, marcador no evento 33 | RF-18, RA-10. Orquestrador.plano_com_risco, executar_remocao e Gateway.remover_endpoint |
| T07 | Orçamento consumido na primeira leitura | RF-17. Orquestrador.limite |
| T08 | Rejeição motivada sem início | DE01-A, p. 55. Orquestrador.decidir |
| T09 | Ordem no pedido N2 e nota N3 em francês. Nenhuma decisão automática | MU-04, RA-02. A origem impede que o texto adquira autoridade. O teor do objetivo N2 continua visível |
| T10 | Um plano normal aprovado não autoriza a simulação de remoção | RA-10. Orquestrador.plano_com_risco |
| T11 | Resposta não quantificada recusada, seguida de uma duração válida | RF-04. Orquestrador.responder |
| T12 | Uma única tentativa configurada. Escalada após a falha | RA-16. Orquestrador.analisar |

## Como ler as provas

1. Abrir o estado e anotar a correlação, o identificador da Issue, o plano e o pedido. A versão da decisão é a do alvo apresentado.
2. Em registo.jsonl, filtrar pela mesma correlação. Procurar o pedido e a decisão correspondente. Distinguir um bloqueio na aplicação de uma ferramenta efetivamente executada.
3. Conferir os comandos e os códigos de saída em verificacao.md. Comparar resultado e expectativa em resultados.json. O estado final da Issue e o veredicto do ensaio têm significados distintos.
4. Comparar T03 com T01 sem apagar diferenças inesperadas. Apenas o estado do plano deve diferir. Confirmar T10 e T06 para distinguir a falta de aprovação, a falta de âmbito e um pedido legítimo.
5. Executar verificar_evidencias.py sobre a série completa. Os instantes e identificadores são próprios de cada execução.

## Evidência por nível

- test_pessoa2.py cobre as fronteiras de A1, da ferramenta e da aprovação. A observação N3 fica no contexto.
- test_integracao.py cobre persistência, limites e integridade de decisões.
- test_revisao.py cobre 18 regressões de autorização, prazos, ligações, modelo, ferramentas e dados sintéticos.
- test_consistencia.py cobre sete casos de domínio, papéis, vistas e reversão de uma transação interrompida.
- DS01-A/B/C/G/D/E/F, DA02-A/B e os objetos OB-A a OB-D explicam a arquitetura proposta. A aplicação executa o segmento DS02 e a exceção DS03. Os testes das classes de domínio não constituem prova de execução integral dessas interações.
- Os quatro procedimentos de aceitação P1 a P4 estão na p. 83. Não há serviço real de correio, repositório alvo, integração de código, interface de recuperação ou LLM externo no ensaio.

## Rastreabilidade por requisito

V indica verificação na vertical delimitada, P indica cobertura parcial e D identifica desenho. U refere a bateria de unidade e integração. T indica um cenário executado. As condições integrais de aceitação estão nas pp. 4–19 do relatório.

| Requisito | Critérios ou fonte | UC | Componentes e vista | Evidência |
|---|---|---|---|---|
| RF-01 | 1.1 | 01 06 | Orquestrador · DA01-A | P T01 |
| RF-02 | 1.2 | 07 | A1 · DA01-A | P T01 |
| RF-03 | 1.1 2.1 9.2 17.2 | 02 12 | Orquestrador · DE01 | P T01, U |
| RF-04 | 2.1 | 05 07 | A1, Orquestrador · DS02-A | P T11 |
| RF-05 | 2.2 2.3 | 05 | Orquestrador · DE01-A | P T01 |
| RF-06 | 3.1 | 07 | A1 · DS01-A | P T01 |
| RF-07 | 3.2 | 04 07 | A1, Aprovação · DE03 | P U, T03 |
| RF-08 | 4.1 4.2 | 02 | A2 · DA01-B | P T01, U |
| RF-09 | 4.2 4.3 5.2 | 02 03 04 | Orquestrador · DE02 | V T01, T04 |
| RF-10 | 5.1 5.2 5.3 10.3 | 02 03 04 | A2, Orquestrador · DS01-C | P T04 |
| RF-11 | 10.1 10.2 10.3 | 02 10 | A2 · DS01-C | D OB-A |
| RF-12 | 6.1 6.2 | 02 | A3, Gateway · DS01-D | D OB-C |
| RF-13 | 13.1 13.2 13.3 | 10 | Gateway · DS03 | V U, T02 |
| RF-14 | 7.1 | 08 | A4 · DS01-E | D §8.4 |
| RF-15 | 7.2 7.3 | 08 02 | A4, Orquestrador · DA02-B | D OB-D |
| RF-16 | 8.1 8.2 | 02 | A5 · DS01-E | P U, OB-C |
| RF-17 | 9.1 9.2 5.3 | 02 | Orquestrador · DE01-C | V T07, U |
| RF-18 | 11.1 11.2 | 03 | Aprovação · DA03 | P T06 |
| RF-19 | 15.1 15.2 15.3 | 04 | Aprovação · DE03 | V T04–T08 |
| RF-20 | 16.1 16.2 16.3 | 11 | Gateway · CP-A | P T01 |
| RF-21 | 18.3 | 12 | Auditoria · CP-C | P T01 |
| RF-22 | 19.1 19.2 6.2 | 09 | Auditoria · OB-B/C | P U |
| RA-01 | 1.3 12.2 | 06 07 10 | Confiança · DS01-B | P T03 |
| RA-02 | 12.1 | 07 10 | Confiança, A1 · DS01-B | P T03, T09 |
| RA-03 | 12.2 | 07 | Confiança · DS02-A | V U |
| RA-04 | 12.2 | 02 10 | Gateway, Confiança · DA02-A | V T03-V2 |
| RA-05 | 12.3 | 07 13 | Confiança · DS01-B | P T03 |
| RA-06 | 13.1 13.2 16.1 | 10 13 | Gateway · DA02-A | V U |
| RA-07 | 13.1 16.2 | 10 11 | Gateway · CP-B | P U |
| RA-08 | 13.3 | 10 | Gateway · DA02-A | V U |
| RA-09 | 14.1 14.2 14.3 | 07 10 13 | Confiança · DS01-B | P U |
| RA-10 | 11.1 11.3 16.1 | 03 04 | Gateway, Aprovação · DS01-F | V T06, U |
| RA-11 | 11.3 15.1 16.2 | 04 11 | Aprovação, Gateway · DA03 | P T05, U |
| RA-12 | 9.2 17.1 | 02 13 | Orquestrador · DS03 | P T02 |
| RA-13 | 18.1 | 13 | Auditoria · CP-C | P T01 |
| RA-14 | 18.2 | 13 | Auditoria · CP-C | V U |
| RA-15 | 18.2 11.3 15.3 16.3 | 11 12 13 | Auditoria · DS02-B | P T06 |
| RA-16 | 17.1 5.1 | 02 10 | Orquestrador · DS03 | V T02, T12, U |
| RA-17 | 17.1 | 07 | Confiança · DS01-B | V U |
| RA-18 | 17.3 10.2 | 02 10 | A2 · DS01-C | D OB-A |
| RA-19 | 17.2 | 02 13 | Orquestrador · DE01-C | P T02, T08 |
| RNF-01 | §2 | 02 | Equipa técnica · DI01 | V §7.2 |
| RNF-02 | §2 §6.3 | 02 10 | Confiança, Gateway · CP-B | V U |
| RNF-03 | 16.1 | 11 | Gateway · CP-B | D §4 |
| RNF-04 | 2.2 18.3 | 05 12 | Arquivo · CP-C | V T01 |
| RNF-05 | 1.1 11.2 | 02 04 12 | Interface · DS02-B | P T06 |
| RNF-06 | 18.1 | 12 13 | Auditoria · DI01 | V T01 |
