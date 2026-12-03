"""Executa a matriz experimental, valida relatórios e consolida os resultados."""
import argparse
import csv
import hashlib
import itertools
import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from validar_metricas import ler_csv, validar

RAIZ = Path(__file__).resolve().parents[1]


def hash_arquivo(caminho):
    return hashlib.sha256(caminho.read_bytes()).hexdigest()


def salvar_json(caminho, dados):
    caminho.write_text(json.dumps(dados, sort_keys=True, ensure_ascii=False, indent=2) + "\n",
                       encoding="utf-8")


def identidade(dados):
    return hashlib.sha256(json.dumps(dados, sort_keys=True).encode()).hexdigest()[:20]


def matriz(rapido=False):
    for politica, cores, substituicao, frames in itertools.product(
            ("fcfs", "sjn", "rr", "priority"), (1, 2) if rapido else (1, 2, 4, 8),
            ("fifo",) if rapido else ("fifo", "lru"), (8,) if rapido else (4, 8, 32)):
        for modo, quantum in [("non-preemptive", 1)] + [
                ("preemptive", q) for q in ((16,) if rapido else (4, 16, 64))]:
            yield dict(policy=politica, cores=cores, replacement=substituicao, frames=frames,
                       mode=modo, quantum=quantum, ctx_cost=2, bits_offset=4, bus_contention=False)


def conferir_cpu(saida, jobs, baseline=False):
    estados = saida.split("--- ESTADO DA CPU ---")[1:]
    if len(estados) != len(jobs):
        raise ValueError("Quantidade de estados finais da CPU diverge da carga")
    for texto, job in zip(estados, jobs):
        esperado = job["esperado"]
        valores = [int(v, 16) for v in re.findall(r"R[0-7]: 0x([0-9A-Fa-f]+)", texto)]
        cabecalho = re.search(r"PC: 0x([0-9A-Fa-f]+) IR: 0x([0-9A-Fa-f]+)", texto)
        instrucoes = re.search(r"Instrucoes Executadas: (\d+)", texto)
        if (valores != esperado["registradores"] or cabecalho is None or instrucoes is None
                or int(instrucoes[1]) != esperado["instrucoes"]
                or int(cabecalho[1], 16) != esperado["pc_logico"] + (512 if baseline else 0)
                or int(cabecalho[2], 16) != esperado["ir"]):
            raise ValueError(f"Resultado funcional divergente em {job['arquivo']}")


def baseline(saida, manifesto, pasta_carga):
    binario = RAIZ / "baseline/simulador_baseline"
    descricao = dict(tipo="baseline", binario_sha256=hash_arquivo(binario), manifesto=manifesto)
    destino = saida / "baseline" / identidade(descricao)
    destino.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destino.parent) as temporaria:
        trabalho = Path(temporaria)
        processo = subprocess.run([str(binario), *[str(pasta_carga / j["arquivo_baseline"])
                                                   for j in manifesto["jobs"]]],
                                 cwd=trabalho, text=True, capture_output=True, timeout=120, check=True)
        conferir_cpu(processo.stdout, manifesto["jobs"], baseline=True)
        estados = processo.stdout.split("--- ESTADO DA CPU ---")[1:]
        linhas, fim = [], 0
        for job, texto in zip(manifesto["jobs"], estados):
            execucao = int(re.search(r"Acessos a Memoria \(RAM\): (\d+)", texto)[1])
            clock = int(re.search(r"CLOCK TOTAL DESTE JOB: (\d+)", texto)[1])
            if execucao != job["esperado"]["acessos_sem_faltas"] or clock != execucao + 50:
                raise ValueError("Custo da baseline diverge do oráculo")
            linhas.append(dict(pid=job["pid"], exec=execucao, espera=fim, retorno=fim + execucao))
            fim += execucao
        quantidade = len(linhas)
        resumo = dict(processos=quantidade, concluidos=quantidade, preparacao=50 * quantidade,
                      makespan=fim, tempo_total=fim + 50 * quantidade,
                      espera_media=sum(l["espera"] for l in linhas) / quantidade,
                      retorno_medio=sum(l["retorno"] for l in linhas) / quantidade,
                      utilizacao_media=1, throughput=quantidade / fim,
                      throughput_por_1000=1000 * quantidade / fim, faltas_totais=0)
        resumo.update(exec_total=fim, stall_falta=0, stall_mmu=0, stall_barramento=0,
                      acessos=fim, hits=fim, substituicoes=0, taxa_falta=0, eficiencia_media=1)
        texto = processo.stdout.replace(str(pasta_carga) + os.sep, "workloads/")
        (trabalho / "terminal.txt").write_text(texto, encoding="utf-8")
        escrever_csv(trabalho / "processos.csv", linhas)
        escrever_csv(trabalho / "resumo.csv", [resumo])
        salvar_json(trabalho / "experimento.json", descricao)
        publicar(trabalho, destino, ("terminal.txt", "processos.csv", "resumo.csv", "experimento.json"))
    return resumo, destino


