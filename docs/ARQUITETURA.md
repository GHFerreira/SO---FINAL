# Arquitetura do simulador multicore

O executável simula núcleos de uma CPU RISC de 16 bits em uma única thread. Cada núcleo tem CPU e registradores próprios. Os processos compartilham a fila de prontos, a RAM física, a MMU paginada e o relógio da simulação.

```mermaid
flowchart TD
    CLI["main e Config"] --> S["Simulador"]
    Jobs["Arquivos dos jobs"] --> P["JobParser"]
    P --> S
    S --> F["Fila de índices de PCB"]
    F --> E["Escalonador"]
    E --> S
    S --> N["Núcleos e CPUs"]
    N --> M["MMUPaginada"]
    M --> R["Memoria e frames compartilhados"]
    M --> V["FIFO ou LRU"]
    S --> T["ResultadoSimulacao: PCBs, contadores e eventos"]
    T --> L["Logger"]
    L --> A["results/ID: JSON e CSVs"]
```

## Admissão e despacho

`main.cpp` lê a configuração, escolhe os três arquivos de referência quando a CLI não recebe jobs e chama `Simulador::executarLote`. O parser extrai instruções, variáveis, prioridade e burst. Durante a preparação, o simulador monta a imagem lógica de cada job aceito, registra essa imagem na MMU e cria o PCB. O PID é a posição do arquivo no lote, começando em 1. O PC inicial é zero. A fila fica disponível no ciclo zero do escalonamento.

No despacho, a política escolhe um índice de PCB entre os prontos. O simulador restaura R0–R7, PC e IR na CPU do núcleo. Uma troca para outro PID no mesmo núcleo pode custar `--ctx-cost` ciclos. Ao concluir um passo, o motor salva o contexto no PCB e decide se o processo terminou, continua ou volta ao fim da fila.

| Política | Escolha entre os prontos |
| --- | --- |
| FCFS | Primeiro da fila. No modo preemptivo, uma interrupção devolve o PID ao fim. |
| SJN | Menor burst restante, calculado por `max(0, burst estimado − instruções concluídas)`. Desempate pelo menor PID. |
| Round Robin | Primeiro da fila. Com preempção, alterna por quantum. Sem preempção, executa até o término. |
| Prioridade | Menor prioridade numérica, com desempate pelo menor PID. |

O burst vem da diretiva `.burst` ou da quantidade de instruções do arquivo. A prioridade padrão é zero. No modo preemptivo, o quantum conta ciclos de execução. A verificação ocorre na fronteira de uma instrução concluída, com outro processo pronto. Um LOAD ou STORE pode ultrapassar o quantum.

## Tempo, paginação e concorrência

1. O motor despacha núcleos livres e inicia os passos prontos em ordem crescente de núcleo. A CPU busca e executa uma instrução usando endereços lógicos e o PID atual.
2. A MMU separa o endereço em `página = endereço >> b` e `offset = endereço & ((1 << b) − 1)`, com `b` entre 1 e 8. A tabela é individual por PID. Os frames começam na palavra 512, após a região do SO. FIFO escolhe o frame residente mais antigo e LRU escolhe o acessado há mais tempo.
3. Na falta, a MMU carrega imediatamente a página da imagem lógica, gravando a vítima de volta se estiver suja. O acesso que falhou fica pendente de repetição. A unidade de controle restaura o PC da instrução. O núcleo permanece com o processo durante o stall de 50 ciclos e detém a MMU até terminar a instrução repetida. Passos de outros núcleos já iniciados podem terminar. Novos passos que precisam da MMU aguardam.
4. O motor avança o relógio até o próximo evento. Com `--bus-contention`, o barramento concede um acesso de RAM por ciclo, em rodízio entre solicitações pendentes. O modelo executa a instrução funcionalmente no início do passo e agenda sua duração a partir da contagem de acessos. Essa escolha explica por que FAULT pode estar no início de um passo e o intervalo de stall começar depois dos acessos já efetuados.
5. No término de um evento, o motor atualiza o PCB e libera ou mantém o núcleo. O lote termina quando cada processo admitido finaliza ou aborta. Como vários núcleos podem avançar no mesmo intervalo, seus ciclos ocupados podem somar mais que o makespan.

O padrão da CLI é um núcleo, FCFS não preemptivo, quantum 1, troca de custo zero, quatro bits de offset, oito frames, FIFO e contenção de barramento desligada. A baseline histórica e os testes com MMU base-limite preservam referências das fases anteriores. A execução paginada acrescenta o custo das faltas e das repetições.

## Da simulação aos relatórios

O motor registra despachos, preempções, términos, faltas, substituições e intervalos de uso de cada núcleo. Ao final, ordena os eventos por ciclo, preservando a ordem de registro nos empates. Os contadores dos PCBs e dos núcleos alimentam os relatórios agregados. O validador em Python percorre os eventos para conferir esses agregados por outro caminho.

O Logger recebe a configuração, a lista de arquivos em ordem e o resultado do lote. O identificador da pasta é um hash FNV-1a de 64 bits da configuração serializada, incluindo revisão base do build, nomes e hashes dos jobs. O Makefile obtém o commit por Git. Alterações locais ainda sem commit não recebem uma revisão própria. O Logger prepara os seis arquivos em uma pasta temporária e publica o conjunto por renomeação. Se a pasta de destino já existir, verifica se os arquivos são idênticos antes de reutilizá-la.

As fórmulas, unidades, dois exemplos numéricos e comandos de conferência estão em [Métricas do simulador](METRICAS.md).
