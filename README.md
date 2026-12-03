# Simulador multicore RISC de 16 bits
![C++](https://img.shields.io/badge/Linguagem-C++-green.svg)
![Make](https://img.shields.io/badge/Compilacao-Make-orange)
  


--- 

Simulador de uma máquina **RISC de 16 bits**, desenvolvido em **C++17**
para a disciplina de Sistemas Operacionais.

O projeto implementa uma CPU modular, memória RAM, processamento em lote
(*batch*), loader, clock, métricas e execução de programas em Assembly.
O motor multicore usa um laço determinístico em uma única thread hospedeira,
com fila de prontos e memória física compartilhadas.

### Características

-   Arquitetura RISC de 16 bits
-   8 registradores gerais (`R0`--`R7`)
-   Registradores `PC` e `IR`
-   Memória de 65.536 palavras de 16 bits
    -   Área protegida do sistema: `0x0000`--`0x01FF`
    -   Área de usuário a partir de `0x0200`
-   Número configurável de núcleos e PC lógico iniciado em zero
-   FCFS, SJN, Round Robin e Prioridade, com modos preemptivo e não preemptivo
-   Quantum e custo de troca de contexto configuráveis
-   Paginação com tabelas por processo, frames compartilhados e FIFO ou LRU
-   Faltas de página com stall de 50 ciclos e contenção opcional de barramento
-   Simulação de clock e acessos à RAM/disco
-   Geração de métricas em `output.dat`
-   Eventos e relatórios CSV por execução, consolidação e gráficos reproduzíveis

### Documentação

- [Manual da Máquina — Assembly](docs/SO_ManualAssembly.pdf)
- [Arquitetura atual](docs/ARQUITETURA.md)
- [Definições das métricas](docs/METRICAS.md)
- [Matriz experimental e reprodução](docs/EXPERIMENTOS.md)
- [Resultados consolidados](results/matriz.csv)
- [Gráficos PNG e PDF](results/figuras/)


##  Estrutura

``` text
.
├── docs/           # Documentação
├── loader/         # Batch, clock, parser, métricas e relatório
├── src/
│   ├── cpu/        # CPU, ULA, controle e registradores
│   ├── memoria.*   # Memória física
│   ├── mmu.*       # Tradução e paginação
│   └── so.*        # Sistema
├── tests/          # Testes
├── baseline/       # Executável histórico Linux x86_64
├── scripts/        # Geração, experimentos, gráficos e validação
├── workloads/      # 24 jobs, cópias da baseline e manifesto
├── results/        # Matriz e figuras versionadas; detalhes gerados localmente
├── main.cpp
├── Makefile
├── output.dat
└── simulador
```


## Instruções

| Instrução | Opcode | Descrição |
| --- | --- | --- |
| `LOAD` | `0x1` | Carrega da memória |
| `ADD` | `0x2` | Soma |
| `STORE` | `0x3` | Armazena na memória |
| `SUB` | `0x4` | Subtração |
| `AND` | `0x5` | AND bit a bit |
| `OR` | `0x6` | OR bit a bit |
| `BEQ` | `0x7` | Desvio condicional |
| `JUMP` | `0x8` | Salto incondicional |
| `HALT` | `0xF` | Finaliza o Job |


## Execução
Este projeto utiliza o **Make** para gerenciar o fluxo de build e testes.

O ambiente de referência é Linux x86_64 no WSL. A baseline preservada é um
executável Linux x86_64. São necessários Git, g++ com C++17, Make, Python 3
e Matplotlib. No Ubuntu, as dependências podem ser instaladas com os comandos abaixo.

```sh
sudo apt update
sudo apt install git g++ make python3 python3-matplotlib
git clone https://github.com/GHFerreira/SO---FINAL.git
cd SO---FINAL
make
make run
make test
```

O lote padrão tem três jobs, 150 ciclos de preparação e makespan de 190 ciclos
na configuração inicial paginada, totalizando 340 ciclos. Os resultados individuais
com carga e uma falta de página são 108, 109 e 123 ciclos.

### Compilar

``` bash
make
```

### Executar

``` bash
make run
```

Para escolher os parâmetros e os jobs, use a CLI.

```sh
./simulador --help
./simulador --cores 4 --policy rr --mode preemptive --quantum 16 --ctx-cost 2 --frames 32 --replacement lru tests/job1_soma.txt tests/job2_vetor.txt tests/job3_loop.txt
```

Cada execução imprime a pasta de seus seis relatórios em `results/`.

### Testes
Para executar toda a suíte de testes:
``` bash
make test
```

Para executar testes de módulos específicos:
``` bash
make test_ula
make test_registers
make test_control_unit
make test_cpu
make test_memoria
make test_cpu_memoria
```

### Limpar
Para remover arquivos compilados e temporários:
``` bash
make clean
```

Para consultar todos os comandos disponíveis:

``` bash
make help
```

## Experimentos reproduzíveis

```sh
make workloads
make experiments_quick
make experiments
```

O primeiro comando gera os 24 jobs com semente 42. O segundo verifica uma matriz
reduzida em `build/`. O terceiro executa a baseline e as 384 configurações
paginadas aprovadas, valida os resultados e gera `results/matriz.csv` e
os 14 arquivos de figuras. A matriz usa quatro políticas, dois modos, até oito
núcleos, FIFO/LRU, 4/8/32 frames e quantum 4/16/64 no modo preemptivo.

O Git guarda o consolidado e as figuras. Os relatórios detalhados em
`results/execucoes/`, `results/baseline/` e pastas avulsas de execução são
gerados localmente e ignorados. O executor verifica as pastas completas antes
de reutilizá-las em uma retomada.

`docs/REVISAO_EXPERIMENTOS` registra o commit base do código da entrega.
Os alvos `experiments` e `experiments_quick` usam essa revisão na compilação do
logger, permitindo reproduzir os identificadores após o commit dos resultados.
As versões e os hashes de referência ficam em `docs/REPRODUCAO.json`.
Com outro compilador, os hashes dos binários e os identificadores podem mudar.

Para repetir a matriz sem reutilizar as execuções e comparar todos os relatórios,
compile com a revisão registrada e execute o comando de conferência.

```sh
make REVISAO="$(cat docs/REVISAO_EXPERIMENTOS)"
python3 scripts/rodar_experimentos.py --refazer
make plots
```

As instruções completas e as duas definições de ganho estão em
[EXPERIMENTOS.md](docs/EXPERIMENTOS.md).

## Jobs

Os programas executados pelo simulador são representados por arquivos .txt compostos por instruções hexadecimais de 16 bits. Os endereços de código e dados são lógicos e começam em zero. A MMU traduz esses endereços para os frames físicos após a área reservada do SO.

Exemplo:

``` text
100A
110B
2201
320C
F000

.data
0A 0005
0B 0007
0C 0000
```

As diretivas opcionais `.priority N` e `.burst N` informam prioridade e
estimativa de instruções. Menor prioridade numérica tem precedência. O burst
omitido assume a quantidade de instruções do arquivo. A carga gerada registra
a quantidade dinâmica esperada, incluindo repetições dos laços.

Consulte o [Manual da Máquina --- Assembly](docs/SO_ManualAssembly.pdf)
para o formato completo dos programas e a codificação das instruções.

## Colaboradores

A revisão do enunciado em `SO - FINAL.pdf` confirmou os requisitos técnicos de
lote estático, núcleos com memória compartilhada, endereço dividido em bloco e
deslocamento, FIFO/LRU, quatro escalonadores, dois modos e registros de métricas.
O objetivo usa o termo memória segmentada, enquanto os critérios descrevem
fatiamento em bloco e deslocamento com substituição. O modelo implementado é
paginação e está explicado em `docs/ARQUITETURA.md`.

A entrega oficial também exige artigo IEEE com arquitetura, decisões,
metodologia, fluxogramas dos módulos, pseudocódigos dos escalonadores e
discussão dos gráficos multicore versus baseline. O artigo, o link público e
as instruções de compilação na introdução devem ser entregues pelo AVA.
O artigo e a submissão ao AVA ainda precisam ser concluídos.

 ![Contributors](https://readme-contribs.as93.net/contributors/msjujubr/OperationalSystem)


------------------------------------------------------------------------
