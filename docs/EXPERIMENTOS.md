# Experimentos

## Executar

São necessários g++, make, Python 3 e Matplotlib. A partir da raiz do projeto, execute o alvo de experimentos.

```sh
make experiments
```

O alvo gera a carga padrão, executa a baseline e a matriz paginada, valida os resultados e grava `results/matriz.csv`. Depois gera sete gráficos, cada um em PNG e PDF, em `results/figuras/`.

Para uma conferência reduzida, execute `make experiments_quick`. Esse alvo usa 16 configurações paginadas e a baseline e grava em `build/experimentos_rapidos/`. `make test_experiments` verifica o conjunto de parâmetros da matriz completa, a retomada, a repetição byte a byte, a geração das figuras e a rejeição de um resumo adulterado. `make test` executa os testes gerais do simulador.

## Configuração da matriz

| Parâmetro | Valores |
| --- | --- |
| Escalonamento | FCFS, SJN, Round Robin e Prioridade |
| Núcleos | 1, 2, 4 e 8 |
| Substituição | FIFO e LRU |
| Frames | 4, 8 e 32 |
| Modo não preemptivo | Quantum registrado como 1, sem efeito no escalonamento |
| Modo preemptivo | Quantum de 4, 16 e 64 ciclos |
| Troca de contexto | 2 ciclos |
| Offset | 4 bits |
| Contenção de barramento | Desligada |
| Carga | 24 jobs na ordem do manifesto, semente 42 |

A matriz tem 4 políticas × 4 quantidades de núcleos × 2 substituições × 3 quantidades de frames × (1 configuração não preemptiva + 3 preemptivas) = 384 execuções paginadas. A linha da baseline completa as 385 linhas de dados do consolidado.

O executor confere o hash de cada job e a equivalência das cópias da baseline antes de executar. A semente do manifesto é passada à CLI por `--seed` e gravada em `config.json`. O parâmetro registra a origem da carga, que já está materializada em arquivos.

## Pastas, retomada e validação

Os resultados paginados ficam em `results/execucoes/<id>/`. Cada pasta contém os seis arquivos da Fase 6, a saída terminal em `terminal.txt` e os metadados em `experimento.json`. A baseline fica em `results/baseline/<id>/`, com saída terminal, contadores por processo, resumo e metadados.

O identificador experimental usa os primeiros 20 caracteres do SHA-256 da configuração, manifesto e hash SHA-256 do executável. Isso distingue dois binários compilados com alterações locais, mesmo que tenham o mesmo commit base. O identificador experimental da pasta externa e o identificador emitido pelo Logger em terminal.txt atendem a essas duas formas de identificação.

Cada execução usa uma pasta de trabalho temporária. O executor valida os seis relatórios, verifica que os 24 PIDs finalizaram e compara os registradores, PC, IR e instruções com o manifesto. Para a saída multicore, a ordem de HALTs dos eventos relaciona os estados finais da CPU aos jobs.

A publicação ocorre quando os arquivos estão completos. Uma interrupção pode ser retomada com o mesmo comando. Pastas já publicadas passam novamente pela validação antes de serem reutilizadas. O consolidado só é substituído depois de todas as execuções selecionadas terminarem.

Para executar novamente a matriz e comparar os arquivos de cada execução com os publicados, use o comando abaixo. A comparação inclui JSONs, CSVs e saída terminal.

```sh
python3 scripts/rodar_experimentos.py --refazer
```

Também é possível especificar `--manifesto` e `--saida`. A opção `--rapido` seleciona o subconjunto reduzido, mantendo as quatro políticas e os dois modos, com um e dois núcleos, oito frames, FIFO e quantum 16 no modo preemptivo.

## Comparações e unidades

A baseline executa as cópias sem diretivas de prioridade e burst. O executor mede os acessos e ciclos efetivamente publicados pelo binário, verifica esses valores contra o manifesto e reconstrói o escalonamento sequencial com todos os jobs prontos no ciclo zero. Cada PID espera a soma da execução dos anteriores. A preparação é 50 ciclos por job e aparece separadamente.

A coluna `ganho_vs_baseline` divide o makespan da baseline pelo makespan da execução paginada. A coluna `ganho_vs_1_nucleo` divide o makespan paginado de um núcleo pelo makespan com N núcleos, mantendo política, modo, frames, substituição, quantum e custos iguais. Um valor maior que 1 indica redução de tempo. Um valor menor que 1 indica aumento de tempo.

A baseline histórica e a execução paginada têm custos de memória diferentes. A paginação começa por demanda e pode repetir acessos após uma falta. O controle com um núcleo permite avaliar o efeito de aumentar os núcleos sob o mesmo modelo de memória.

O consolidado contém parâmetros, semente, referência da pasta, resumo da Fase 6, execução total, as três causas de stall, hits, acessos, substituições, taxa de falta e eficiência média dos núcleos. Throughput é registrado em jobs por ciclo e por mil ciclos. Razões e taxas são frações. Os gráficos usam os campos publicados na matriz.

## Figuras geradas

- `makespan`, `espera` e `throughput` mostram o modo não preemptivo, com um painel por política, curvas por substituição e quantidade de frames e uma referência da baseline histórica.
- `ganho_baseline` e `ganho_multicore` mostram as duas definições de ganho no modo não preemptivo.
- `faltas` compara FIFO e LRU conforme os frames, usando o maior número de núcleos da matriz e modo não preemptivo.
- `quantum` mostra Round Robin preemptivo, oito frames e o maior número de núcleos, com uma curva por substituição.

Para regenerar as figuras do consolidado existente, execute `make plots`. Os PDFs omitem datas de criação e modificação. A reprodução das figuras pressupõe a mesma versão de Matplotlib. As fórmulas e a conferência manual do lote pequeno estão em [METRICAS.md](METRICAS.md).

## Versão publicada

O repositório guarda `results/matriz.csv` e os 14 arquivos em `results/figuras/`.
As pastas detalhadas e as execuções avulsas são ignoradas e podem ser regeneradas
com `make experiments`. As pastas locais já existentes são preservadas.

`docs/REVISAO_EXPERIMENTOS` contém a revisão base do código usado na entrega.
Ao executar `make experiments` ou `make experiments_quick`, o Makefile utiliza
essa revisão no logger. Assim, o commit posterior que acrescenta o consolidado
e as figuras mantém a mesma identificação do código experimental.

`docs/REPRODUCAO.json` registra as versões, hashes e resultado da conferência
da entrega. A repetição byte a byte usa o mesmo ambiente e a revisão registrada.
Uma mudança de compilador pode mudar o hash do executável e os IDs, mesmo com
resultados numéricos iguais. Ao mudar o código experimental, atualize a revisão
registrada e refaça a validação.
