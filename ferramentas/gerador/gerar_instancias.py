#!/usr/bin/env python3
"""Gerador de instancias TWLS. Uso (na raiz do projeto):
python3 ferramentas/gerador/gerar_instancias.py --suite ferramentas/gerador/suite.json \\
        --saida Instancia/Gerados --seed-base 2026
"""
import argparse, csv, json, os
import numpy as np
import modelo

N_HORAS = 24
Q_MIN, Q_MAX = 11.0, 310.0
H = np.arange(N_HORAS)


def gauss(centro, sigma):
    d = np.minimum(np.abs(H - centro), N_HORAS - np.abs(H - centro))  # distancia circular
    return np.exp(-d ** 2 / (2 * sigma ** 2))


def perfil_demanda(nome):
    if nome == "duplo_pico":
        f = 0.35 + 1.0 * gauss(9, 1.8) + 0.9 * gauss(18.5, 1.8)
    elif nome == "plano":
        f = np.ones(N_HORAS)
    elif nome == "noturno":
        f = np.where((H >= 22) | (H < 6), 1.35, 0.35)
    elif nome == "coincidente":
        f = 0.45 + 1.4 * gauss(19.5, 1.5)
    else:
        raise ValueError(nome)
    return f / f.mean()


def tarifa(nome):
    t = np.full(N_HORAS, 0.14)
    if nome == "pico_unico":
        t[18:21] = 0.742
    elif nome == "dois_picos":
        t[10:18] = 0.30; t[7:10] = 0.742; t[18:21] = 0.742
    elif nome == "tres_patamares":
        t[7:18] = 0.30; t[18:] = 0.742
    elif nome == "quase_plana":
        t[18:21] = 0.175
    else:
        raise ValueError(nome)
    return t


def sorteia_bombas(rng, n, het):
    if het == "baixa":
        q0, h0, e0 = rng.uniform(20, 80), rng.uniform(34, 52), rng.uniform(0.68, 0.76)
        q = q0 * rng.uniform(0.92, 1.08, n)
        h = h0 + rng.uniform(-3, 3, n)
        e = e0 + rng.uniform(-0.015, 0.015, n)
    else:  # vazoes em razao 1:8 entre a menor e a maior
        q0 = rng.uniform(Q_MIN * 1.1, Q_MAX / 8)
        expo = np.linspace(0, 1, n)
        if n > 2:
            expo[1:-1] += rng.uniform(-0.3, 0.3, n - 2) / (n - 1)
        q = rng.permutation(q0 * 8 ** expo)
        h = rng.uniform(30, 58, n)
        e = rng.uniform(0.65, 0.78, n)
    return [dict(q=round(float(a), 2), h=round(float(b), 2), ef=round(float(c), 3)) for a, b, c in zip(q, h, e)]


def monta(cfg, seed_base, fator_rho):
    """Sorteia a instancia. Os fluxos aleatorios sao separados por reservatorio e por finalidade,
    para que G01-G07 (mesma familia) tenham as mesmas bombas e o mesmo ruido."""
    reservs = []
    for k, rc in enumerate(cfg["reservatorios"]):
        chave = [seed_base, cfg["familia"], cfg["tentativa"], k]
        bombas = sorteia_bombas(np.random.default_rng(chave + [0]), rc["bombas"], cfg["heterogeneidade"])
        ruido = np.random.default_rng(chave + [1]).lognormal(0, cfg["ruido"], N_HORAS)
        rho = rc["rho"] * fator_rho
        qtot = sum(b["q"] for b in bombas)
        forma = perfil_demanda(rc["perfil"]) * ruido
        forma /= forma.mean()
        if "pico_cap" in rc:  # ajusta a amplitude para atingir pico/capacidade
            k_amp = (rc["pico_cap"] / rho - 1) / (forma.max() - 1)
            forma = 1 + k_amp * (forma - 1)
            assert forma.min() > 0, f"{cfg['id']}: pico_cap incompativel com o perfil"
        consumo = np.round(forma * rho * qtot, 2)
        banda = rc["banda_h"] * consumo.max()
        vmax = round(float(banda / (1 - rc["vmin_frac"])), 2)
        vmin = round(float(vmax * rc["vmin_frac"]), 2)
        vini = round(float(vmin + rc["pos_inicial"] * (vmax - vmin)), 2)
        reservs.append(dict(bombas=bombas, consumo=consumo, vmax=vmax, vmin=vmin, vini=vini, rho_alvo=rho))
    return reservs


