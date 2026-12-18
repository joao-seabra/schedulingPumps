"""Replica, em Python, o parser, a funcao objetivo e o Bang-Bang do C++ (solucao.cpp, construcao.cpp)."""
import numpy as np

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
