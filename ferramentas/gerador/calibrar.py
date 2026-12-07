#!/usr/bin/env python3
"""Roda as metaheuristicas do projeto e aplica os criterios de dificuldade (secao 4).
Uso (na raiz do projeto): python3 ferramentas/gerador/calibrar.py
Retoma de onde parou; apague calibracao_execucoes.csv para refazer."""
import argparse, csv, glob, json, os, subprocess
from collections import defaultdict
import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(os.path.dirname(AQUI))
EXE = os.path.join(AQUI, "runner.exe" if os.name == "nt" else "runner")


def compila():
    fontes = [f for f in glob.glob(os.path.join(RAIZ, "src", "**", "*.cpp"), recursive=True)
              if os.path.basename(f) not in ("main.cpp", "menu.cpp")]
    subprocess.run(["g++", "-std=c++17", "-O2", "-I", os.path.join(RAIZ, "src"),
                    os.path.join(AQUI, "runner.cpp"), *fontes, "-o", EXE], check=True)


def roda(pasta, i, metodo, seed, tempo, alpha, entrada=None):
    out = subprocess.run([EXE, os.path.join(pasta, i + ".txt"), os.path.join(pasta, i + "CONSUMO.txt"),
                          metodo, str(seed), str(tempo), str(alpha)],
                         input=entrada, capture_output=True, text=True, check=True).stdout.split()
    return float(out[0]), int(out[1]), float(out[2])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--pastas", nargs="*", default=["Instancia/Gerados", "Instancia/Calibracao"])
    p.add_argument("--apenas", nargs="*")
    p.add_argument("--metodos", nargs="*", default=["sa", "ils", "tabu", "multi"])
    p.add_argument("--seeds", type=int, default=3)
    p.add_argument("--tempo", type=float, default=5)
    p.add_argument("--saida", default="Instancia/calibracao_execucoes.csv")
    a = p.parse_args()
    compila()
    campos = "id alpha metodo seed tempo f valida gap".split()
    feitas = []
    if os.path.exists(a.saida):
        feitas = list(csv.DictReader(open(a.saida)))
    chaves = {(l["id"], float(l["alpha"]), l["metodo"], int(l["seed"]), float(l["tempo"])) for l in feitas}
    metas = {}
    for pasta in a.pastas:
        for arq in sorted(glob.glob(os.path.join(pasta, "*.meta.json"))):
            m = json.load(open(arq))
            metas[m["id"]] = (pasta, m)
    with open(a.saida, "a", newline="") as f:
        w = csv.DictWriter(f, campos)
        if not feitas:
            w.writeheader()
        for i, (pasta, m) in metas.items():
            if a.apenas and i not in a.apenas:
                continue
            for alpha in m["parametros"]["alphas"]:
                ref = m["referencia"][str(alpha)]
                for met in a.metodos:
                    for seed in range(1, a.seeds + 1):
                        if (i, alpha, met, seed, a.tempo) in chaves:
                            continue
                        fo, ok, deficit = roda(pasta, i, met, seed, a.tempo, alpha)
                        linha = dict(id=i, alpha=alpha, metodo=met, seed=seed, tempo=a.tempo, f=fo,
                                     valida=int(ok and deficit < 1e-3), gap=(fo - ref["f_mip"]) / ref["f_mip"])
                        w.writerow(linha); f.flush()
                        feitas.append({k: str(v) for k, v in linha.items()})
                print(i, alpha, "ok", flush=True)

    # recalcula o gap com o f* atual do meta.json
    for l in feitas:
        if l["id"] in metas:
            ref = metas[l["id"]][1]["referencia"][str(float(l["alpha"]))]["f_mip"]
            l["gap"] = str((float(l["f"]) - ref) / ref)
    with open(a.saida, "w", newline="") as f:
        w = csv.DictWriter(f, campos); w.writeheader(); w.writerows(feitas)
    # aplica os criterios
    grupos = defaultdict(lambda: defaultdict(list))
    for l in feitas:
        grupos[(l["id"], float(l["alpha"]))][l["metodo"]].append(l)
    saida = os.path.join(os.path.dirname(a.saida) or ".", "calibracao_criterios.csv")
    with open(saida, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow("id alpha gap_sa gap_ils gap_tabu gap_multi validas nao_trivial nao_impossivel "
                   "distingue folga".split())
        for (i, alpha), g in sorted(grupos.items()):
            if not all(k in g for k in ("sa", "ils", "tabu", "multi")):
                continue
            med = {k: float(np.mean([float(l["gap"]) for l in v])) for k, v in g.items()}
            busca = [g["sa"], g["ils"], g["tabu"]]
            nv = sum(int(l["valida"]) for v in busca for l in v)
            total = sum(len(v) for v in busca)
            seeds = {l["seed"] for v in busca for l in v}
            crit = [max(float(l["gap"]) for l in g["tabu"]) >= 0.005 or med["sa"] >= 0.02,
                    min(med["sa"], med["ils"], med["tabu"]) <= 0.25,
                    med["multi"] >= 0.20,
                    all(any(int(l["valida"]) for v in busca for l in v if l["seed"] == s) for s in seeds)]
            w.writerow([i, alpha] + [f"{med[k]:.4f}" for k in ("sa", "ils", "tabu", "multi")]
                       + [f"{nv}/{total}"] + [int(c) for c in crit])
            if i in metas:
                pasta, m = metas[i]
                m.setdefault("calibracao", {})[str(alpha)] = dict(
                    gap_medio=med, nao_trivial=bool(crit[0]), nao_impossivel=bool(crit[1]),
                    distingue_construtivo=bool(crit[2]), folga_viabilidade=bool(crit[3]))
                json.dump(m, open(os.path.join(pasta, i + ".meta.json"), "w"), indent=1)
    print(open(saida).read())


if __name__ == "__main__":
    main()