def grava(cfg, reservs, pasta, seed_base):
    arq, arq_c = (os.path.join(pasta, cfg["id"] + s) for s in (".txt", "CONSUMO.txt"))
    L = [f"# {cfg['id']} - {cfg['descricao']} (seed-base {seed_base}, tentativa {cfg['tentativa']})",
         f"n {N_HORAS}", "v " + " ".join(f"{t:g}" for t in tarifa(cfg["tarifa"])),
         "# r vmax vini vmin"]
    L += [f"r {r['vmax']:.2f} {r['vini']:.2f} {r['vmin']:.2f}" for r in reservs]
    L.append("# b eficiencia pot_kW fluxo_m3h htopo_mca ref_reservatorio")
    for k, r in enumerate(reservs):
        for b in r["bombas"]:
            pot = 9.81 * (b["q"] / 3600) * b["h"] / b["ef"]
            L.append(f"b {b['ef']:.3f} {pot:.3f} {b['q']:.2f} {b['h']:.2f} {k}")
    with open(arq, "w", newline="\n") as f:
        f.write("\n".join(L) + "\n")
    consumo = np.concatenate([r["consumo"] for r in reservs])
    with open(arq_c, "w", newline="\n") as f:
        f.write(f"{len(consumo)}\n" + "\n".join(f"{c:.2f}" for c in consumo) + "\n")
    return arq, arq_c


def gera(cfg, seed_base, pasta, tempo_mip):
    nvars = N_HORAS * sum(r["bombas"] for r in cfg["reservatorios"])
    assert nvars <= cfg["teto_vars"], f"{cfg['id']}: {nvars} variaveis acima do teto"
    rejeitadas = []
    if cfg.get("exigir_bb_invalido"):
        while True:  # sorteia de novo ate o Bang-Bang violar vmin/vmax (como validaSolucao)
            inst = modelo.le_instancia(*grava(cfg, monta(cfg, seed_base, 1.0), pasta, seed_base))
            if not modelo.avalia(inst, modelo.bang_bang(inst), 0.6)["niveis_ok"]:
                break
            rejeitadas.append(cfg["tentativa"])
            cfg = dict(cfg, tentativa=cfg["tentativa"] + 1)
            assert len(rejeitadas) < 200, f"{cfg['id']}: nenhum sorteio com Bang-Bang invalido"
    for reducao in range(11):
        reservs = monta(cfg, seed_base, 0.97 ** reducao)
        inst = modelo.le_instancia(*grava(cfg, reservs, pasta, seed_base))
        sols = {a: modelo.resolve(inst, a, tempo_mip) for a in cfg["alphas"] + ([0.3] if 0.3 not in cfg["alphas"] else [])}
        if all(sols.values()):
            break
    else:
        raise RuntimeError(f"{cfg['id']}: inviavel apos 10 reducoes de rho")
    xbb = modelo.bang_bang(inst)
    bb = {a: modelo.avalia(inst, xbb, a) for a in sols}
    t = tarifa(cfg["tarifa"])
    meta = dict(id=cfg["id"], conjunto=cfg["conjunto"], descricao=cfg["descricao"], seed_base=seed_base,
                semente=[seed_base, cfg["familia"], cfg["tentativa"]], reducoes_rho=reducao, tentativas_rejeitadas=rejeitadas,
                parametros=cfg, variaveis=nvars, razao_tarifaria=round(float(t.max() / t.min()), 3),
                reservatorios=[], referencia={})
    for r, ri in zip(reservs, inst["res"]):
        cap = sum(b["q"] for b in r["bombas"])
        meta["reservatorios"].append(dict(
            bombas=r["bombas"], vmax=r["vmax"], vmin=r["vmin"], vini=r["vini"],
            rho=round(float(r["consumo"].sum() / (24 * cap)), 4),
            pico_consumo_sobre_capacidade=round(float(r["consumo"].max() / cap), 4),
            banda_h=round(float((r["vmax"] - r["vmin"]) / r["consumo"].max()), 3)))
    for a, s in sols.items():
        nv = modelo.niveis(inst, s["x"])
        meta["referencia"][str(a)] = dict(
            f_mip=s["f"], limite_inferior=s["limite_inferior"], limite_lp=s["limite_lp"],
            provado_otimo=s["provado_otimo"], tempo_mip_s=s["tempo_s"], interrupcoes=s["interrupcoes"],
            parcela_interrupcoes=s["parcela_inter"] / s["f"],
            bang_bang_valido=bb[a]["valida"], bang_bang_niveis_ok=bb[a]["niveis_ok"],
            bang_bang_deficit_final=bb[a]["deficit_final"], bang_bang_f=bb[a]["f"],
            horas_em_vmin=[[int(h) for h in np.where(v <= r["vmin"] + 0.01 * (r["vmax"] - r["vmin"]))[0]]
                           for v, r in zip(nv, inst["res"])],
            horas_em_vmax=[[int(h) for h in np.where(v >= r["vmax"] - 0.01 * (r["vmax"] - r["vmin"]))[0]]
                           for v, r in zip(nv, inst["res"])],
            solucao=s["x"].tolist())
    with open(os.path.join(pasta, cfg["id"] + ".meta.json"), "w") as f:
        json.dump(meta, f, indent=1)
    return meta


