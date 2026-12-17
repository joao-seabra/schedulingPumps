#!/usr/bin/env python3
"""Gerador de instancias artificiais TWLS (secao 6 do artigo).

Uso (na raiz do projeto):
    python3 ferramentas/gerador/gerar_instancias.py --saida Instancia/Gerados --seed-base 2026

Convencoes alinhadas ao artigo:
  - N = 24 horas, passo de 10 min, regime horario verde (so ponta e fora de ponta);
  - tarifas de Vieira et al. (2018): R$ 0,7491/kWh na ponta e R$ 0,1409/kWh fora dela;
  - ponta padrao das 18h as 20h59 (a distribuidora pode defini-la de outra forma: ha instancias
    com a ponta deslocada);
  - reservatorios independentes, bombas de vazao e eficiencia constantes;
  - alpha = 0,5 (padrao dos experimentos);
  - referencia exata (MIP) nos DOIS cenarios de volume final: A (V_N >= V_0) e B (sem exigencia).
Formato de saida identico ao lido por leInstancia() (arquivo .txt, CONSUMO.txt) + .meta.json.
"""
import argparse, csv, json, os
import numpy as np
import modelo

N_HORAS = 24
Q_MIN, Q_MAX = 11.0, 310.0  # faixa de vazoes (m3/h) das instancias anteriores
H = np.arange(N_HORAS)
T_FORA, T_PONTA = 0.1409, 0.7491  # R$/kWh (Vieira et al., 2018)
ALPHA = 0.5


def gauss(centro, sigma):
    d = np.minimum(np.abs(H - centro), N_HORAS - np.abs(H - centro))  # distancia circular
    return np.exp(-d ** 2 / (2 * sigma ** 2))


PERFIS = {
    "duplo_pico": lambda: 0.35 + 1.0 * gauss(9, 1.8) + 0.9 * gauss(18.5, 1.8),   # manha e fim de tarde
    "plano": lambda: np.ones(N_HORAS),
    "noturno": lambda: np.where((H >= 22) | (H < 6), 1.35, 0.35),                 # longe da ponta
    "coincidente": lambda: 0.45 + 1.4 * gauss(19.5, 1.5),                         # pico dentro da ponta
    "matutino": lambda: 0.40 + 1.5 * gauss(7.5, 1.6),                             # pico antes da ponta
}


def perfil_demanda(nome):
    f = PERFIS[nome]()
    return f / f.mean()


def tarifa(t):
    """t = dict(ponta_inicio, ponta_fim, razao). Duas tarifas apenas (horario verde).
    razao = ponta/fora de ponta; omitida -> valores de Vieira et al. (2018)."""
    ini, fim = t.get("ponta_inicio", 18), t.get("ponta_fim", 21)
    razao = t.get("razao")
    ponta = T_PONTA if razao is None else round(T_FORA * razao, 4)
    v = np.full(N_HORAS, T_FORA)
    v[ini:fim] = ponta
    return v


def sorteia_bombas(rng, n, het):
    if het == "baixa":
        q0, h0, e0 = rng.uniform(20, 80), rng.uniform(34, 52), rng.uniform(0.68, 0.76)
        q = q0 * rng.uniform(0.92, 1.08, n)
        h = h0 + rng.uniform(-3, 3, n)
        e = e0 + rng.uniform(-0.015, 0.015, n)
    else:
        razao = {"media": 3.0, "alta": 8.0}[het]   # vazao maior / menor
        q0 = rng.uniform(Q_MIN * 1.1, Q_MAX / razao)
        expo = np.linspace(0, 1, n)
        if n > 2:
            expo[1:-1] += rng.uniform(-0.3, 0.3, n - 2) / (n - 1)
        q = rng.permutation(q0 * razao ** expo)
        h = rng.uniform(30, 58, n)
        e = rng.uniform(0.65, 0.78, n)
    return [dict(q=round(float(a), 2), h=round(float(b), 2), ef=round(float(c), 3)) for a, b, c in zip(q, h, e)]


