#!/usr/bin/env python3
"""Analise dos CSVs gerados por executar_experimento.py.

  python3 experimentos/analisar_resultados.py --pasta resultados_completo

Gera, em <pasta>/analise/:
  figuras/   convergencia, desvio percentual relativo (RPD), diagrama de
             diferenca critica e matriz de vitorias
  tabelas/   RPD, testes de normalidade/homogeneidade, testes parametricos e
             nao parametricos (por instancia e entre instancias)
  relatorio.md

Graficos TTT (time-to-target): para cada instancia, o tempo que cada execucao
levou para chegar a um alvo derivado da BKS. A BKS e a menor FO das pastas
resultados_comparativo* (ou das informadas em --bks). Como o problema e de
minimizacao, a qualidade q vira o alvo BKS * (2 - q): 85% = BKS + 15%,
90% = BKS + 10% e 95% = BKS + 5%.

Definicao: RPD = 100 * (f - f_melhor_conhecida) / f_melhor_conhecida, onde a
melhor conhecida e a menor FO avaliada na instancia (melhor_por_instancia.csv).
Para a media, f e a FO media: RPD_medio = 100 * (f_medio - f_bk) / f_bk.

Dependencias: numpy, pandas, scipy (>= 1.7), matplotlib.
"""
import argparse
import itertools
import json
import sys
import warnings
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

warnings.filterwarnings("ignore")

ORDEM = ["SA", "SA_pr", "ILS", "ILS_pr", "TABU", "TABU_pr", "BRKGA", "BRKGA_pr", "IG", "IG_pr"]
CORES = {"SA": "tab:blue", "ILS": "tab:orange", "TABU": "tab:green", "BRKGA": "tab:red", "IG": "tab:purple"}


def estilo(m):
    """Mesma cor para o metodo e sua versao com path relinking (tracejada)."""
    return dict(color=CORES.get(m.replace("_pr", ""), "gray"), ls="--" if m.endswith("_pr") else "-")


# --------------------------------------------------------------------------- dados
def carrega(pasta):
    csv = pasta / "csv"
    for nome in ("execucoes", "convergencia", "melhor_por_instancia"):
        if not (csv / f"{nome}.csv").exists():
            sys.exit(f"Nao encontrei {csv / (nome + '.csv')}. Rode o executor antes.")
    ex = pd.read_csv(csv / "execucoes.csv")
    cv = pd.read_csv(csv / "convergencia.csv")
    best = pd.read_csv(csv / "melhor_por_instancia.csv").set_index("instancia")["fo"]
    meta = pasta / "metadados.json"
    if meta.exists():
        limites = json.loads(meta.read_text(encoding="utf-8"))["config"]["limites"]
    else:
        limites = sorted(pd.read_csv(csv / "resumo.csv")["limite_s"].unique())
    ex = ex[ex.fase == "principal"].copy()
    cv = cv[cv.fase == "principal"].sort_values(["id_execucao", "ponto"])
    metodos = [m for m in ORDEM if m in set(ex.metodo)]
    instancias = sorted(ex.instancia.unique())
    return ex, cv, best, sorted(limites), metodos, instancias


def melhor_conhecida(pasta, extras):
    """Melhor FO conhecida por instancia: menor valor entre a pasta analisada e
    as pastas de referencia extra (execucoes longas, por exemplo)."""
    base = pd.read_csv(pasta / "csv" / "melhor_por_instancia.csv").set_index("instancia")
    tab = base[["fo", "metodo", "fase", "semente", "limite_s", "tempo_encontrada_s"]].rename(
        columns={"fo": "fo_melhor_conhecida"})
    tab["origem"] = pasta.name
    tab["fo_na_pasta_principal"] = base.fo
    ini_m = pd.read_csv(pasta / "csv" / "execucoes.csv").groupby("instancia").fo_inicial.first()
    for e in extras:
        if not (e / "csv" / "melhor_por_instancia.csv").exists():
            sys.exit(f"Referencia extra sem csv/melhor_por_instancia.csv: {e}")
        outras = pd.read_csv(e / "csv" / "melhor_por_instancia.csv").set_index("instancia")
        ini_e = pd.read_csv(e / "csv" / "execucoes.csv").groupby("instancia").fo_inicial.first()
        comuns = [i for i in tab.index if i in outras.index]
        if not comuns:
            sys.exit(f"{e.name}: nenhuma instancia em comum com {pasta.name}.")
        # a solucao Bang-Bang e deterministica: FO inicial diferente = instancia diferente
        dif = [i for i in comuns if not np.isclose(ini_e[i], ini_m[i], rtol=1e-9)]
        if dif:
            sys.exit(f"{e.name}: a FO inicial difere da pasta principal em {dif}; "
                     "as instancias nao sao as mesmas.")
        faltam = [i for i in tab.index if i not in outras.index]
        if faltam:
            print(f"AVISO: {e.name} nao tem as instancias {faltam}; elas mantem a melhor da pasta principal.")
        for i in comuns:
            if outras.at[i, "fo"] < tab.at[i, "fo_melhor_conhecida"] - 1e-9:
                tab.loc[i, ["fo_melhor_conhecida", "metodo", "fase", "semente", "limite_s",
                            "tempo_encontrada_s"]] = outras.loc[i, ["fo", "metodo", "fase", "semente",
                                                                     "limite_s", "tempo_encontrada_s"]].to_numpy()
                tab.at[i, "origem"] = e.name
    tab["melhora_pct_vs_principal"] = 100 * (tab.fo_na_pasta_principal - tab.fo_melhor_conhecida) \
        / tab.fo_na_pasta_principal
    return tab.reset_index()


def rpd(fo, inst, best):
    ref = best.loc[inst] if np.isscalar(inst) else best.loc[inst].to_numpy()
    return 100.0 * (fo - ref) / ref


def valores_por_limite(ex, cv, best, limites):
    """FO de cada execucao em cada limite. O maior usa a solucao retornada; os
    menores, a melhor FO que a curva de convergencia ja tinha nesse instante."""
    curvas = {k: (g.tempo_s.to_numpy(), g.fo.to_numpy()) for k, g in cv.groupby("id_execucao")}
    tmax = max(limites)
    linhas = []
    for r in ex.itertuples():
        t, fo = curvas[r.id_execucao]
        for lim in limites:
            v = r.fo_retornada if lim == tmax else fo[max(0, np.searchsorted(t, lim, side="right") - 1)]
            linhas.append((r.instancia, r.metodo, r.semente, lim, v, r.viavel if lim == tmax else np.nan))
    df = pd.DataFrame(linhas, columns=["instancia", "metodo", "semente", "limite_s", "fo", "viavel"])
    df["rpd"] = rpd(df.fo, df.instancia, best)
    return df


