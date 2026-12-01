"""Confere os relatórios de uma execução usando a linha do tempo do simulador."""
import argparse
import csv
import json
import math
from collections import Counter, defaultdict
from pathlib import Path


INTERVALOS = {"EXEC", "CONTEXTO", "OCIOSO", "STALL_FALTA_PAGINA", "STALL_MMU", "STALL_BARRAMENTO"}
PONTOS = {"DISPATCH", "CTX_RESTORE", "PREEMPT", "CTX_SAVE", "FAULT", "EVICT", "HALT", "ABORT"}


def ler_csv(pasta, nome):
    with (pasta / (nome + ".csv")).open(encoding="utf-8", newline="") as arquivo:
        yield from csv.DictReader(arquivo)


def conferir(origem, linha, esperados):
    for campo, esperado in esperados.items():
        valor = linha[campo]
        if isinstance(esperado, float):
            correto = math.isclose(float(valor), esperado, rel_tol=1e-10)
        else:
            correto = valor == str(esperado)
        if not correto:
            raise ValueError(f"{origem}, {campo}: esperado {esperado}, encontrado {valor}")


def razao(total, quantidade):
    return total / quantidade if quantidade else 0.0


def indexar(pasta, nome, chave):
    tabela = {}
    for linha in ler_csv(pasta, nome):
        indice = linha[chave]
        if indice in tabela:
            raise ValueError(f"{nome}.csv: {chave} {indice} duplicado")
        tabela[indice] = linha
    return tabela


