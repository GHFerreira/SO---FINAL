# Métricas do simulador

O relógio mede ciclos simulados. A preparação custa 50 ciclos de disco por job admitido. Depois da preparação, todos os processos estão prontos e o escalonamento começa no ciclo zero. Um arquivo ignorado pelo carregador pode aparecer na configuração sem receber uma linha em processos.csv.

## Arquivos de uma execução

| Arquivo | Unidade de observação | Conteúdo |
| --- | --- | --- |
| `config.json` | Lote | Núcleos, política, modo, quantum, custo de contexto, paginação, contenção, custos de RAM e disco, revisão base e carga ordenada. Cada entrada da carga possui nome e hash do conteúdo. A opção `--seed` registra a semente da carga. Quando omitida, a semente é nula. |
| `eventos.csv` | Ponto ou intervalo de um núcleo | `ciclo,fim,core,pid,evento`. Núcleos começam em 0. PID 0 indica ociosidade. |
| `processos.csv` | PID admitido | Nome, prioridade, burst estimado em instruções, fim, retorno, espera, execução, causas de stall, trocas recebidas, faltas e estado final. |
| `nucleos.csv` | Núcleo configurado | Ciclos de execução, stall, contexto e ociosidade, utilização e eficiência. Inclui núcleos ociosos durante todo o lote. |
| `memoria.csv` | PID e linha `TOTAL` | Tentativas de tradução, hits, faltas, substituições e taxa de falta. |
| `resumo.csv` | Lote | Admitidos, concluídos, preparação, makespan, tempo total, médias de espera, retorno e utilização, throughput nas duas escalas e faltas totais. |

### Como ler os eventos

O intervalo `[ciclo, fim)` tem duração `fim − ciclo`. Os intervalos de um mesmo núcleo cobrem o escalonamento sem lacunas ou sobreposição. Núcleos diferentes podem trabalhar no mesmo ciclo. O arquivo é ordenado pelo início e mantém a ordem de registro nos empates.

| Evento | Interpretação |
| --- | --- |
| `DISPATCH`, `CTX_RESTORE` | Seleção do PID para o núcleo e restauração do contexto. Podem ocorrer em ciclos diferentes quando a troca tem custo. |
| `PREEMPT`, `CTX_SAVE` | Interrupção ao fim de uma instrução e salvamento do contexto. |
| `FAULT`, `EVICT` | Falta e eventual substituição detectadas no início do passo. O PID identifica quem solicitou a página. |
| `HALT`, `ABORT` | Término normal ou aborto. Os eventos pontuais têm duração zero. |
| `EXEC`, `CONTEXTO`, `OCIOSO` | Intervalos de execução útil, troca de PID e ociosidade. |
| `STALL_FALTA_PAGINA` | Espera do solicitante pelo carregamento de uma página. Cada falta custa 50 ciclos. |
| `STALL_MMU` | O núcleo está pronto para iniciar um passo e aguarda o núcleo que detém a MMU concluir a repetição da instrução. |
| `STALL_BARRAMENTO` | O núcleo tem um acesso pendente e outro núcleo recebeu o barramento naquele ciclo. |

### Fórmulas

- **Processo.** `retorno = fim − chegada`, com chegada zero. `exec` soma os ciclos de RAM do passo, inclusive os acessos bem-sucedidos de tentativas que depois encontram uma falta. `stall = stall_falta + stall_mmu + stall_barramento`. A espera é `retorno − exec − stall` e inclui o custo de contexto do despacho. Uma troca conta para o PID que entra quando muda o PID do núcleo, mesmo com custo zero. O primeiro despacho é gratuito.
- **Núcleo.** `ocupado = exec + stall + contexto`. Deve valer `ocupado + ocioso = makespan` em cada núcleo. Utilização é `ocupado / makespan`. Eficiência é `exec / ocupado`. Ambas são frações no CSV. Para exibir porcentagem, multiplique por 100.
- **Memória.** `acessos = hits + faltas`. Uma repetição pode produzir novos acessos. `taxa_falta = faltas / acessos`. A taxa total usa a soma das faltas dividida pela soma dos acessos. A substituição é contada para o solicitante e pode atingir um frame de outro PID.
- **Lote.** O makespan é o ciclo do último término, inclusive se for um aborto. `tempo_total = preparacao + makespan`. Espera e retorno médios incluem todos os admitidos. Utilização média inclui todos os núcleos configurados. `throughput = número de HALTs / makespan` em jobs por ciclo. A coluna por mil ciclos multiplica esse valor por 1.000. Divisões com denominador zero produzem zero.
- **Terminal.** O campo `CLOCK TOTAL DESTE JOB` soma carga, execução e stall daquele PID. O retorno do mesmo PID começa após a preparação e inclui sua espera. Para comparar o tempo transcorrido entre lotes multicore, use o makespan ou o tempo total conforme a comparação inclua a preparação.

## Conferência manual do lote padrão

Com FCFS, um núcleo, oito frames, FIFO e páginas de 16 palavras, cada job sofre uma falta. A execução segue a ordem dos arquivos.

| PID | Intervalo atribuído | Execução | Stall | Espera | Retorno |
| --- | --- | ---: | ---: | ---: | ---: |
| 1 (soma) | [0, 58) | 8 | 50 | 0 | 58 |
| 2 (vetor) | [58, 117) | 9 | 50 | 58 | 117 |
| 3 (loop) | [117, 190) | 23 | 50 | 117 | 190 |

O núcleo acumula 40 ciclos úteis e 150 de stall. O makespan é 190 e o tempo total é 340, incluindo 150 de preparação. A utilização é 190/190 = 100% e a eficiência é 40/190 ≈ 21,05%. A espera média é 175/3 ≈ 58,33 ciclos e o retorno médio é 365/3 ≈ 121,67 ciclos. O throughput é 3.000/190 ≈ 15,79 jobs por mil ciclos. As três faltas em 43 tentativas correspondem a 6,98%.

Com o mesmo lote em dois núcleos, dois frames, LRU e dois bits de offset, o PID 2 sofre nove faltas. Seus 1.328 ciclos de stall se dividem em 450 por faltas próprias e 878 aguardando a MMU. Os três jobs concluem no ciclo 1.442, com 28 faltas e 26 substituições no total.

## Reproduzir no WSL

A partir da raiz, execute `make && make run`. Passe a pasta impressa na linha `Resultados em` ao comando abaixo, substituindo `ID` pelo identificador real.

```sh
python3 scripts/validar_metricas.py results/ID
```

Para o segundo cenário, execute `./simulador --cores 2 --bits-offset 2 --frames 2 --replacement lru` e confira a pasta desse lote com o mesmo comando. O verificador reconstrói os tempos, totais e médias pelos eventos e usa a configuração para o número de núcleos, a carga e os custos. Exige igualdade para inteiros e tolerância relativa de 1e-10 para frações gravadas com 12 algarismos significativos.

Um passo abortado pode ter feito uma leitura antes de lançar a exceção, sem devolver a duração à CPU. Nesse caso, o número exato de hits do PID vem da MMU. O verificador confere as somas e a taxa de falta desse PID usando o valor de hits publicado. Para os PIDs finalizados normalmente, o número de hits também é reconstruído pela duração de EXEC (um ciclo por acesso).

`make test_logger` gera lotes temporários e testa o verificador, incluindo um resumo adulterado que deve ser rejeitado. `make test` executa a suíte completa.