# --------------------------------------------------------------------------- utilidades
def holm(p):
    p = np.asarray(p, float)
    ok = ~np.isnan(p)
    out = np.full_like(p, np.nan)
    if ok.sum() == 0:
        return out
    v = p[ok]
    ordem = np.argsort(v)
    aj = np.minimum(1.0, (len(v) - np.arange(len(v))) * v[ordem])
    aj = np.maximum.accumulate(aj)
    res = np.empty_like(v)
    res[ordem] = aj
    out[ok] = res
    return out


def seguro(f, *a, **k):
    try:
        r = f(*a, **k)
        return float(r[0]), float(r[1])
    except Exception:
        return np.nan, np.nan


def welch_anova(grupos):
    k = len(grupos)
    n = np.array([len(g) for g in grupos], float)
    m = np.array([np.mean(g) for g in grupos])
    v = np.array([np.var(g, ddof=1) for g in grupos]) + 1e-18
    w = n / v
    W = w.sum()
    mb = (w * m).sum() / W
    A = (w * (m - mb) ** 2).sum() / (k - 1)
    t = ((1 - w / W) ** 2 / (n - 1)).sum()
    B = 1 + 2 * (k - 2) / (k ** 2 - 1) * t
    F = A / B
    df2 = (k ** 2 - 1) / (3 * t)
    return F, float(stats.f.sf(F, k - 1, df2))


def cliff(x, y):
    """Delta de Cliff (negativo: x tem valores menores, logo e melhor) e A12 de
    Vargha-Delaney para 'x melhor que y' (minimizacao)."""
    u = stats.mannwhitneyu(x, y, alternative="two-sided").statistic
    nm = len(x) * len(y)
    d = 2 * u / nm - 1
    return d, 1 - u / nm


def magnitude(d):
    d = abs(d)
    return "desprezivel" if d < 0.147 else "pequeno" if d < 0.33 else "medio" if d < 0.474 else "grande"


def tabela_md(df, fmt="{:.4g}"):
    cab = "| " + " | ".join(map(str, df.columns)) + " |"
    sep = "|" + "|".join("---" for _ in df.columns) + "|"
    linhas = []
    for _, r in df.iterrows():
        linhas.append("| " + " | ".join(fmt.format(v) if isinstance(v, (float, np.floating)) else str(v)
                                         for v in r) + " |")
    return "\n".join([cab, sep, *linhas])


class Saida:
    def __init__(self, raiz, formatos, dpi):
        self.fig = raiz / "figuras"
        self.tab = raiz / "tabelas"
        self.fig.mkdir(parents=True, exist_ok=True)
        self.tab.mkdir(parents=True, exist_ok=True)
        self.formatos, self.dpi = formatos, dpi

    def figura(self, f, nome):
        for ext in self.formatos:
            f.savefig(self.fig / f"{nome}.{ext}", dpi=self.dpi, bbox_inches="tight")
        plt.close(f)

    def csv(self, df, nome):
        df.to_csv(self.tab / f"{nome}.csv", index=False, encoding="utf-8")


# --------------------------------------------------------------------------- convergencia
def prepara_curvas(ex, cv, best):
    total = ex.set_index("id_execucao")[["avaliacoes", "limite_s"]]
    runs = {}
    for ident, g in cv.groupby("id_execucao"):
        inst, met = g.instancia.iat[0], g.metodo.iat[0]
        runs.setdefault((inst, met), []).append(dict(
            t=g.tempo_s.to_numpy(), av=g.avaliacoes.to_numpy(), fo=g.fo.to_numpy(),
            tot_av=total.at[ident, "avaliacoes"], tot_t=total.at[ident, "limite_s"]))
    return runs


def matriz_rpd(runs, inst, met, eixo, grade, best):
    """Linhas = execucoes; colunas = grade. NaN depois do fim de cada execucao."""
    linhas = []
    for r in runs[(inst, met)]:
        x = r["t"] if eixo == "tempo" else r["av"]
        fim = r["tot_t"] if eixo == "tempo" else r["tot_av"]
        v = r["fo"][np.clip(np.searchsorted(x, grade, side="right") - 1, 0, None)]
        linhas.append(np.where(grade <= fim * (1 + 1e-9), rpd(v, inst, best), np.nan))
    return np.vstack(linhas)


def escala_y(ax, tipo):
    if tipo == "symlog":
        ax.set_yscale("symlog", linthresh=0.1)
    elif tipo == "log":
        ax.set_yscale("log")


def rotulo_x(eixo):
    return "Tempo (s)" if eixo == "tempo" else "Avaliações da função objetivo"


def ajusta_y(ax, grade, medias, esc_y, ymax):
    """Recorta o eixo y: o inicio das curvas (Bang-Bang inviavel, RPD enorme)
    sairia pelo topo e esconderia a regiao que interessa."""
    if ymax is None:
        cauda = np.vstack(medias)[:, grade >= grade[-1] * 0.02]
        cauda = cauda[np.isfinite(cauda)]
        ymax = 1.5 * cauda.max() if cauda.size else None
    if ymax:
        ax.set_ylim(top=ymax)
    if esc_y in ("symlog", "linear"):
        ax.set_ylim(bottom=0)


def desenha_convergencia(ax, runs, inst, metodos, eixo, grade, best, esc_y, banda=True):
    medias = []
    for m in metodos:
        M = matriz_rpd(runs, inst, m, eixo, grade, best)
        media = M.mean(0)
        medias.append(media)
        ax.plot(grade, media, lw=1.4, label=m, **estilo(m))
        if banda:
            ax.fill_between(grade, np.percentile(M, 25, axis=0), np.percentile(M, 75, axis=0),
                            alpha=0.08, color=estilo(m)["color"], lw=0)
    ax.set_xscale("log")
    escala_y(ax, esc_y)
    ax.grid(alpha=0.3, which="both", lw=0.4)
    return medias