def monta(cfg, seed_base, fator_rho):
    """Sorteia a instancia. Fluxos aleatorios separados por reservatorio e finalidade: instancias da
    mesma familia compartilham bombas e ruido (variacao de um fator por vez)."""
    reservs = []
    for k, rc in enumerate(cfg["reservatorios"]):
        chave = [seed_base, cfg["familia"], cfg["tentativa"], k]
        het = rc.get("heterogeneidade", cfg.get("heterogeneidade", "baixa"))
        bombas = sorteia_bombas(np.random.default_rng(chave + [0]), rc["bombas"], het)
        ruido = np.random.default_rng(chave + [1]).lognormal(0, cfg.get("ruido", 0.1), N_HORAS)
        rho = rc["rho"] * fator_rho
        qtot = sum(b["q"] for b in bombas)
        forma = perfil_demanda(rc["perfil"]) * ruido
        forma /= forma.mean()
        if "pico_cap" in rc:  # amplitude ajustada para atingir (pico de consumo)/(capacidade)
            k_amp = (rc["pico_cap"] / rho - 1) / (forma.max() - 1)
            forma = 1 + k_amp * (forma - 1)
            assert forma.min() > 0, f"{cfg['id']}: pico_cap incompativel com o perfil"
        consumo = np.round(forma * rho * qtot, 2)
        banda = rc["banda_h"] * consumo.max()       # (vmax - vmin) em horas do maior consumo horario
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


def caracteriza(cfg, reservs, inst):
    """Descritores da instancia (tabela de caracterizacao do artigo)."""
    t = tarifa(cfg["tarifa"])
    ponta = t > t.min() + 1e-12
    out = []
    for r, ri in zip(reservs, inst["res"]):
        q = np.array([b["q"] for b in r["bombas"]])
        cap = q.sum()
        cons = r["consumo"]
        out.append(dict(
            bombas=r["bombas"], vmax=r["vmax"], vmin=r["vmin"], vini=r["vini"],
            rho=round(float(cons.sum() / (24 * cap)), 4),
            pico_consumo_sobre_capacidade=round(float(cons.max() / cap), 4),
            banda_h=round(float((r["vmax"] - r["vmin"]) / cons.max()), 3),
            pos_inicial=round(float((r["vini"] - r["vmin"]) / (r["vmax"] - r["vmin"])), 3),
            cv_vazao=round(float(q.std() / q.mean()), 3),
            razao_vazoes=round(float(q.max() / q.min()), 2),
            consumo_na_ponta=round(float(cons[ponta].sum() / cons.sum()), 3),  # 0,125 = proporcional
            volume_util_em_dias_de_consumo=round(float((r["vmax"] - r["vmin"]) / cons.sum()), 3)))
    return out


def gera(cfg, seed_base, pasta, tempo_mip):
    nvars = N_HORAS * sum(r["bombas"] for r in cfg["reservatorios"])
    rejeitadas = []
    if cfg.get("exigir_bb_invalido"):
        while True:  # sorteia de novo ate o Bang-Bang violar vmin/vmax
            inst = modelo.le_instancia(*grava(cfg, monta(cfg, seed_base, 1.0), pasta, seed_base))
            if not modelo.avalia(inst, modelo.bang_bang(inst), ALPHA)["niveis_ok"]:
                break
            rejeitadas.append(cfg["tentativa"])
            cfg = dict(cfg, tentativa=cfg["tentativa"] + 1)
            assert len(rejeitadas) < 200, f"{cfg['id']}: nenhum sorteio com Bang-Bang invalido"
    alphas = cfg.get("alphas", [ALPHA])
    for reducao in range(11):  # se inviavel, reduz o consumo em 3% por vez
        reservs = monta(cfg, seed_base, 0.97 ** reducao)
        inst = modelo.le_instancia(*grava(cfg, reservs, pasta, seed_base))
        sols = {(a, c): modelo.resolve(inst, a, tempo_mip, c) for a in alphas for c in "AB"}
        if all(sols.values()):
            break
    else:
        raise RuntimeError(f"{cfg['id']}: inviavel apos 10 reducoes de rho")
    xbb = modelo.bang_bang(inst)
    t = tarifa(cfg["tarifa"])
    meta = dict(id=cfg["id"], conjunto=cfg["conjunto"], descricao=cfg["descricao"], eixo=cfg.get("eixo", ""),
                seed_base=seed_base, semente=[seed_base, cfg["familia"], cfg["tentativa"]],
                reducoes_rho=reducao, tentativas_rejeitadas=rejeitadas, parametros=cfg, variaveis=nvars,
                n_reservatorios=len(reservs), n_bombas=len(inst["bombas"]),
                tarifa=dict(ponta_inicio=cfg["tarifa"].get("ponta_inicio", 18), ponta_fim=cfg["tarifa"].get("ponta_fim", 21),
                            fora=float(t.min()), ponta=float(t.max()), razao=round(float(t.max() / t.min()), 3)),
                reservatorios=caracteriza(cfg, reservs, inst), referencia={})
    for (a, c), s in sols.items():
        nv = modelo.niveis(inst, s["x"])
        bb = modelo.avalia(inst, xbb, a, c)
        meta["referencia"].setdefault(str(a), {})[c] = dict(
            f_mip=s["f"], limite_inferior=s["limite_inferior"], limite_lp=s["limite_lp"],
            provado_otimo=s["provado_otimo"], tempo_mip_s=s["tempo_s"], interrupcoes=s["interrupcoes"],
            parcela_interrupcoes=s["parcela_inter"] / s["f"],
            volume_final_sobre_inicial=[round(float(v[-1] / r["vini"]), 4) for v, r in zip(nv, inst["res"])],
            bang_bang_niveis_ok=bb["niveis_ok"], bang_bang_valido=bb["valida"],
            bang_bang_deficit_final=bb["deficit_final"], bang_bang_f=bb["f"],
            solucao=s["x"].tolist())
    for a in alphas:  # sensibilidade ao cenario: quanto o cenario A encarece a solucao otima
        ra = meta["referencia"][str(a)]
        ra["sensibilidade_cenario"] = (ra["A"]["f_mip"] - ra["B"]["f_mip"]) / ra["A"]["f_mip"]
    with open(os.path.join(pasta, cfg["id"] + ".meta.json"), "w") as f:
        json.dump(meta, f, indent=1)
    return meta


