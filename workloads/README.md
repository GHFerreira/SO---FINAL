# Carga de referência

Execute `make workloads` na raiz do projeto para gerar a carga com semente 42. O gerador cria 24 programas e suas cópias para a baseline. Um manifesto JSON registra a semente, a ordem de execução, os perfis, as prioridades, o hash SHA-256 de cada job e os resultados esperados.

| Perfil | Quantidade | Corpo do laço |
| --- | --- | --- |
| Cálculo | 8 | Oito somas antes de armazenar o acumulador. |
| Memória local | 8 | Leitura, escrita e soma para cada endereço de E4 a E7. Os dados ficam na mesma página de 16 palavras. |
| Memória dispersa | 8 | Leitura, escrita e soma nos endereços 40, 60, 80 e A0. Os dados ficam em páginas diferentes. |

Os endereços desta tabela são hexadecimais. Todos os programas mantêm zero, um, contador e acumulador em E0 a E3. O código termina antes de 40, permitindo usar os mesmos endereços nas duas versões do simulador.

Cada perfil tem três jobs curtos, três médios e dois longos. Os curtos repetem o laço de 2 a 5 vezes, os médios de 10 a 18 e os longos de 30 a 45. A semente determina as repetições, as prioridades de 1 a 5 e o embaralhamento da ordem. Esses intervalos são fixos no gerador.

O R2 acumula oito unidades por repetição nos jobs de cálculo e quatro nos jobs de memória. Ao terminar, a CPU relê o resultado armazenado em E3. O manifesto informa todos os registradores finais, PC lógico, IR, instruções executadas e ciclos esperados da baseline. A diretiva .burst recebe a quantidade dinâmica de instruções, incluindo os laços. A chegada de todos os processos ocorre no ciclo zero.

## Compatibilidade com a baseline

Os arquivos de `jobs/` incluem .priority e .burst. As cópias em `baseline/` removem essas duas linhas, mantendo as mesmas instruções e dados. O binário histórico aceita essas cópias. O PC final da baseline usa endereços físicos e corresponde ao PC lógico mais 512.

## Gerar e validar

Execute os comandos a partir da raiz do projeto.

```sh
make workloads
make test_workloads
```

O teste gera duas cópias em pastas temporárias e compara os arquivos byte a byte. Confere o manifesto, as cópias da baseline e os resultados da CPU para os 24 jobs. Executa também cada job com quatro frames e LRU e um lote com dois núcleos, quatro frames e LRU. O verificador de métricas confere os relatórios dessas execuções. O teste faz parte de `make test`.

Para experimentar outra semente, escolha uma pasta diferente.

```sh
python3 scripts/gerar_workloads.py --semente 43 --saida build/carga43
```

A geração verifica todos os arquivos de destino antes de escrever. Uma repetição idêntica é aceita. Se houver um arquivo divergente, o gerador solicita outra pasta.

## Executar os experimentos

`make experiments` usa a ordem dos jobs no manifesto e registra a semente nos resultados. Os comandos da matriz e as comparações estão em [EXPERIMENTOS.md](../docs/EXPERIMENTOS.md).