def figuras_convergencia(out, ex, cv, best, metodos, instancias, limites, esc_x, esc_y, ymax):
    runs = prepara_curvas(ex, cv, best)
    tmax = max(limites)
    grade_t = np.geomspace(tmax / 500, tmax, 300) if esc_x == "log" else np.linspace(0, tmax, 300)
    max_av = ex.avaliacoes.max()
    grade_av = np.geomspace(100, max_av, 300)

    # uma figura por instancia (tempo), com media e faixa interquartil
    for inst in instancias:
        f, ax = plt.subplots(figsize=(7, 4.3))
        medias = desenha_convergencia(ax, runs, inst, metodos, "tempo", grade_t, best, esc_y)
        if esc_x == "linear":
            ax.set_xscale("linear")
        ajusta_y(ax, grade_t, medias, esc_y, ymax)
        ax.set(xlabel=rotulo_x("tempo"), ylabel="RPD médio (%)", title=f"Convergência — {inst}")
        ax.legend(ncol=2, fontsize=8)
        out.figura(f, f"convergencia_{inst}")

    # todas as instancias em uma figura, por tempo e por avaliacoes
    for eixo, grade in (("tempo", grade_t), ("avaliacoes", grade_av)):
        n = len(instancias)
        nc = min(5, n)
        nl = int(np.ceil(n / nc))
        f, axs = plt.subplots(nl, nc, figsize=(3.6 * nc, 3.0 * nl), squeeze=False)
        for ax, inst in zip(axs.ravel(), instancias):
            medias = desenha_convergencia(ax, runs, inst, metodos, eixo, grade, best, esc_y, banda=False)
            if eixo == "tempo" and esc_x == "linear":
                ax.set_xscale("linear")
            ajusta_y(ax, grade, medias, esc_y, ymax)
            ax.set_title(inst, fontsize=10)
            ax.set_xlabel(rotulo_x(eixo), fontsize=8)
            ax.tick_params(labelsize=8)
        for ax in axs.ravel()[n:]:
            ax.axis("off")
        h, l = axs[0, 0].get_legend_handles_labels()
        f.supylabel("RPD médio (%)", fontsize=10)
        f.tight_layout()
        f.legend(h, l, loc="upper center", ncol=len(metodos), fontsize=9, bbox_to_anchor=(0.5, 0.0))
        out.figura(f, f"convergencia_todas_{eixo}")

    # media sobre as instancias
    for eixo, grade in (("tempo", grade_t), ("avaliacoes", grade_av)):
        f, ax = plt.subplots(figsize=(7, 4.3))
        geral = []
        for m in metodos:
            medias = np.vstack([matriz_rpd(runs, i, m, eixo, grade, best).mean(0) for i in instancias])
            geral.append(medias.mean(0))
            ax.plot(grade, geral[-1], lw=1.6, label=m, **estilo(m))
        ax.set_xscale("log")
        if eixo == "tempo" and esc_x == "linear":
            ax.set_xscale("linear")
        escala_y(ax, esc_y)
        ajusta_y(ax, grade, geral, esc_y, ymax)
        ax.grid(alpha=0.3, which="both", lw=0.4)
        ax.set(xlabel=rotulo_x(eixo), ylabel="RPD médio sobre as instâncias (%)",
               title="Convergência média (todas as instâncias)")
        ax.legend(ncol=2, fontsize=8)
        out.figura(f, f"convergencia_geral_{eixo}")


# --------------------------------------------------------------------------- RPD
def tabelas_rpd(out, vals, best, metodos):
    g = vals.groupby(["instancia", "metodo", "limite_s"])
    t = g.agg(n=("fo", "size"), fo_media=("fo", "mean"), fo_desvio=("fo", "std"),
              rpd_desvio=("rpd", "std"), rpd_mediana=("rpd", "median"),
              rpd_min=("rpd", "min"), rpd_max=("rpd", "max"),
              rpd_q1=("rpd", lambda x: np.percentile(x, 25)),
              rpd_q3=("rpd", lambda x: np.percentile(x, 75))).reset_index()
    t["fo_melhor_conhecida"] = t.instancia.map(best)
    t["rpd_medio"] = 100 * (t.fo_media - t.fo_melhor_conhecida) / t.fo_melhor_conhecida
    t["rpd_iqr"] = t.rpd_q3 - t.rpd_q1
    t = t[["instancia", "metodo", "limite_s", "n", "fo_melhor_conhecida", "fo_media", "fo_desvio",
           "rpd_medio", "rpd_desvio", "rpd_mediana", "rpd_iqr", "rpd_min", "rpd_max"]]
    t["metodo"] = pd.Categorical(t.metodo, metodos, ordered=True)
    t = t.sort_values(["limite_s", "instancia", "metodo"])
    out.csv(t, "rpd_por_instancia")

    geral = t.groupby(["metodo", "limite_s"], observed=True).agg(
        rpd_medio_das_instancias=("rpd_medio", "mean"), rpd_mediano_das_instancias=("rpd_medio", "median"),
        rpd_max_das_instancias=("rpd_medio", "max")).reset_index()
    out.csv(geral, "rpd_geral")
    return t, geral