def validar(pasta):
    config = json.loads((pasta / "config.json").read_text(encoding="utf-8"))
    quantidade = config["cores"]
    if quantidade < 1:
        raise ValueError("config.json: quantidade de núcleos inválida")
    por_nucleo = [Counter() for _ in range(quantidade)]
    fim_nucleo = [0] * quantidade
    ultimo_pid = [0] * quantidade
    por_pid = defaultdict(Counter)
    terminos = {}
    despachados = set()
    anterior = 0
    for linha in ler_csv(pasta, "eventos"):
        inicio, fim, core, pid = (int(linha[c]) for c in ("ciclo", "fim", "core", "pid"))
        tipo = linha["evento"]
        if inicio < anterior or not 0 <= core < quantidade or tipo not in INTERVALOS | PONTOS:
            raise ValueError(f"eventos.csv: evento inválido no ciclo {inicio}, núcleo {core}")
        anterior = inicio
        if (tipo == "OCIOSO") != (pid == 0) or not 0 <= pid <= len(config["carga"]):
            raise ValueError(f"eventos.csv: PID {pid} inválido para {tipo}")
        if tipo == "DISPATCH":
            despachados.add(pid)
            if ultimo_pid[core] not in (0, pid):
                por_pid[pid]["trocas"] += 1
            ultimo_pid[core] = pid
        if pid and (pid not in despachados or pid in terminos):
            raise ValueError(f"eventos.csv: {tipo} fora da execução do PID {pid}")
        if tipo in INTERVALOS:
            if inicio != fim_nucleo[core] or fim <= inicio:
                raise ValueError(f"eventos.csv: intervalo descontínuo no núcleo {core}, ciclo {inicio}")
            fim_nucleo[core] = fim
            por_nucleo[core][tipo] += fim - inicio
            if pid:
                por_pid[pid][tipo] += fim - inicio
        else:
            if fim != inicio:
                raise ValueError(f"eventos.csv: {tipo} deve ter duração zero")
            por_pid[pid][tipo] += 1
            if tipo in ("HALT", "ABORT"):
                terminos[pid] = (fim, tipo)

    if despachados != terminos.keys():
        raise ValueError("eventos.csv: há processos sem término")
    makespan = max((fim for fim, _ in terminos.values()), default=0)
    if any(fim != makespan for fim in fim_nucleo):
        raise ValueError("eventos.csv: a cobertura dos núcleos difere do último término")

    processos = indexar(pasta, "processos", "pid")
    memoria = indexar(pasta, "memoria", "pid")
    ids = {str(pid) for pid in despachados}
    if processos.keys() != ids or memoria.keys() != ids | {"TOTAL"}:
        raise ValueError("PIDs dos relatórios divergem dos eventos")

    espera_total = retorno_total = concluidos = hits_total = faltas_total = substituicoes = 0
    for pid, (fim, tipo) in terminos.items():
        c = por_pid[pid]
        stall = c["STALL_FALTA_PAGINA"] + c["STALL_MMU"] + c["STALL_BARRAMENTO"]
        espera = fim - c["EXEC"] - stall
        if espera < 0 or c["STALL_FALTA_PAGINA"] != c["FAULT"] * config["custo_falta"]:
            raise ValueError(f"eventos.csv: tempos incompatíveis para PID {pid}")
        ok = tipo == "HALT"
        conferir(f"processos.csv PID {pid}", processos[str(pid)], dict(
            nome=config["carga"][pid - 1]["nome"], fim=fim, retorno=fim, espera=espera,
            exec=c["EXEC"], stall=stall, stall_falta=c["STALL_FALTA_PAGINA"],
            stall_mmu=c["STALL_MMU"], stall_barramento=c["STALL_BARRAMENTO"],
            trocas_contexto=c["trocas"], faltas=c["FAULT"], status="FINALIZADO" if ok else "ABORTADO"))
        linha = memoria[str(pid)]
        # A busca que antecede uma exceção pode ser um hit sem intervalo EXEC.
        hits = c["EXEC"] if ok else int(linha["hits"])
        if hits < c["EXEC"]:
            raise ValueError(f"memoria.csv: hits insuficientes para PID {pid}")
        acessos = hits + c["FAULT"]
        conferir(f"memoria.csv PID {pid}", linha, dict(hits=hits, acessos=acessos,
                 faltas=c["FAULT"], substituicoes=c["EVICT"], taxa_falta=razao(c["FAULT"], acessos)))
        hits_total += hits
        faltas_total += c["FAULT"]
        substituicoes += c["EVICT"]
        espera_total += espera
        retorno_total += fim
        concluidos += ok
    acessos = hits_total + faltas_total
    conferir("memoria.csv TOTAL", memoria["TOTAL"], dict(hits=hits_total, acessos=acessos,
             faltas=faltas_total, substituicoes=substituicoes, taxa_falta=razao(faltas_total, acessos)))

    nucleos = indexar(pasta, "nucleos", "core")
    if nucleos.keys() != {str(i) for i in range(quantidade)}:
        raise ValueError("nucleos.csv: núcleos divergentes da configuração")
    ocupado_total = 0
    for core, c in enumerate(por_nucleo):
        ocupado = makespan - c["OCIOSO"]
        conferir(f"nucleos.csv core {core}", nucleos[str(core)], dict(
            ciclos_exec=c["EXEC"], ciclos_ctx=c["CONTEXTO"], ciclos_ocioso=c["OCIOSO"],
            ciclos_stall=ocupado - c["EXEC"] - c["CONTEXTO"], utilizacao=razao(ocupado, makespan),
            eficiencia=razao(c["EXEC"], ocupado)))
        ocupado_total += ocupado

    admitidos = len(despachados)
    preparacao = admitidos * config["custo_carga_job"]
    resumos = list(ler_csv(pasta, "resumo"))
    if len(resumos) != 1:
        raise ValueError("resumo.csv deve conter uma linha de dados")
    conferir("resumo.csv", resumos[0], dict(processos=admitidos, concluidos=concluidos,
             preparacao=preparacao, makespan=makespan, tempo_total=preparacao + makespan,
             espera_media=razao(espera_total, admitidos), retorno_medio=razao(retorno_total, admitidos),
             utilizacao_media=razao(ocupado_total, quantidade * makespan),
             throughput=razao(concluidos, makespan), throughput_por_1000=razao(1000 * concluidos, makespan),
             faltas_totais=faltas_total))


if __name__ == "__main__":
    argumentos = argparse.ArgumentParser(description=__doc__)
    argumentos.add_argument("pasta", type=Path)
    pasta = argumentos.parse_args().pasta
    try:
        validar(pasta)
    except (OSError, KeyError, TypeError, ValueError, csv.Error) as erro:
        argumentos.exit(1, f"{pasta}: {erro}\n")
    print(f"Métricas conferidas em {pasta}")