def escrever_csv(caminho, linhas):
    temporario = caminho.with_suffix(".tmp")
    with temporario.open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=linhas[0].keys(), lineterminator="\n")
        escritor.writeheader()
        escritor.writerows(linhas)
    os.replace(temporario, caminho)


def publicar(origem, destino, nomes):
    if destino.exists():
        if any(not (destino / n).is_file() or (destino / n).read_bytes() != (origem / n).read_bytes()
               for n in nomes):
            raise ValueError(f"Repetição divergente em {destino}")
    else:
        # A origem fica no mesmo sistema de arquivos e só é publicada quando completa.
        origem.rename(destino)


def conferir_execucao(pasta, configuracao, manifesto):
    validar(pasta)
    config = json.loads((pasta / "config.json").read_text())
    for chave, valor in configuracao.items():
        if config[chave] != valor:
            raise ValueError(f"Configuração divergente em {pasta}, {chave}")
    if config["semente"] != manifesto["semente"]:
        raise ValueError("Semente divergente da carga")
    processos = list(ler_csv(pasta, "processos"))
    if len(processos) != manifesto["quantidade"] or any(p["status"] != "FINALIZADO" for p in processos):
        raise ValueError("Experimento contém jobs ausentes ou abortados")
    jobs = {j["pid"]: j for j in manifesto["jobs"]}
    ordem = [jobs[int(e["pid"])] for e in ler_csv(pasta, "eventos") if e["evento"] == "HALT"]
    conferir_cpu((pasta / "terminal.txt").read_text(), ordem)
    resumo = dict(next(ler_csv(pasta, "resumo")))
    memoria = list(ler_csv(pasta, "memoria"))[-1]
    resumo.update(exec_total=sum(int(p["exec"]) for p in processos),
                  stall_falta=sum(int(p["stall_falta"]) for p in processos),
                  stall_mmu=sum(int(p["stall_mmu"]) for p in processos),
                  stall_barramento=sum(int(p["stall_barramento"]) for p in processos),
                  acessos=int(memoria["acessos"]), hits=int(memoria["hits"]),
                  substituicoes=int(memoria["substituicoes"]), taxa_falta=memoria["taxa_falta"],
                  eficiencia_media=sum(float(n["eficiencia"]) for n in ler_csv(pasta, "nucleos")) /
                  configuracao["cores"])
    return resumo


def executar(saida, configuracao, manifesto, pasta_carga, hash_binario, refazer):
    descricao = dict(tipo="paginada", configuracao=configuracao, manifesto=manifesto,
                     binario_sha256=hash_binario)
    destino = saida / "execucoes" / identidade(descricao)
    destino.parent.mkdir(parents=True, exist_ok=True)
    if destino.exists() and not refazer:
        if json.loads((destino / "experimento.json").read_text()) != descricao:
            raise ValueError(f"Metadados divergentes em {destino}")
        return conferir_execucao(destino, configuracao, manifesto), destino
    with TemporaryDirectory(dir=destino.parent) as temporaria:
        trabalho = Path(temporaria)
        argumentos = [str(RAIZ / "simulador"), "--seed", str(manifesto["semente"])]
        for chave, valor in configuracao.items():
            opcao = "--" + chave.replace("_", "-")
            if isinstance(valor, bool):
                argumentos.append(opcao + "=" + str(valor).lower())
            else:
                argumentos += [opcao, str(valor)]
        argumentos += [str(pasta_carga / j["arquivo"]) for j in manifesto["jobs"]]
        processo = subprocess.run(argumentos, cwd=trabalho, text=True, capture_output=True,
                                 timeout=120, check=True)
        pasta = trabalho / processo.stdout.split("Resultados em ")[-1].strip()
        for arquivo in pasta.iterdir():
            shutil.move(str(arquivo), trabalho / arquivo.name)
        shutil.rmtree(trabalho / "results")
        (trabalho / "output.dat").unlink()
        texto = processo.stdout.replace(str(pasta_carga) + os.sep, "workloads/")
        (trabalho / "terminal.txt").write_text(texto, encoding="utf-8")
        salvar_json(trabalho / "experimento.json", descricao)
        resumo = conferir_execucao(trabalho, configuracao, manifesto)
        nomes = [p.name for p in trabalho.iterdir()]
        publicar(trabalho, destino, nomes)
    return resumo, destino