def figuras_rpd(out, t, geral, vals, metodos, instancias, limites, lim):
    d = t[t.limite_s == lim]
    P = d.pivot(index="instancia", columns="metodo", values="rpd_medio")[metodos]
    S = d.pivot(index="instancia", columns="metodo", values="rpd_desvio")[metodos]

    # mapa de calor
    f, ax = plt.subplots(figsize=(1.0 * len(metodos) + 2, 0.55 * len(instancias) + 1.5))
    im = ax.imshow(P.to_numpy(), cmap="YlOrRd", aspect="auto")
    ax.set_xticks(range(len(metodos)), metodos, rotation=30, ha="right")
    ax.set_yticks(range(len(instancias)), P.index)
    for i in range(P.shape[0]):
        melhor = np.nanargmin(P.iloc[i].to_numpy())
        for j in range(P.shape[1]):
            ax.text(j, i, f"{P.iat[i, j]:.2f}", ha="center", va="center", fontsize=8,
                    fontweight="bold" if j == melhor else "normal")
    f.colorbar(im, ax=ax, label="RPD médio (%)")
    ax.set_title(f"RPD médio por instância e método (limite {lim:g} s; negrito = menor)")
    out.figura(f, "rpd_mapa_de_calor")

    # barras agrupadas com desvio padrao
    f, ax = plt.subplots(figsize=(max(7, 1.3 * len(instancias)), 4.3))
    w = 0.8 / len(metodos)
    for k, m in enumerate(metodos):
        e = estilo(m)
        ax.bar(np.arange(len(instancias)) + (k - (len(metodos) - 1) / 2) * w, P[m], w, yerr=S[m],
               color=e["color"], hatch="//" if m.endswith("_pr") else None, edgecolor="white" if not m.endswith("_pr") else "black",
               lw=0.4, capsize=1.5, error_kw=dict(lw=0.7), label=m, alpha=0.9)
    ax.set_xticks(range(len(instancias)), instancias)
    ax.set(ylabel="RPD médio (%) ± desvio padrão", title=f"Desvio percentual relativo à melhor conhecida ({lim:g} s)")
    ax.grid(axis="y", alpha=0.3)
    ax.legend(ncol=4, fontsize=8)
    out.figura(f, "rpd_barras")

    # boxplots por instancia
    v = vals[vals.limite_s == lim]
    n = len(instancias)
    nc = min(5, n)
    nl = int(np.ceil(n / nc))
    f, axs = plt.subplots(nl, nc, figsize=(3.6 * nc, 3.1 * nl), squeeze=False)
    for ax, inst in zip(axs.ravel(), instancias):
        dados = [v[(v.instancia == inst) & (v.metodo == m)].rpd.to_numpy() for m in metodos]
        bp = ax.boxplot(dados, patch_artist=True, widths=0.6, flierprops=dict(markersize=2.5))
        for patch, m in zip(bp["boxes"], metodos):
            patch.set(facecolor=estilo(m)["color"], alpha=0.55, hatch="//" if m.endswith("_pr") else None)
        for med in bp["medians"]:
            med.set_color("black")
        ax.set_xticks(range(1, len(metodos) + 1), metodos, rotation=60, fontsize=7)
        ax.set_title(inst, fontsize=10)
        ax.grid(axis="y", alpha=0.3)
    for ax in axs.ravel()[n:]:
        ax.axis("off")
    f.supylabel("RPD (%)", fontsize=10)
    f.tight_layout()
    out.figura(f, "rpd_boxplots")

    # sensibilidade ao limite de tempo
    if len(limites) > 1:
        f, ax = plt.subplots(figsize=(6, 4))
        for m in metodos:
            g = geral[geral.metodo == m].sort_values("limite_s")
            ax.plot(g.limite_s, g.rpd_medio_das_instancias, marker="o", ms=4, label=m, **estilo(m))
        ax.set_xscale("log")
        ax.set_xticks(limites, [f"{x:g}" for x in limites])
        ax.minorticks_off()
        escala_y(ax, "symlog")
        ax.grid(alpha=0.3)
        ax.set(xlabel="Limite de tempo (s)", ylabel="RPD médio sobre as instâncias (%)",
               title="Sensibilidade ao limite de tempo")
        ax.legend(ncol=2, fontsize=8)
        out.figura(f, "rpd_vs_limite")


# --------------------------------------------------------------------------- testes por instancia
def testes_por_instancia(out, vals, metodos, instancias, lim, alpha):
    v = vals[vals.limite_s == lim]
    normal, glob, pares = [], [], []
    for inst in instancias:
        gr = {m: v[(v.instancia == inst) & (v.metodo == m)].rpd.to_numpy() for m in metodos}
        gr = {m: x for m, x in gr.items() if len(x) > 1}
        for m, x in gr.items():
            w, p = seguro(stats.shapiro, x) if np.ptp(x) > 0 else (np.nan, np.nan)
            normal.append(dict(instancia=inst, metodo=m, n=len(x), shapiro_W=w, p=p,
                               normal=(p >= alpha) if not np.isnan(p) else ""))
        lst = list(gr.values())
        lev = seguro(stats.levene, *lst, center="median")
        an = seguro(stats.f_oneway, *lst)
        wa = seguro(welch_anova, lst)
        kw = seguro(stats.kruskal, *lst)
        glob.append(dict(instancia=inst, k=len(lst), levene_W=lev[0], levene_p=lev[1],
                         anova_F=an[0], anova_p=an[1], welch_anova_F=wa[0], welch_anova_p=wa[1],
                         kruskal_H=kw[0], kruskal_p=kw[1]))
        linhas = []
        for a, b in itertools.combinations(list(gr), 2):
            x, y = gr[a], gr[b]
            mw = seguro(stats.mannwhitneyu, x, y, alternative="two-sided")
            tw = seguro(stats.ttest_ind, x, y, equal_var=False)
            d, a12 = cliff(x, y) if np.ptp(np.r_[x, y]) > 0 else (0.0, 0.5)
            linhas.append(dict(instancia=inst, A=a, B=b, rpd_medio_A=x.mean(), rpd_medio_B=y.mean(),
                               rpd_mediana_A=np.median(x), rpd_mediana_B=np.median(y),
                               mw_U=mw[0], mw_p=mw[1], welch_t=tw[0], welch_p=tw[1],
                               delta_cliff=d, a12_A_melhor=a12, magnitude=magnitude(d)))
        pr = pd.DataFrame(linhas)
        pr["mw_p_holm"] = holm(pr.mw_p)
        pr["welch_p_holm"] = holm(pr.welch_p)
        pr["melhor_mw"] = np.where(pr.mw_p_holm < alpha, np.where(pr.delta_cliff < 0, pr.A, pr.B), "empate")
        pr["melhor_welch"] = np.where(pr.welch_p_holm < alpha,
                                      np.where(pr.rpd_medio_A < pr.rpd_medio_B, pr.A, pr.B), "empate")
        pares.append(pr)

    normal = pd.DataFrame(normal)
    glob = pd.DataFrame(glob)
    for c in ("levene", "anova", "welch_anova", "kruskal"):
        glob[f"{c}_p_holm"] = holm(glob[f"{c}_p"])
    pares = pd.concat(pares, ignore_index=True)
    out.csv(normal, "normalidade_shapiro")
    out.csv(glob, "testes_globais_por_instancia")
    out.csv(pares, "comparacoes_pareadas_por_instancia")
    return normal, glob, pares


def matriz_vitorias(out, pares, metodos, coluna, nome, titulo):
    W = pd.DataFrame(0, index=metodos, columns=metodos)
    for r in pares.itertuples():
        melhor = getattr(r, coluna)
        if melhor == r.A:
            W.at[r.A, r.B] += 1
        elif melhor == r.B:
            W.at[r.B, r.A] += 1
    f, ax = plt.subplots(figsize=(0.9 * len(metodos) + 2, 0.8 * len(metodos) + 1.2))
    im = ax.imshow(W.to_numpy(), cmap="Blues", vmin=0)
    ax.set_xticks(range(len(metodos)), metodos, rotation=30, ha="right")
    ax.set_yticks(range(len(metodos)), metodos)
    for i in range(len(metodos)):
        for j in range(len(metodos)):
            if i != j:
                ax.text(j, i, int(W.iat[i, j]), ha="center", va="center", fontsize=9,
                        color="white" if W.iat[i, j] > W.to_numpy().max() / 2 else "black")
    ax.set(xlabel="método da coluna (perde)", ylabel="método da linha (vence)", title=titulo)
    f.colorbar(im, ax=ax, label="nº de instâncias")
    out.figura(f, nome)
    W.index.name = "vence_de"
    out.csv(W.reset_index(), nome)
    return W


