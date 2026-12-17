"""Replica, em Python, o parser e a funcao objetivo do C++ (solucao.cpp) e resolve o MIP exato."""
import time
import numpy as np
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import lil_matrix

QUANT_MIN = 10
PASSOS = 60 // QUANT_MIN


def le_instancia(arq, arq_consumo):
    inst = dict(res=[], bombas=[])
    with open(arq) as f:
        tok = [t for linha in f if not linha.lstrip().startswith("#") for t in linha.split()]
    i = 0
    while i < len(tok):
        tipo = tok[i]; i += 1
        if tipo == "n":
            inst["n"] = int(tok[i]); i += 1
        elif tipo == "v":
            inst["tarifa"] = np.array(tok[i:i + inst["n"]], float) / 60; i += inst["n"]
        elif tipo == "r":
            vmax, vini, vmin = map(float, tok[i:i + 3]); i += 3
            inst["res"].append(dict(vmax=vmax, vini=vini, vmin=vmax / 3 if vmin < 0 else vmin, bombas=[]))
        elif tipo == "b":
            ef, pot, q, h = map(float, tok[i:i + 4]); ref = int(tok[i + 4]); i += 5
            assert 0 <= ref < len(inst["res"]), "bomba aponta para reservatorio inexistente"
            inst["res"][ref]["bombas"].append(len(inst["bombas"]))
            inst["bombas"].append(dict(ef=ef, pot=pot, q=q / 60, h=h, res=ref))  # q em m3/min
        else:
            raise ValueError("tipo indefinido: " + tipo)
    c = open(arq_consumo).read().split()
    assert int(c[0]) == inst["n"] * len(inst["res"]) == len(c) - 1, "tamanho do consumo"
    for k, r in enumerate(inst["res"]):
        r["consumo"] = np.array(c[1 + k * inst["n"]: 1 + (k + 1) * inst["n"]], float)
        assert r["bombas"], "reservatorio sem bomba"
    return inst


def custo_minuto(inst):
    """R$ por minuto ligado, matriz bombas x horas."""
    kw = np.array([9810 * (b["q"] / 60) * b["h"] / b["ef"] / 1000 for b in inst["bombas"]])
    return np.outer(kw, inst["tarifa"])


def constantes(inst):
    fa = custo_minuto(inst).sum() * 60
    fb = 2 * (inst["n"] - 2) * len(inst["bombas"])
    return fa, fb


def interrupcoes(x):
    on = x > 0
    total = int((on[:, 1:] != on[:, :-1]).sum())
    lacuna = (x[:, 1:-1] > 0) & (x[:, 1:-1] < 60) & on[:, :-2] & on[:, 2:]
    return total + 2 * int(lacuna.sum())


def niveis(inst, x):
    return [r["vini"] + np.cumsum(sum(inst["bombas"][b]["q"] * x[b] for b in r["bombas"]) - r["consumo"])
            for r in inst["res"]]


def avalia(inst, x, alpha, cenario="A"):
    """Replica Solucao::funcaoAvaliacao. Cenario A: deficit de volume final penalizado (rho3 = rho);
    cenario B: sem cobranca do volume final (rho3 = 0)."""
    fa, fb = constantes(inst)
    c = custo_minuto(inst)
    energia = float((c * x).sum())
    inter = interrupcoes(x)
    exc = falta = var = 0.0
    for r, v in zip(inst["res"], niveis(inst, x)):
        falta += np.maximum(r["vmin"] - v, 0).sum()
        exc += np.maximum(v - r["vmax"], 0).sum()
        var += max(r["vini"] - v[-1], 0)
    fc = sum(r["vmax"] for r in inst["res"])
    qmin = min(b["q"] * QUANT_MIN for b in inst["bombas"])  # calculaPenalidadeDura = Fc / qMin
    rho = fc / qmin
    rho3 = rho if cenario == "A" else 0.0
    f = alpha * energia / fa + (1 - alpha) * inter / fb + (rho * (exc + falta) + rho3 * var) / fc
    valida = exc < 1e-3 and falta < 1e-3 and (var < 1e-3 or cenario == "B")
    return dict(f=float(f), niveis_ok=bool(exc < 1e-3 and falta < 1e-3), deficit_final=float(var), energia=energia,
                interrupcoes=inter, parcela_inter=(1 - alpha) * inter / fb, valida=bool(valida))


