"""Valida a saída da CLI em uma pasta isolada, com os jobs de referência."""
import csv
import json
import math
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

RAIZ = Path(__file__).resolve().parents[1]
JOBS = [RAIZ / "tests" / nome for nome in
        ("job1_soma.txt", "job2_vetor.txt", "job3_loop.txt")]
ARQUIVOS = {"config.json", "eventos.csv", "processos.csv", "nucleos.csv",
            "memoria.csv", "resumo.csv"}


def executar(pasta, opcoes, jobs=JOBS):
    saida = subprocess.run([RAIZ / "simulador", *opcoes, *jobs], cwd=pasta,
                           text=True, capture_output=True, timeout=30, check=True)
    destino = pasta / saida.stdout.split("Resultados em ")[-1].strip()
    assert {p.name for p in destino.iterdir()} == ARQUIVOS
    assert all(str(RAIZ) not in p.read_text() for p in destino.iterdir())
    subprocess.run([sys.executable, RAIZ / "scripts/validar_metricas.py", destino], check=True)
    return destino


def linhas(pasta, nome):
    with (pasta / (nome + ".csv")).open(newline="") as arquivo:
        return list(csv.DictReader(arquivo))


def validar_intervalos(pasta):
    eventos = linhas(pasta, "eventos")
    ciclos = [int(e["ciclo"]) for e in eventos]
    assert ciclos == sorted(ciclos)
    makespan = int(linhas(pasta, "resumo")[0]["makespan"])
    for nucleo in linhas(pasta, "nucleos"):
        fim = 0
        totais = {}
        for e in eventos:
            inicio, proximo = int(e["ciclo"]), int(e["fim"])
            if e["core"] != nucleo["core"] or inicio == proximo:
                continue
            assert inicio == fim and proximo > inicio
            fim = proximo
            tipo = e["evento"]
            totais[tipo] = totais.get(tipo, 0) + fim - inicio
        assert fim == makespan
        assert totais.get("EXEC", 0) == int(nucleo["ciclos_exec"])
        assert totais.get("OCIOSO", 0) == int(nucleo["ciclos_ocioso"])
        assert totais.get("CONTEXTO", 0) == int(nucleo["ciclos_ctx"])
        assert sum(v for k, v in totais.items() if k.startswith("STALL_")) == int(nucleo["ciclos_stall"])
    return eventos


with TemporaryDirectory() as temporaria:
    pasta = Path(temporaria)
    padrao = executar(pasta, [])
    assert [j["nome"] for j in json.loads((padrao / "config.json").read_text())["carga"]] == [p.name for p in JOBS]
    validar_intervalos(padrao)
    resumo = linhas(padrao, "resumo")[0]
    assert [int(resumo[c]) for c in ("preparacao", "makespan", "tempo_total")] == [150, 190, 340]
    total = linhas(padrao, "memoria")[-1]
    assert [int(total[c]) for c in ("hits", "faltas", "acessos")] == [40, 3, 43]
    assert math.isclose(float(total["taxa_falta"]), 3 / 43)
    assert math.isclose(float(linhas(padrao, "nucleos")[0]["eficiencia"]), 40 / 190)
    anterior = {p.name: p.read_bytes() for p in padrao.iterdir()}
    assert executar(pasta, []) == padrao
    assert anterior == {p.name: p.read_bytes() for p in padrao.iterdir()}
    assert executar(pasta, [], JOBS[::-1]) != padrao

    opcoes = ["--cores", "2", "--bits-offset", "2", "--frames", "2", "--replacement", "lru"]
    multi = executar(pasta, opcoes)
    eventos = validar_intervalos(multi)
    processos = linhas(multi, "processos")
    assert all(p["status"] == "FINALIZADO" for p in processos)
    assert any(e["evento"] == "EVICT" for e in eventos)
    for p in processos:
        proprios = [e for e in eventos if e["pid"] == p["pid"]]
        assert sum(e["evento"] == "FAULT" for e in proprios) == int(p["faltas"])
        for coluna in ("stall_falta", "stall_mmu", "stall_barramento"):
            tipo = "STALL_FALTA_PAGINA" if coluna == "stall_falta" else coluna.upper()
            assert sum(int(e["fim"]) - int(e["ciclo"]) for e in proprios
                       if e["evento"] == tipo) == int(p[coluna])
    assert sum(int(p["stall_mmu"]) for p in processos) > 0
    disputa = executar(pasta, ["--cores", "2", "--bus-contention", "--policy", "rr",
                               "--mode", "preemptive", "--quantum", "1", "--ctx-cost", "2"])
    tipos = {e["evento"] for e in validar_intervalos(disputa)}
    assert {"STALL_BARRAMENTO", "PREEMPT", "CTX_SAVE", "CTX_RESTORE", "CONTEXTO"} <= tipos

    invalido = pasta / 'job,"invalido".txt'
    invalido.write_text("0000\n")
    aborto = executar(pasta, [], [invalido, JOBS[0]])
    assert [p["status"] for p in linhas(aborto, "processos")] == ["ABORTADO", "FINALIZADO"]
    assert linhas(aborto, "processos")[0]["nome"] == invalido.name
    assert any(e["evento"] == "ABORT" for e in validar_intervalos(aborto))
    assert json.loads((aborto / "config.json").read_text())["carga"][0]["nome"] == invalido.name

    repeticao = executar(pasta, opcoes + ["--policy", "rr", "--mode", "preemptive", "--quantum", "1"])
    assert all(p["status"] == "FINALIZADO" for p in linhas(repeticao, "processos"))
    validar_intervalos(repeticao)

    semeado = executar(pasta, ["--seed", "42"])
    assert json.loads((semeado / "config.json").read_text())["semente"] == 42
    assert semeado != padrao

    executar(pasta, [], [pasta / "inexistente.txt"])
    # O resumo adulterado deve falhar mesmo se os outros cinco arquivos estiverem íntegros.
    caminho = padrao / "resumo.csv"
    with caminho.open(newline="") as arquivo:
        linha = next(csv.DictReader(arquivo))
    linha["espera_media"] = "0"
    with caminho.open("w", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=linha.keys())
        escritor.writeheader()
        escritor.writerow(linha)
    falha = subprocess.run([sys.executable, RAIZ / "scripts/validar_metricas.py", padrao],
                           capture_output=True, text=True)
    assert falha.returncode == 1 and "resumo.csv, espera_media" in falha.stderr

print("Logger validado: seis arquivos, determinismo, intervalos e contadores.")