# --------------------------------------------------------------------------- testes entre instancias
def nemenyi_p(dif, k, N):
    q = dif / np.sqrt(k * (k + 1) / (6.0 * N)) * np.sqrt(2)
    return float(stats.studentized_range.sf(q, k, np.inf))


def diagrama_cd(ranks, cd, out, nome, titulo):
    r = ranks.sort_values()
    k, nomes, vals = len(r), list(r.index), r.to_numpy()
    cliques = []
    for i in range(k):
        j = i
        while j + 1 < k and vals[j + 1] - vals[i] < cd:
            j += 1
        if j > i and (not cliques or j > cliques[-1][1]):
            cliques.append((i, j))
    meio = int(np.ceil(k / 2))
    f, ax = plt.subplots(figsize=(10, 2.6 + 0.3 * meio))
    ax.plot([1, k], [0, 0], "k", lw=1.2)
    for t in range(1, k + 1):
        ax.plot([t, t], [0, 0.07], "k", lw=1)
        ax.text(t, 0.12, str(t), ha="center", va="bottom", fontsize=9)
    for n, (i, j) in enumerate(cliques):
        ax.plot([vals[i] - 0.04, vals[j] + 0.04], [0.55 + 0.22 * n] * 2, "k", lw=3.5, solid_capstyle="butt")
    topo = 0.55 + 0.22 * max(len(cliques), 1) + 0.15
    ax.plot([1, 1 + cd], [topo, topo], "k", lw=1.5)
    ax.text(1 + cd / 2, topo + 0.08, f"CD = {cd:.2f}", ha="center", fontsize=9)
    for idx in range(k):
        esq = idx < meio
        n = idx if esq else k - 1 - idx
        y = -0.5 - 0.5 * n
        xl = 0.85 if esq else k + 0.15
        ax.plot([vals[idx]] * 2, [0, y], "k", lw=0.8)
        ax.plot([vals[idx], xl], [y, y], "k", lw=0.8)
        ax.text(xl + (-0.05 if esq else 0.05), y, f"{nomes[idx]} ({vals[idx]:.2f})",
                ha="right" if esq else "left", va="center", fontsize=9)
    ax.set_xlim(-1.2, k + 2.2)
    ax.set_ylim(-0.5 - 0.5 * meio, topo + 0.45)
    ax.axis("off")
    ax.set_title(titulo, fontsize=10)
    out.figura(f, nome)
    return cliques


def testes_entre_instancias(out, vals, metodos, instancias, lim, alpha):
    v = vals[vals.limite_s == lim]
    M = v.groupby(["instancia", "metodo"]).rpd.mean().unstack()[metodos].dropna(axis=1)
    N, k = M.shape
    metodos = list(M.columns)
    out.csv(M.reset_index(), "rpd_medio_matriz_instancias_x_metodos")
    ranks = M.rank(axis=1, method="average")
    rm = ranks.mean()

    chi, p_fr = seguro(stats.friedmanchisquare, *[M[c].to_numpy() for c in metodos])
    ff = (N - 1) * chi / (N * (k - 1) - chi) if N * (k - 1) - chi > 0 else np.inf
    p_id = float(stats.f.sf(ff, k - 1, (k - 1) * (N - 1)))
    gm = M.to_numpy().mean()
    ss_m = N * ((M.mean() - gm) ** 2).sum()
    ss_b = k * ((M.mean(axis=1) - gm) ** 2).sum()
    ss_e = ((M.to_numpy() - gm) ** 2).sum() - ss_m - ss_b
    F = (ss_m / (k - 1)) / (ss_e / ((k - 1) * (N - 1)))
    p_rm = float(stats.f.sf(F, k - 1, (k - 1) * (N - 1)))
    glob = pd.DataFrame([
        dict(teste="Friedman (não paramétrico)", estatistica=chi, gl=f"{k - 1}", p=p_fr),
        dict(teste="Iman-Davenport (não paramétrico)", estatistica=ff, gl=f"{k - 1};{(k - 1) * (N - 1)}", p=p_id),
        dict(teste="ANOVA de medidas repetidas (paramétrico)", estatistica=F, gl=f"{k - 1};{(k - 1) * (N - 1)}", p=p_rm)])
    glob.insert(0, "n_instancias", N)
    glob.insert(1, "k_metodos", k)
    out.csv(glob, "testes_globais_entre_instancias")

    rk = pd.DataFrame({"metodo": metodos, "rank_medio": rm.to_numpy(), "rpd_medio": M.mean().to_numpy(),
                       "rpd_mediano": M.median().to_numpy()}).sort_values("rank_medio")
    out.csv(rk, "ranking_medio")

    linhas = []
    for a, b in itertools.combinations(metodos, 2):
        w = seguro(stats.wilcoxon, M[a], M[b]) if (M[a] != M[b]).any() else (np.nan, np.nan)
        t = seguro(stats.ttest_rel, M[a], M[b])
        linhas.append(dict(A=a, B=b, rpd_medio_A=M[a].mean(), rpd_medio_B=M[b].mean(),
                           wilcoxon_W=w[0], wilcoxon_p=w[1], t_pareado=t[0], t_pareado_p=t[1],
                           nemenyi_p=nemenyi_p(abs(rm[a] - rm[b]), k, N)))
    pa = pd.DataFrame(linhas)
    for c in ("wilcoxon", "t_pareado", "nemenyi"):
        pa[f"{c}_p_holm"] = holm(pa[f"{c}_p"])
    out.csv(pa, "comparacoes_pareadas_entre_instancias")

    q = stats.studentized_range.ppf(1 - alpha, k, np.inf) / np.sqrt(2)
    cd = float(q * np.sqrt(k * (k + 1) / (6.0 * N)))
    cliques = diagrama_cd(rm, cd, out, "diagrama_diferenca_critica",
                          f"Ranks médios (menor = melhor) — Nemenyi, α = {alpha:g}, {N} instâncias")
    return M, glob, rk, pa, cd, cliques