def resumo(metas, pasta):
    with open(os.path.join(pasta, "suite_resumo.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow("id variaveis reservatorios alpha rho pico_cap banda_h razao_tarifa f_mip limite_inferior "
                   "limite_lp provado tempo_mip_s interrupcoes parcela_inter bb_niveis_ok bb_deficit_final bb_f reducoes_rho tentativa".split())
        for m in metas:
            junta = lambda k: ";".join(f"{r[k]:.2f}" for r in m["reservatorios"])
            for a in m["parametros"]["alphas"]:
                s = m["referencia"][str(a)]
                w.writerow([m["id"], m["variaveis"], len(m["reservatorios"]), a, junta("rho"),
                            junta("pico_consumo_sobre_capacidade"), junta("banda_h"), m["razao_tarifaria"],
                            f"{s['f_mip']:.6f}", f"{s['limite_inferior']:.6f}", f"{s['limite_lp']:.6f}",
                            int(s["provado_otimo"]), s["tempo_mip_s"], s["interrupcoes"],
                            f"{s['parcela_interrupcoes']:.3f}", int(s["bang_bang_niveis_ok"]), f"{s['bang_bang_deficit_final']:.2f}",
                            f"{s['bang_bang_f']:.6f}", m["reducoes_rho"], m["parametros"]["tentativa"]])


def main():
    aqui = os.path.dirname(os.path.abspath(__file__))
    p = argparse.ArgumentParser()
    p.add_argument("--suite", default=os.path.join(aqui, "suite.json"))
    p.add_argument("--saida", default="Instancia/Gerados")
    p.add_argument("--saida-calibracao", default="Instancia/Calibracao")
    p.add_argument("--seed-base", type=int, default=2026)
    p.add_argument("--tempo-mip", type=float, default=60, help="limite por reservatorio (s)")
    p.add_argument("--apenas", nargs="*", help="ids a gerar (padrao: todos)")
    a = p.parse_args()
    suite = json.load(open(a.suite))
    pastas = dict(teste=a.saida, calibracao=a.saida_calibracao)
    for pasta in pastas.values():
        os.makedirs(pasta, exist_ok=True)
    for cfg in suite:
        if a.apenas and cfg["id"] not in a.apenas:
            continue
        m = gera(cfg, a.seed_base, pastas[cfg["conjunto"]], a.tempo_mip)
        s = m["referencia"][str(cfg["alphas"][0])]
        print(f"{m['id']}: {m['variaveis']:3d} vars  f*={s['f_mip']:.5f}  LB={s['limite_inferior']:.5f} "
              f"otimo={s['provado_otimo']}  inter={s['parcela_interrupcoes']:.1%}  BB niveis_ok={s['bang_bang_niveis_ok']} deficit={s['bang_bang_deficit_final']:.1f} "
              f"BB f={s['bang_bang_f']:.4f}  red={m['reducoes_rho']}  t={s['tempo_mip_s']}s", flush=True)
    for conj, pasta in pastas.items():
        metas = [json.load(open(os.path.join(pasta, c["id"] + ".meta.json"))) for c in suite
                 if c["conjunto"] == conj and os.path.exists(os.path.join(pasta, c["id"] + ".meta.json"))]
        resumo(metas, pasta)


if __name__ == "__main__":
    main()
