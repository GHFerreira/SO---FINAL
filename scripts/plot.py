"""Gera figuras PNG e PDF a partir da matriz experimental consolidada."""
import argparse
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def salvar(figura, pasta, nome):
    figura.savefig(pasta / (nome + ".png"), dpi=160)
    figura.savefig(pasta / (nome + ".pdf"),
                   metadata={"CreationDate": None, "ModDate": None})
    plt.close(figura)


def gerar(matriz, saida):
    with matriz.open(encoding="utf-8", newline="") as arquivo:
        linhas = list(csv.DictReader(arquivo))
    dados = [l for l in linhas if l["tipo"] == "paginada"]
    if not dados or len({l["id"] for l in linhas}) != len(linhas):
        raise ValueError("Matriz vazia ou com IDs duplicados")
    politicas = ("fcfs", "sjn", "rr", "priority")
    nomes = ("FCFS", "SJN", "Round Robin", "Prioridade")
    saida.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.size": 10, "axes.grid": True, "grid.alpha": 0.25})
    fixos = [l for l in dados if l["mode"] == "non-preemptive"]
    grupos = sorted({(l["replacement"], int(l["frames"])) for l in fixos})
    medidas = (
        ("makespan", "Makespan (ciclos)", "makespan"),
        ("espera_media", "Espera média (ciclos)", "espera"),
        ("throughput_por_1000", "Jobs por mil ciclos", "throughput"),
        ("ganho_vs_baseline", "Tempo da baseline / tempo paginado", "ganho_baseline"),
        ("ganho_vs_1_nucleo", "Tempo com 1 núcleo / tempo com N núcleos", "ganho_multicore"),
    )
    base = next(l for l in linhas if l["tipo"] == "baseline")
    for campo, rotulo, nome in medidas:
        figura, eixos = plt.subplots(2, 2, figsize=(11, 8))
        for eixo, politica, titulo in zip(eixos.flat, politicas, nomes):
            for substituicao, frames in grupos:
                pontos = sorted([l for l in fixos if l["policy"] == politica
                                 and l["replacement"] == substituicao and int(l["frames"]) == frames],
                                key=lambda l: int(l["cores"]))
                eixo.plot([int(l["cores"]) for l in pontos],
                          [float(l[campo]) for l in pontos], marker="o",
                          label=f"{substituicao.upper()}, {frames} frames")
            if campo in ("makespan", "espera_media", "throughput_por_1000"):
                eixo.axhline(float(base[campo]), color="black", linestyle="--", label="Baseline histórica")
            else:
                eixo.axhline(1, color="black", linestyle="--")
            eixo.set(title=titulo, xlabel="Núcleos", ylabel=rotulo)
            eixo.set_xticks(sorted({int(l["cores"]) for l in fixos}))
        alcas, legendas = eixos.flat[0].get_legend_handles_labels()
        figura.legend(alcas, legendas, loc="lower center", ncol=3, bbox_to_anchor=(0.5, 0.005))
        figura.suptitle("Modo não preemptivo • offset de 4 bits • troca de contexto de 2 ciclos",
                       fontsize=12)
        figura.tight_layout(rect=(0, 0.10, 1, 0.96))
        salvar(figura, saida, nome)

    cores = max(int(l["cores"]) for l in dados)
    figura, eixos = plt.subplots(2, 2, figsize=(11, 8), layout="constrained")
    for eixo, politica, titulo in zip(eixos.flat, politicas, nomes):
        for substituicao in sorted({l["replacement"] for l in dados}):
            pontos = sorted([l for l in fixos if l["policy"] == politica and int(l["cores"]) == cores
                             and l["replacement"] == substituicao], key=lambda l: int(l["frames"]))
            eixo.plot([int(l["frames"]) for l in pontos], [int(l["faltas_totais"]) for l in pontos],
                      marker="o", label=substituicao.upper())
        eixo.set(title=titulo, xlabel="Frames", ylabel="Faltas de página")
        eixo.legend()
    figura.suptitle(f"Paginação • {cores} núcleos • modo não preemptivo")
    salvar(figura, saida, "faltas")

    figura, eixo = plt.subplots(figsize=(9, 5), layout="constrained")
    for substituicao in sorted({l["replacement"] for l in dados}):
        pontos = sorted([l for l in dados if l["policy"] == "rr" and l["mode"] == "preemptive"
                         and int(l["cores"]) == cores and int(l["frames"]) == 8
                         and l["replacement"] == substituicao], key=lambda l: int(l["quantum"]))
        eixo.plot([int(l["quantum"]) for l in pontos], [int(l["makespan"]) for l in pontos],
                  marker="o", label=substituicao.upper())
    eixo.set(title=f"Round Robin • {cores} núcleos • 8 frames • contexto de 2 ciclos",
             xlabel="Quantum (ciclos de execução)", ylabel="Makespan (ciclos)")
    eixo.legend()
    salvar(figura, saida, "quantum")
    print(f"Sete gráficos em PNG e PDF gerados em {saida}")


if __name__ == "__main__":
    argumentos = argparse.ArgumentParser(description=__doc__)
    argumentos.add_argument("--matriz", type=Path, default=Path("results/matriz.csv"))
    argumentos.add_argument("--saida", type=Path, default=Path("results/figuras"))
    opcoes = argumentos.parse_args()
    gerar(opcoes.matriz, opcoes.saida)