def comparacao_pr(out, vals, pares, M, metodos, lim, alpha):
    fam = [(b, f"{b}_pr") for b in ("SA", "ILS", "TABU", "BRKGA", "IG") if b in metodos and f"{b}_pr" in metodos]
    linhas = []
    for base, com in fam:
        s = pares[((pares.A == base) & (pares.B == com)) | ((pares.A == com) & (pares.B == base))].copy()
        for r in s.itertuples():
            inv = r.A == com
            linhas.append(dict(familia=base, instancia=r.instancia,
                               rpd_medio_base=r.rpd_medio_B if inv else r.rpd_medio_A,
                               rpd_medio_pr=r.rpd_medio_A if inv else r.rpd_medio_B,
                               mw_p=r.mw_p, welch_p=r.welch_p,
                               delta_cliff_pr_vs_base=r.delta_cliff if inv else -r.delta_cliff))
    if not linhas:
        return pd.DataFrame(), pd.DataFrame()
    t = pd.DataFrame(linhas)
    t["mw_p_holm"] = holm(t.mw_p)
    t["welch_p_holm"] = holm(t.welch_p)
    t["magnitude"] = t.delta_cliff_pr_vs_base.map(magnitude)
    t["efeito_do_pr"] = np.where(t.mw_p_holm < alpha,
                                 np.where(t.delta_cliff_pr_vs_base < 0, "melhora", "piora"), "sem diferença")
    out.csv(t, "efeito_path_relinking_por_instancia")
    g = []
    for base, com in fam:
        if base in M and com in M:
            dif = M[com] - M[base]
            w = seguro(stats.wilcoxon, M[com], M[base]) if (dif != 0).any() else (np.nan, np.nan)
            tt = seguro(stats.ttest_rel, M[com], M[base])
            g.append(dict(familia=base, rpd_medio_base=M[base].mean(), rpd_medio_pr=M[com].mean(),
                          instancias_pr_melhor=int((dif < 0).sum()), instancias_pr_pior=int((dif > 0).sum()),
                          wilcoxon_p=w[1], t_pareado_p=tt[1]))
    g = pd.DataFrame(g)
    if len(g):
        g["wilcoxon_p_holm"] = holm(g.wilcoxon_p)
        g["t_pareado_p_holm"] = holm(g.t_pareado_p)
    out.csv(g, "efeito_path_relinking_global")
    return t, g


# --------------------------------------------------------------------------- TTT
NIVEIS = ("fácil", "médio", "difícil")


def carrega_bks(pasta, dirs):
    """Menor FO de cada instancia nas pastas de BKS. Recusa pastas geradas com
    outra funcao objetivo (a FO da solucao Bang-Bang precisa coincidir)."""
    ini = pd.read_csv(pasta / "csv" / "execucoes.csv").groupby("instancia").fo_inicial.first()
    tabelas = []
    for d in dirs:
        if not (d / "csv" / "melhor_por_instancia.csv").exists():
            print(f"AVISO: {d.name} nao tem csv/melhor_por_instancia.csv; ignorada na BKS.")
            continue
        ini_d = pd.read_csv(d / "csv" / "execucoes.csv").groupby("instancia").fo_inicial.first()
        dif = [i for i in ini_d.index if i in ini.index and not np.isclose(ini_d[i], ini[i], rtol=1e-9)]
        if dif:
            print(f"AVISO: {d.name} usa outra funcao objetivo ou outras instancias (FO inicial "
                  f"difere em {dif}); ignorada na BKS.")
            continue
        t = pd.read_csv(d / "csv" / "melhor_por_instancia.csv")[["instancia", "fo"]]
        tabelas.append(t.assign(origem=d.name))
    if not tabelas:
        return pd.DataFrame(columns=["instancia", "fo", "origem"])
    todas = pd.concat(tabelas, ignore_index=True)
    return todas.loc[todas.groupby("instancia").fo.idxmin()].reset_index(drop=True)


def tempos_ate_alvo(ex, cv, bks, qualidades):
    """Uma linha por execucao e alvo. tempo_s = NaN se o alvo nao foi atingido."""
    curvas = {k: (g.tempo_s.to_numpy(), g.fo.to_numpy()) for k, g in cv.groupby("id_execucao")}
    ref = bks.set_index("instancia").fo
    linhas = []
    for r in ex[ex.instancia.isin(ref.index)].itertuples():
        t, fo = curvas[r.id_execucao]
        for k, q in enumerate(qualidades):
            alvo = ref[r.instancia] * (2 - q)
            ok = np.flatnonzero((fo <= alvo + 1e-9) & (t <= r.limite_s * 1.02))
            linhas.append(dict(instancia=r.instancia, metodo=r.metodo, semente=r.semente,
                               limite_s=r.limite_s, nivel=NIVEIS[k] if len(qualidades) == 3 else f"{q:.0%}",
                               qualidade=q, bks=ref[r.instancia], alvo=alvo,
                               tempo_s=t[ok[0]] if len(ok) else np.nan))
    return pd.DataFrame(linhas)


def desenha_ttt(ax, d, metodos):
    """Probabilidade empirica p_i = (i - 0,5) / n. Execucoes que nao atingiram o
    alvo contam em n, entao a curva para abaixo de 1."""
    tmax = d.limite_s.max()
    for m in metodos:
        x = d[d.metodo == m].tempo_s
        n = len(x)
        t = np.sort(np.maximum(x.dropna().to_numpy(), 1e-4))  # t = 0 nao cabe no eixo log
        p = (np.arange(1, len(t) + 1) - 0.5) / max(n, 1)
        rotulo = f"{m} ({len(t)}/{n})"
        if len(t):
            ax.step(np.r_[t, max(tmax, t[-1])], np.r_[p, p[-1]], where="post", lw=1.1,
                    label=rotulo, **estilo(m))
            ax.plot(t, p, ls="none", marker=".", ms=4, color=estilo(m)["color"])
        else:
            ax.plot([], [], label=rotulo, **estilo(m))
    ax.set_xscale("log")
    ax.set_ylim(0, 1.02)
    ax.grid(alpha=0.3, which="both", lw=0.4)
    ax.set_xlabel("Tempo até o alvo (s)", fontsize=9)


