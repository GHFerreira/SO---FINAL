"""Gera 24 jobs reproduzíveis e suas cópias para a baseline histórica."""
import argparse
import hashlib
import json
import random
from pathlib import Path


PERFIS = ("calculo", "memoria_local", "memoria_dispersa")


def montar_job(perfil, repeticoes, prioridade):
    enderecos = []
    if perfil == "calculo":
        corpo = [0x2221] * 8
        incremento = 8
    else:
        enderecos = [0xE4, 0xE5, 0xE6, 0xE7] if perfil == "memoria_local" else [0x40, 0x60, 0x80, 0xA0]
        corpo = []
        for endereco in enderecos:
            corpo.extend([0x1400 | endereco, 0x3400 | endereco, 0x2224])
        incremento = len(enderecos)
    corpo.append(0x32E3)
    # BEQ usa o endereço 8 para comparar R3 com R0, sem sobrepor os campos.
    instrucoes = [0x10E0, 0x11E1, 0x13E2, 0x7308, 0x800A,
                  0x2000, 0x2000, 0x2000, 0x12E3, 0xF000]
    instrucoes += corpo + [0x4331, 0x33E2, 0x8003]
    dados = {0xE0: 0, 0xE1: 1, 0xE2: repeticoes, 0xE3: 0}
    dados.update({endereco: 1 for endereco in enderecos})
    burst = 6 + repeticoes * (len(corpo) + 5)
    acessos_corpo = 10 if perfil == "calculo" else 22
    acessos = 10 + repeticoes * (acessos_corpo + 6)
    resultado = repeticoes * incremento
    registradores = [0, 1, resultado, 0, int(bool(enderecos)), 0, 0, 0]
    texto = "// Carga gerada automaticamente\n.text\n"
    texto += "".join(f"{instrucao:04X}\n" for instrucao in instrucoes)
    texto += ".data\n" + "".join(f"{endereco:02X} {dado:04X}\n"
                                 for endereco, dado in sorted(dados.items()))
    atual = f".priority {prioridade}\n.burst {burst}\n" + texto
    esperado = dict(instrucoes=burst, acessos_sem_faltas=acessos,
                    clock_baseline=50 + acessos, pc_logico=10, ir=0xF000,
                    registradores=registradores, resultado=resultado)
    return atual, texto, esperado


def gerar(semente, destino):
    sorteio = random.Random(semente)
    jobs = []
    for perfil in PERFIS:
        for indice in range(8):
            porte = ("curto", "medio", "longo")[indice % 3]
            limites = {"curto": (2, 5), "medio": (10, 18), "longo": (30, 45)}
            repeticoes = sorteio.randint(*limites[porte])
            prioridade = sorteio.randint(1, 5)
            atual, legado, esperado = montar_job(perfil, repeticoes, prioridade)
            jobs.append(dict(perfil=perfil, porte=porte, repeticoes=repeticoes,
                             prioridade=prioridade, atual=atual, legado=legado, esperado=esperado))
    sorteio.shuffle(jobs)
    arquivos = {}
    manifesto = dict(versao=1, semente=semente, quantidade=len(jobs), jobs=[])
    for pid, job in enumerate(jobs, 1):
        nome = f"job_{pid:02d}_{job['perfil']}_{job['porte']}.txt"
        atual, legado = "jobs/" + nome, "baseline/" + nome
        arquivos[atual] = job["atual"]
        arquivos[legado] = job["legado"]
        manifesto["jobs"].append(dict(pid=pid, arquivo=atual, arquivo_baseline=legado,
                                      perfil=job["perfil"], porte=job["porte"],
                                      repeticoes=job["repeticoes"], prioridade=job["prioridade"],
                                      sha256=hashlib.sha256(job["atual"].encode()).hexdigest(),
                                      esperado=job["esperado"]))
    arquivos["manifesto.json"] = json.dumps(manifesto, ensure_ascii=False, indent=2) + "\n"
    # Confere todos os destinos antes de começar a escrita.
    for nome, texto in arquivos.items():
        caminho = destino / nome
        if caminho.exists() and caminho.read_bytes() != texto.encode():
            raise ValueError(f"Arquivo existente difere da geração: {caminho}. Escolha outra pasta com --saida.")
    for nome, texto in arquivos.items():
        caminho = destino / nome
        caminho.parent.mkdir(parents=True, exist_ok=True)
        caminho.write_bytes(texto.encode())
    return manifesto


if __name__ == "__main__":
    argumentos = argparse.ArgumentParser(description=__doc__)
    argumentos.add_argument("--semente", type=int, default=42)
    argumentos.add_argument("--saida", type=Path, default=Path("workloads"))
    opcoes = argumentos.parse_args()
    try:
        manifesto = gerar(opcoes.semente, opcoes.saida)
    except (OSError, ValueError) as erro:
        argumentos.exit(1, f"{erro}\n")
    print(f"{manifesto['quantidade']} jobs gerados em {opcoes.saida}, semente {opcoes.semente}.")
