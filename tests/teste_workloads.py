"""Valida geração, manifesto e execução da carga nas duas versões."""
import hashlib
import csv
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "scripts"))
from gerar_workloads import gerar
from validar_metricas import validar


def executar(binario, pasta, argumentos):
    return subprocess.run([str(binario), *map(str, argumentos)], cwd=pasta, text=True,
                          capture_output=True, timeout=60, check=True).stdout


def conferir_cpu(saida, esperado, baseline=False):
    estados = saida.split("--- ESTADO DA CPU ---")[1:]
    assert len(estados) == len(esperado)
    for texto, job in zip(estados, esperado):
        e = job["esperado"]
        registradores = [int(v, 16) for v in re.findall(r"R[0-7]: 0x([0-9A-Fa-f]+)", texto)]
        assert registradores == e["registradores"], job["arquivo"]
        pc, ir = re.search(r"PC: 0x([0-9A-Fa-f]+) IR: 0x([0-9A-Fa-f]+)", texto).groups()
        assert int(pc, 16) == e["pc_logico"] + (512 if baseline else 0)
        assert int(ir, 16) == e["ir"]
        instrucoes = int(re.search(r"Instrucoes Executadas: (\d+)", texto)[1])
        assert instrucoes == e["instrucoes"]
        if baseline:
            assert int(re.search(r"Acessos a Memoria \(RAM\): (\d+)", texto)[1]) == e["acessos_sem_faltas"]
            assert int(re.search(r"CLOCK TOTAL DESTE JOB: (\d+)", texto)[1]) == e["clock_baseline"]


with TemporaryDirectory() as temporaria:
    pasta = Path(temporaria)
    a, b = pasta / "a", pasta / "b"
    manifesto = gerar(42, a)
    gerar(42, b)
    arquivos = {p.relative_to(a): p.read_bytes() for p in a.rglob("*") if p.is_file()}
    assert arquivos == {p.relative_to(b): p.read_bytes() for p in b.rglob("*") if p.is_file()}
    assert len(arquivos) == 49
    assert Counter(j["perfil"] for j in manifesto["jobs"]) == dict.fromkeys(
        ("calculo", "memoria_local", "memoria_dispersa"), 8)
    assert {j["prioridade"] for j in manifesto["jobs"]} == set(range(1, 6))
    gerar(43, pasta / "outra_semente")
    assert (a / "manifesto.json").read_bytes() != (pasta / "outra_semente/manifesto.json").read_bytes()
    for job in manifesto["jobs"]:
        texto = (a / job["arquivo"]).read_text()
        assert hashlib.sha256(texto.encode()).hexdigest() == job["sha256"]
        assert texto.splitlines()[0] == f".priority {job['prioridade']}"
        assert texto.splitlines()[1] == f".burst {job['esperado']['instrucoes']}"
        assert "\n".join(texto.splitlines()[2:]) == (a / job["arquivo_baseline"]).read_text().rstrip("\n")
        assert job["repeticoes"] > 0
    # Um conflito deve ser detectado antes de alterar qualquer arquivo.
    alvo = a / manifesto["jobs"][-1]["arquivo"]
    alvo.write_text("alterado\n")
    antes = {p.relative_to(a): p.read_bytes() for p in a.rglob("*") if p.is_file()}
    try:
        gerar(42, a)
        raise AssertionError("Geração aceitou um arquivo divergente")
    except ValueError:
        pass
    assert antes == {p.relative_to(a): p.read_bytes() for p in a.rglob("*") if p.is_file()}
    jobs = manifesto["jobs"]
    caminhos = [b / j["arquivo"] for j in jobs]
    legado = executar(RAIZ / "baseline/simulador_baseline", pasta,
                      [b / j["arquivo_baseline"] for j in jobs])
    conferir_cpu(legado, jobs, baseline=True)
    atual = executar(RAIZ / "simulador", pasta, caminhos)
    conferir_cpu(atual, jobs)
    destino = pasta / atual.split("Resultados em ")[-1].strip()
    validar(destino)
    # Cada perfil também deve preservar o resultado sob substituição de páginas.
    faltas_por_perfil = Counter()
    substituicoes = 0
    for job in jobs:
        saida = executar(RAIZ / "simulador", pasta,
                         ["--frames", "4", "--replacement", "lru", b / job["arquivo"]])
        conferir_cpu(saida, [job])
        destino_job = pasta / saida.split("Resultados em ")[-1].strip()
        validar(destino_job)
        with (destino_job / "memoria.csv").open() as arquivo:
            total = list(csv.DictReader(arquivo))[-1]
        faltas_por_perfil[job["perfil"]] += int(total["faltas"])
        substituicoes += int(total["substituicoes"])
    assert faltas_por_perfil["memoria_dispersa"] > faltas_por_perfil["memoria_local"]
    assert substituicoes > 0
    multi = executar(RAIZ / "simulador", pasta,
                     ["--cores", "2", "--frames", "4", "--replacement", "lru", *caminhos])
    validar(pasta / multi.split("Resultados em ")[-1].strip())
    print(f"24 jobs validados na baseline e no simulador, incluindo paginação e multicore.")
    print(f"Instruções esperadas por job: {min(j['esperado']['instrucoes'] for j in jobs)}"
          f" a {max(j['esperado']['instrucoes'] for j in jobs)}.")
    print(f"Faltas nos jobs isolados com quatro frames e LRU: {dict(faltas_por_perfil)}.")
print("Gerador validado com sementes 42/43, 49 arquivos e repetição byte a byte.")