def figuras_ttt(out, ttt, metodos, instancias):
    niveis = ttt[["nivel", "qualidade"]].drop_duplicates().sort_values("qualidade").to_numpy()

    def figura(dados, nome, titulo, mostra_alvo):
        f, axs = plt.subplots(1, len(niveis), figsize=(5 * len(niveis), 5), squeeze=False, sharey=True)
        for ax, (nivel, q) in zip(axs[0], niveis):
            d = dados[dados.nivel == nivel]
            desenha_ttt(ax, d, metodos)
            alvo = f": FO ≤ {d.alvo.iat[0]:.5f}" if mostra_alvo else ""
            ax.set_title(f"{nivel.capitalize()} (alvo: BKS + {100 * (1 - q):.0f}%){alvo}", fontsize=10)
            ax.legend(fontsize=7, ncol=2, title="método (atingiu/execuções)", title_fontsize=7,
                      loc="upper center", bbox_to_anchor=(0.5, -0.17))
        axs[0, 0].set_ylabel("Probabilidade acumulada")
        f.suptitle(titulo)
        f.tight_layout()
        out.figura(f, nome)

    for inst in instancias:
        d = ttt[ttt.instancia == inst]
        if len(d):
            figura(d, f"ttt_{inst}", f"Time-to-target — {inst} (BKS = {d.bks.iat[0]:.6f})", True)
    figura(ttt, "ttt_geral", f"Time-to-target — {ttt.instancia.nunique()} instâncias agregadas", False)


def analise_ttt(out, pasta, ex, cv, metodos, instancias, dirs, qualidades):
    bks = carrega_bks(pasta, dirs)
    bks = bks[bks.instancia.isin(instancias)]
    faltam = [i for i in instancias if i not in set(bks.instancia)]
    if faltam:
        print(f"AVISO: sem BKS para {faltam}; essas instancias ficam sem TTT.")
    if bks.empty:
        print("AVISO: nenhuma BKS utilizavel; graficos TTT nao gerados (veja --bks).")
        return None
    melhor = ex.groupby("instancia").fo_melhor_avaliada.min()
    for r in bks.itertuples():
        if melhor[r.instancia] < r.fo - 1e-9:
            print(f"AVISO: {r.instancia}: a pasta analisada achou {melhor[r.instancia]:.6f}, "
                  f"melhor que a BKS {r.fo:.6f}.")
    if ex.groupby(["instancia", "metodo"]).size().min() < 30:
        print("AVISO: menos de 30 execucoes por metodo; as curvas TTT ficam pouco confiaveis.")

    ttt = tempos_ate_alvo(ex, cv, bks, qualidades)
    out.csv(bks, "ttt_bks")
    out.csv(ttt, "ttt_tempos")
    g = ttt.groupby(["instancia", "metodo", "nivel", "qualidade", "alvo"], sort=False)
    resumo = g.tempo_s.agg(execucoes="size", atingiram="count", tempo_mediano_dos_que_atingiram="median",
                           tempo_max_dos_que_atingiram="max").reset_index()
    resumo["atingiram_pct"] = 100 * resumo.atingiram / resumo.execucoes
    out.csv(resumo, "ttt_resumo")
    figuras_ttt(out, ttt, metodos, instancias)
    return ttt


def relatorio_ttt(out, ttt, metodos):
    t = ttt.assign(ok=100 * ttt.tempo_s.notna()).pivot_table(index="metodo", columns="qualidade", values="ok")
    t = t.reindex(metodos).rename(columns=lambda q: f"% que atingiu {q:.0%}").reset_index()
    texto = ["", "## Time-to-target", "",
             "Alvo = BKS × (2 − qualidade). Percentual de execuções, em todas as instâncias com BKS, "
             "que chegou ao alvo dentro do limite de tempo.", "", tabela_md(t.round(1)), "",
             "Figuras: `figuras/ttt_<instância>` e `figuras/ttt_geral`. Tempos: `tabelas/ttt_tempos.csv`.", ""]
    with open(out.fig.parent / "relatorio.md", "a", encoding="utf-8") as f:
        f.write("\n".join(texto))


# --------------------------------------------------------------------------- relatorio
def relatorio(out, pasta, vals, ex, lim, limites, alpha, t, normal, glob_i, pares, M, glob_e, rk, pa, cd, cliques,
              W_mw, pr_t, pr_g, bk):
    N, k = M.shape
    L = [f"# Análise dos experimentos — `{pasta.name}`", "",
         f"- Limite analisado nos testes: **{lim:g} s** (limites disponíveis: {', '.join(f'{x:g}' for x in limites)} s)",
         f"- Instâncias: {N} · Métodos: {k} · Execuções por instância e método: "
         f"{int(ex.groupby(['instancia', 'metodo']).size().min())}",
         f"- Nível de significância: α = {alpha:g}; correção de Holm nas comparações múltiplas",
         "- RPD = 100·(f − f_melhor_conhecida)/f_melhor_conhecida; menor é melhor", ""]
    inv = vals[(vals.limite_s == max(limites)) & (vals.viavel == 0)]
    if len(inv):
        L += [f"> **Atenção:** {len(inv)} execuções retornaram solução inviável; elas entram nas estatísticas.", ""]

    cols = ["instancia", "fo_melhor_conhecida", "origem", "metodo", "fase", "limite_s", "tempo_encontrada_s",
            "melhora_pct_vs_principal"]
    L += ["## Melhor FO conhecida", "",
          "Menor FO avaliada na instância entre todas as execuções consideradas. Não é limite inferior: "
          "`melhora_pct_vs_principal` mostra quanto as referências extras reduziram a melhor da pasta analisada.", "",
          tabela_md(bk[cols]), ""]
    L += ["## Ranking médio entre instâncias (Friedman)", "", tabela_md(rk.round(4)), ""]
    L += ["## Testes globais entre instâncias", "", tabela_md(glob_e), ""]
    L += [f"Diferença crítica de Nemenyi: **{cd:.3f}** (grupos sem diferença significativa: "
          + (", ".join("{" + ", ".join(rk.metodo.iloc[i:j + 1]) + "}" for i, j in cliques) or "nenhum")
          + "). Figura: `figuras/diagrama_diferenca_critica`.", ""]

    L += ["## Pressupostos dos testes paramétricos", ""]
    nn = normal[normal.normal != ""]
    L += [f"- Shapiro-Wilk rejeitou normalidade em {int((nn.normal == False).sum())} de {len(nn)} grupos "  # noqa: E712
          f"(instância × método).",
          f"- Levene (Brown-Forsythe) rejeitou homogeneidade de variâncias em "
          f"{int((glob_i.levene_p < alpha).sum())} de {len(glob_i)} instâncias.",
          "- Quando esses pressupostos falham, prefira Kruskal-Wallis e Mann-Whitney; a ANOVA de Welch e o "
          "teste t de Welch já dispensam a igualdade de variâncias, mas não a normalidade.", ""]

    L += ["## Testes globais por instância", ""]
    for nome, c in (("ANOVA", "anova"), ("ANOVA de Welch", "welch_anova"), ("Kruskal-Wallis", "kruskal")):
        L.append(f"- {nome}: significativo em {int((glob_i[f'{c}_p'] < alpha).sum())} de {len(glob_i)} instâncias "
                 f"({int((glob_i[f'{c}_p_holm'] < alpha).sum())} após Holm entre instâncias)")
    L.append("")

    L += ["## Vitórias significativas por instância", "",
          "Cada célula da matriz conta em quantas instâncias o método da linha foi melhor que o da coluna "
          "(Mann-Whitney com Holm). Figura: `figuras/matriz_vitorias_mannwhitney`.", "",
          tabela_md(W_mw.reset_index().rename(columns={"index": "vence_de"})), ""]

    if len(pr_g):
        L += ["## Efeito do path relinking (método com `_pr` versus sem)", "",
              tabela_md(pr_g.round(5)), "",
              "Detalhe por instância em `tabelas/efeito_path_relinking_por_instancia.csv`.", ""]

    L += ["## Observações metodológicas", "",
          "- As execuções de uma instância são independentes entre métodos (a mesma semente não implica o mesmo "
          "caminho), então os testes por instância usam amostras independentes, não pareadas.",
          "- Os testes entre instâncias tratam a instância como bloco e usam o RPD médio de cada método; "
          "isso assume que o RPD é comparável entre instâncias.",
          f"- Com N = {N} instâncias, o menor p possível do Wilcoxon exato bilateral é "
          f"{2 / 2 ** N:.4f}; com {k * (k - 1) // 2} comparações, o ajuste de Holm pode torná-lo inatingível. "
          "Nesse caso use o diagrama de diferença crítica (Nemenyi) ou as comparações por instância.",
          "- A ANOVA de medidas repetidas não teve a esfericidade testada nem corrigida (Greenhouse-Geisser).",
          "- Resultados em limites menores que o máximo vêm da curva de convergência (melhor FO já avaliada), "
          "e não da solução retornada.", ""]
    (out.fig.parent / "relatorio.md").write_text("\n".join(L), encoding="utf-8")