def resumo(metas, pasta):
    cab = ("id eixo descricao variaveis reservatorios bombas ponta razao_tarifa alpha rho pico_cap banda_h pos_inicial "
           "cv_vazao consumo_na_ponta fA_mip fA_lb fA_provado fB_mip fB_lb fB_provado sens_cenario "
           "inter_A inter_B bbA_niveis_ok bbA_f bbB_f").split()
    with open(os.path.join(pasta, "suite_resumo.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cab)
        for m in metas:
            junta = lambda k: ";".join(f"{r[k]:.2f}" for r in m["reservatorios"])
            for a in m["parametros"].get("alphas", [ALPHA]):
                s = m["referencia"][str(a)]
                A, B = s["A"], s["B"]
                w.writerow([m["id"], m["eixo"], m["descricao"], m["variaveis"], m["n_reservatorios"], m["n_bombas"],
                            f"{m['tarifa']['ponta_inicio']}-{m['tarifa']['ponta_fim'] - 1}h", m["tarifa"]["razao"], a,
                            junta("rho"), junta("pico_consumo_sobre_capacidade"), junta("banda_h"), junta("pos_inicial"),
                            junta("cv_vazao"), junta("consumo_na_ponta"),
                            f"{A['f_mip']:.6f}", f"{A['limite_inferior']:.6f}", int(A["provado_otimo"]),
                            f"{B['f_mip']:.6f}", f"{B['limite_inferior']:.6f}", int(B["provado_otimo"]),
                            f"{s['sensibilidade_cenario']:.3f}", A["interrupcoes"], B["interrupcoes"],
                            int(A["bang_bang_niveis_ok"]), f"{A['bang_bang_f']:.6f}", f"{B['bang_bang_f']:.6f}"])


def main():
    aqui = os.path.dirname(os.path.abspath(__file__))
    p = argparse.ArgumentParser()
    p.add_argument("--suite", default=os.path.join(aqui, "suite.json"))
    p.add_argument("--saida", default="Instancia/Gerados")
    p.add_argument("--saida-calibracao", default="Instancia/Calibracao")
    p.add_argument("--seed-base", type=int, default=2026)
    p.add_argument("--tempo-mip", type=float, default=60, help="limite por reservatorio e cenario (s)")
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
        s = m["referencia"][str(cfg.get("alphas", [ALPHA])[0])]
        print(f"{m['id']}: {m['variaveis']:3d} vars  fA*={s['A']['f_mip']:.5f} (otimo={s['A']['provado_otimo']})  "
              f"fB*={s['B']['f_mip']:.5f} (otimo={s['B']['provado_otimo']})  sens={s['sensibilidade_cenario']:.1%}  "
              f"BB(A) niveis_ok={s['A']['bang_bang_niveis_ok']} fBB={s['A']['bang_bang_f']:.4f}  red={m['reducoes_rho']}", flush=True)
    for conj, pasta in pastas.items():
        metas = [json.load(open(os.path.join(pasta, c["id"] + ".meta.json"))) for c in suite
                 if c["conjunto"] == conj and os.path.exists(os.path.join(pasta, c["id"] + ".meta.json"))]
        if metas:
            resumo(metas, pasta)


if __name__ == "__main__":
    main()