def rodar(manifesto_caminho, saida, rapido=False, refazer=False):
    pasta_carga = manifesto_caminho.resolve().parent
    manifesto = json.loads(manifesto_caminho.read_text())
    if len(manifesto["jobs"]) != manifesto["quantidade"] or manifesto["quantidade"] == 0:
        raise ValueError("Quantidade de jobs inválida")
    if [j["pid"] for j in manifesto["jobs"]] != list(range(1, manifesto["quantidade"] + 1)):
        raise ValueError("A ordem dos PIDs deve coincidir com o manifesto")
    for job in manifesto["jobs"]:
        caminho = pasta_carga / job["arquivo"]
        if hash_arquivo(caminho) != job["sha256"]:
            raise ValueError(f"Hash divergente em {caminho}")
        copia = "\n".join(caminho.read_text().splitlines()[2:]) + "\n"
        if copia != (pasta_carga / job["arquivo_baseline"]).read_text():
            raise ValueError("A cópia para a baseline diverge das instruções e dados")
    saida.mkdir(parents=True, exist_ok=True)
    base, pasta = baseline(saida, manifesto, pasta_carga)
    dados_base = dict(policy="fcfs", cores=1, replacement="nenhuma", frames=0,
                      mode="non-preemptive", quantum=0, ctx_cost=0, bits_offset=0, bus_contention=False)
    linhas = [dict(tipo="baseline", id=pasta.name, pasta=pasta.relative_to(saida).as_posix(),
                   semente=manifesto["semente"], **dados_base, **base)]
    configuracoes = list(matriz(rapido))
    hash_binario = hash_arquivo(RAIZ / "simulador")
    for indice, config in enumerate(configuracoes, 1):
        resumo, pasta = executar(saida, config, manifesto, pasta_carga, hash_binario, refazer)
        linhas.append(dict(tipo="paginada", id=pasta.name, pasta=pasta.relative_to(saida).as_posix(),
                           semente=manifesto["semente"], **config, **resumo))
        if indice == 1 or indice % 16 == 0 or indice == len(configuracoes):
            print(f"{indice}/{len(configuracoes)} execuções paginadas validadas.", flush=True)
    referencias = {tuple(l[c] for c in dados_base if c != "cores"): float(l["makespan"])
                   for l in linhas[1:] if l["cores"] == 1}
    for linha in linhas:
        tempo = float(linha["makespan"])
        referencia = (base["makespan"] if linha["tipo"] == "baseline" else
                      referencias[tuple(linha[c] for c in dados_base if c != "cores")])
        linha["ganho_vs_baseline"] = base["makespan"] / tempo
        linha["ganho_vs_1_nucleo"] = referencia / tempo
    escrever_csv(saida / "matriz.csv", linhas)
    print(f"Matriz consolidada em {saida / 'matriz.csv'}", flush=True)
    return linhas


if __name__ == "__main__":
    argumentos = argparse.ArgumentParser(description=__doc__)
    argumentos.add_argument("--manifesto", type=Path, default=RAIZ / "workloads/manifesto.json")
    argumentos.add_argument("--saida", type=Path, default=RAIZ / "results")
    argumentos.add_argument("--rapido", action="store_true")
    argumentos.add_argument("--refazer", action="store_true",
                            help="Executa novamente e compara os arquivos com os já publicados")
    opcoes = argumentos.parse_args()
    try:
        rodar(opcoes.manifesto, opcoes.saida.resolve(), opcoes.rapido, opcoes.refazer)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as erro:
        if isinstance(erro, subprocess.CalledProcessError):
            print(erro.stderr or erro.stdout, flush=True)
        argumentos.exit(1, f"Experimentos interrompidos: {erro}\n")