# --------------------------------------------------------------------------- principal
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--pasta", required=True, help="pasta de resultados (a que contem csv/)")
    ap.add_argument("--saida", help="pasta de saida (padrao: <pasta>/analise)")
    ap.add_argument("--limite", type=float, help="limite (s) usado nos testes e figuras de RPD (padrao: o maior)")
    ap.add_argument("--referencia-extra", nargs="+", default=[], metavar="DIR",
                    help="pastas de resultados adicionais (ex.: execucoes longas) usadas so para\n"
                         "recalcular a melhor FO conhecida")
    ap.add_argument("--bks", nargs="+", metavar="DIR",
                    help="pastas de onde sai a BKS do TTT (padrao: resultados_comparativo*)")
    ap.add_argument("--alvos", nargs="+", type=float, default=[0.85, 0.90, 0.95],
                    help="qualidades dos alvos TTT: q vira BKS * (2 - q)")
    ap.add_argument("--so-ttt", action="store_true", help="gera apenas os graficos TTT")
    ap.add_argument("--alpha", type=float, default=0.05)
    ap.add_argument("--formatos", nargs="+", default=["png"], choices=["png", "pdf", "svg"])
    ap.add_argument("--dpi", type=int, default=150)
    ap.add_argument("--escala-x", choices=["log", "linear"], default="log", help="eixo do tempo nas curvas")
    ap.add_argument("--escala-y", choices=["symlog", "log", "linear"], default="symlog")
    ap.add_argument("--ymax", type=float, help="limite superior do eixo y (%%) nas curvas (padrao: automatico)")
    a = ap.parse_args()

    pasta = Path(a.pasta).resolve()
    ex, cv, best, limites, metodos, instancias = carrega(pasta)
    extras = [Path(e).resolve() for e in a.referencia_extra]
    bk = melhor_conhecida(pasta, extras)
    faltam = [i for i in instancias if i not in set(bk.instancia)]
    if faltam:
        sys.exit(f"Sem melhor conhecida para {faltam}.")
    best = bk.set_index("instancia")["fo_melhor_conhecida"]
    lim = a.limite if a.limite is not None else max(limites)
    if lim not in limites:
        sys.exit(f"--limite deve ser um de {limites}")
    out = Saida(Path(a.saida).resolve() if a.saida else pasta / "analise", a.formatos, a.dpi)
    if a.bks:
        dirs_bks = [Path(d).resolve() for d in a.bks]
    else:
        raiz = Path(__file__).resolve().parent.parent
        dirs_bks = sorted(d for d in raiz.glob("resultados_comparativo*") if d.is_dir())
    if not all(0 < q <= 1 for q in a.alvos):
        sys.exit("--alvos deve ter valores entre 0 e 1 (ex.: 0.85 0.90 0.95)")
    print("Graficos TTT...")
    ttt = analise_ttt(out, pasta, ex, cv, metodos, instancias, dirs_bks, sorted(a.alvos))
    if a.so_ttt:
        print(f"Pronto: {out.fig.parent}")
        return
    print(f"{len(instancias)} instancias, {len(metodos)} metodos, limites {limites}, testes em {lim:g} s")

    out.csv(bk, "melhor_conhecida")
    if extras:
        print("Melhor conhecida (origem): " + ", ".join(f"{r.instancia}={r.origem}" for r in bk.itertuples()))
    vals = valores_por_limite(ex, cv, best, limites)
    t, geral = tabelas_rpd(out, vals, best, metodos)
    print("RPD e figuras de convergencia...")
    figuras_rpd(out, t, geral, vals, metodos, instancias, limites, lim)
    figuras_convergencia(out, ex, cv, best, metodos, instancias, limites, a.escala_x, a.escala_y, a.ymax)

    print("Testes estatisticos...")
    normal, glob_i, pares = testes_por_instancia(out, vals, metodos, instancias, lim, a.alpha)
    W_mw = matriz_vitorias(out, pares, metodos, "melhor_mw", "matriz_vitorias_mannwhitney",
                           "Vitórias significativas (Mann-Whitney + Holm)")
    M, glob_e, rk, pa, cd, cliques = testes_entre_instancias(out, vals, metodos, instancias, lim, a.alpha)
    pr_t, pr_g = comparacao_pr(out, vals, pares, M, metodos, lim, a.alpha)
    relatorio(out, pasta, vals, ex, lim, limites, a.alpha, t, normal, glob_i, pares, M, glob_e, rk, pa, cd,
              cliques, W_mw, pr_t, pr_g, bk)
    if ttt is not None:
        relatorio_ttt(out, ttt, metodos)
    print(f"Pronto: {out.fig.parent}")


if __name__ == "__main__":
    main()