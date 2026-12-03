"""Confere matriz, retomada, determinismo e falhas de integridade."""
import csv
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "scripts"))
from rodar_experimentos import matriz, rodar
from plot import gerar


configuracoes = list(matriz())
assert len(configuracoes) == 384
assert len({json.dumps(c, sort_keys=True) for c in configuracoes}) == 384
assert {c["quantum"] for c in configuracoes if c["mode"] == "preemptive"} == {4, 16, 64}
with TemporaryDirectory() as temporaria:
    saida = Path(temporaria)
    manifesto = RAIZ / "workloads/manifesto.json"
    linhas = rodar(manifesto, saida, rapido=True)
    assert len(linhas) == 17
    primeiro = (saida / "matriz.csv").read_bytes()
    rodar(manifesto, saida, rapido=True)
    assert (saida / "matriz.csv").read_bytes() == primeiro
    rodar(manifesto, saida, rapido=True, refazer=True)
    assert (saida / "matriz.csv").read_bytes() == primeiro
    for linha in linhas:
        if int(linha["cores"]) == 1:
            assert float(linha["ganho_vs_1_nucleo"]) == 1
        for caminho in (saida / linha["pasta"]).iterdir():
            assert str(RAIZ) not in caminho.read_text()
    gerar(saida / "matriz.csv", saida / "figuras")
    figuras = list((saida / "figuras").iterdir())
    assert len(figuras) == 14 and all(p.stat().st_size > 1000 for p in figuras)

    alvo = saida / linhas[1]["pasta"] / "resumo.csv"
    with alvo.open() as arquivo:
        leitor = csv.DictReader(arquivo)
        cabecalho = leitor.fieldnames
        resumo = next(leitor)
    resumo["makespan"] = "0"
    with alvo.open("w", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=cabecalho)
        escritor.writeheader()
        escritor.writerow(resumo)
    try:
        rodar(manifesto, saida, rapido=True)
        raise AssertionError("Retomada aceitou resumo adulterado")
    except ValueError:
        pass
    assert (saida / "matriz.csv").read_bytes() == primeiro
print("Experimentos validados com 384 configurações, retomada e repetição determinística.")