def bang_bang(inst):
    """Mesma logica de solucaoBangBang (construcao.cpp)."""
    x = np.zeros((len(inst["bombas"]), inst["n"]), int)
    for r in inst["res"]:
        fluxo = sum(inst["bombas"][b]["q"] * QUANT_MIN for b in r["bombas"])
        nivel, ativas = r["vini"], False
        for h in range(inst["n"]):
            base, bombeado = nivel - r["consumo"][h], 0.0
            for _ in range(PASSOS):
                if ativas and base + fluxo + bombeado > r["vmax"]:
                    ativas = False
                    break
                if base + bombeado < r["vmin"]:
                    ativas = True
                if ativas:
                    for b in r["bombas"]:
                        x[b, h] = min(60, x[b, h] + QUANT_MIN)
                    bombeado += fluxo
            nivel = base + bombeado
    return x


def resolve_reservatorio(inst, r, alpha, inteiro=True, tempo=60, cenario="A"):
    """MIP de um reservatorio (eles sao independentes). Variaveis por (bomba, hora):
    x = passos de 10 min, on, cheia, troca liga/desliga, lacuna."""
    n, B = inst["n"], len(r["bombas"])
    N = B * n
    X, ON, CH, TR, LA = (k * N for k in range(5))
    fa, fb = constantes(inst)
    c = custo_minuto(inst)
    obj = np.zeros(5 * N)
    for j, b in enumerate(r["bombas"]):
        obj[X + j * n: X + (j + 1) * n] = alpha * c[b] * QUANT_MIN / fa
    obj[TR:TR + N] = (1 - alpha) / fb
    obj[LA:LA + N] = 2 * (1 - alpha) / fb
    linhas, lo, hi = [], [], []

    def add(coef, a=-np.inf, b=np.inf):
        linhas.append(coef); lo.append(a); hi.append(b)

    for j in range(B):
        for h in range(n):
            i = j * n + h
            add({X + i: 1, ON + i: -PASSOS}, b=0)
            add({X + i: 1, ON + i: -1}, a=0)
            add({X + i: 1, CH + i: -PASSOS}, a=0)
            if h + 1 < n:
                add({TR + i: 1, ON + i: -1, ON + i + 1: 1}, a=0)
                add({TR + i: 1, ON + i: 1, ON + i + 1: -1}, a=0)
            if 0 < h < n - 1:
                add({LA + i: 1, ON + i - 1: -1, ON + i: -1, ON + i + 1: -1, CH + i: 1}, a=-2)
    acum, coef = 0.0, {}
    for h in range(n):
        for j, b in enumerate(r["bombas"]):
            coef[X + j * n + h] = inst["bombas"][b]["q"] * QUANT_MIN
        acum += r["consumo"][h]
        minimo = max(r["vmin"], r["vini"]) if (h == n - 1 and cenario == "A") else r["vmin"]  # A: final >= inicial; B: livre
        add(dict(coef), a=minimo - r["vini"] + acum, b=r["vmax"] - r["vini"] + acum)
    A = lil_matrix((len(linhas), 5 * N))
    for k, linha in enumerate(linhas):
        for col, val in linha.items():
            A[k, col] = val
    ub = np.ones(5 * N); ub[X:X + N] = PASSOS
    integ = np.zeros(5 * N)
    if inteiro:
        integ[:3 * N] = 1
    sol = milp(obj, constraints=LinearConstraint(A.tocsr(), lo, hi), bounds=Bounds(0, ub),
               integrality=integ, options=dict(time_limit=tempo, mip_rel_gap=1e-7))
    return sol


def resolve(inst, alpha, tempo=60, cenario="A"):
    x = np.zeros((len(inst["bombas"]), inst["n"]), int)
    limite_inf = lp = 0.0
    provado, t0 = True, time.time()
    for r in inst["res"]:
        rel = resolve_reservatorio(inst, r, alpha, inteiro=False, cenario=cenario)
        sol = resolve_reservatorio(inst, r, alpha, tempo=tempo, cenario=cenario)
        if rel.status == 2 or sol.x is None:
            return None
        lp += rel.fun
        limite_inf += sol.mip_dual_bound if sol.mip_dual_bound is not None else rel.fun
        provado &= sol.status == 0
        for j, b in enumerate(r["bombas"]):
            x[b] = np.rint(sol.x[j * inst["n"]:(j + 1) * inst["n"]]).astype(int) * QUANT_MIN
    av = avalia(inst, x, alpha, cenario)
    assert av["valida"], "solucao do MIP invalida no avaliador"
    return dict(x=x, f=av["f"], interrupcoes=av["interrupcoes"], parcela_inter=av["parcela_inter"],
                limite_inferior=float(limite_inf), limite_lp=float(lp), provado_otimo=bool(provado),
                tempo_s=round(time.time() - t0, 1))
