#!/usr/bin/env python3
"""Executa os experimentos e exporta os CSVs. Somente biblioteca padrao.

  python3 experimentos/executar_experimento.py --perfil teste
  python3 experimentos/executar_experimento.py --perfil completo --jobs 4
"""
import argparse
import bisect
import csv
import hashlib
import json
import os
import platform
import random
import shutil
import statistics as st
import subprocess
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent

PARAMETROS = {
    "SA": dict(samax=1000, alpha=0.99, tempfinal=0.0001, beta=1.19, gamma=0.05),
    # PROVISORIO: SA_pr ainda nao passou pelo irace. Usa os valores do SA e os
    # de path relinking da main.cpp. Substitua apos a calibracao.
    "SA_pr": dict(samax=2210, alpha=0.995, tempfinal=0.0001, beta=1.778, gamma=0.101, tamanhoelite=31, idmin=0.279, truncate=0.72),
    "ILS": dict(vezesmax=4, nivelmax=18),
    "ILS_pr": dict(vezesmax=5, nivelmax=9, tamanhoelite=17, idmin=0.18, truncate=0.43),
    "TABU": dict(multiplicador=1.95),
    #"TABU_pr": dict(divisor=1, chancepr=0.137, tamanhoelite=12, idmin=0.1837, truncate=0.72),
    "TABU_pr": dict(multiplicador=2.1, iterAtivRC=200, iteracoesRC=1, tamanhoelite=4, idmin=0.023, truncate=0.41),
    "BRKGA": dict(pop=2250, elite=0.2555, mutante=0.126, herdar=0.73),
    "BRKGA_pr": dict(pop=2311, elite=0.24, mutante=0.17, herdar=0.748, truncate=0.741, geracaoAtivPR=1000),
    # IG e IG_pr: melhor elite de irace/resultados/irace_ig.Rdata e irace_ig_pr.Rdata.
    # No IG_pr, iterAtivRC e iteracoesRC sao o iterAtivaPR e o iteracoesPR.
    "IG": dict(d=2, temperatura=0.0002),
    "IG_pr": dict(d=2, temperatura=0.0024, tamanhoelite=18, idmin=0.0624, truncate=0.53,
                  iterAtivRC=200, iteracoesRC=36),
}
INSTANCIAS = [f"G{i:02d}" for i in range(1, 14)]

PERFIS = {
    "teste":    dict(instancias=["G01", "G10"], sementes=3, limites=[0.5, 1], tempo_ref=5, sementes_ref=1),
    "completo": dict(instancias=INSTANCIAS, sementes=30, limites=[1, 2, 5], tempo_ref=10, sementes_ref=3),
}

# Linhas inseridas numa COPIA de solucao.cpp (o arquivo original nao muda).
GANCHOS = [
    ("  vetorSolucao[i] = result;",
     "\n  rastreador.registra(vetorSolucao, fAvaliacao, custoEnergia, nInterrupcoes);"),
    ("  fAvaliacao = compoeFA(custoEnergia, nInterrupcoes, excedente, falta, variacaoNivel);",
     "\n  if(rastreador.ativo) rastreador.avaliacoes++;"
     "\n  rastreador.registra(vetorSolucao, fAvaliacao, custoEnergia, nInterrupcoes);"),
    ("  int bomba = i / inst.nHoras;",
     "\n  if(rastreador.ativo) rastreador.avaliacoes++;"),
]


def hash_codigo():
    """Impressao digital de tudo que entra no executavel."""
    h = hashlib.sha256(json.dumps(GANCHOS).encode())
    for p in sorted([*(RAIZ / "src").rglob("*"), AQUI / "main_experimento.cpp", AQUI / "rastreador.h"]):
        if p.is_file():
            h.update(p.read_bytes())
    return h.hexdigest()


def compilar(saida):
    """Compila o experimento. Usa o src/ original; so o solucao.cpp e patchado."""
    build = saida / "build"
    exe = build / ("experimento.exe" if os.name == "nt" else "experimento")
    marca = build / "codigo.sha256"
    digital = hash_codigo()
    if exe.exists() and marca.exists() and marca.read_text() == digital:
        print("Executavel atualizado, compilacao dispensada.")
        return exe

    shutil.rmtree(build, ignore_errors=True)
    build.mkdir(parents=True)

    original = RAIZ / "src" / "definicao_problema" / "solucao.cpp"
    codigo = original.read_bytes().decode("utf-8").replace("\r\n", "\n")
    for ancora, extra in GANCHOS:
        if codigo.count(ancora) != 1:
            sys.exit(f"solucao.cpp mudou: nao encontrei exatamente uma vez a linha:\n{ancora}")
        codigo = codigo.replace(ancora, ancora + extra)
    patchado = build / "solucao_instrumentada.cpp"
    patchado.write_text('#include "rastreador.h"\n' + codigo, encoding="utf-8")

    fontes = [p for p in (RAIZ / "src").rglob("*.cpp") if p.name not in ("main.cpp", "solucao.cpp")]
    cmd = ["g++", "-std=c++17", "-O2", f"-I{RAIZ / 'src'}", f"-I{RAIZ / 'src' / 'definicao_problema'}",
           f"-I{AQUI}", *map(str, fontes), str(patchado), str(AQUI / "main_experimento.cpp"),
           "-o", str(exe)]
    print("Compilando...", flush=True)
    subprocess.run(cmd, check=True)
    marca.write_text(digital)
    return exe


def nome_execucao(t):
    return f"{t['fase']}__{t['instancia']}__{t['metodo']}__s{t['semente']}"


def rodar(exe, t, bruto):
    destino = bruto / (nome_execucao(t) + ".json")
    if destino.exists():
        return
    base = RAIZ / "Instancia" / "Gerados" / t["instancia"]
    if not base.with_suffix(".txt").exists():
        base = RAIZ / "Instancia" / t["instancia"]
    cmd = [str(exe), "--arq", f"{base}.txt", "--consumo", f"{base}CONSUMO.txt",
           "--metodo", t["metodo"], "--seed", str(t["semente"]), "--tempo", str(t["tempo"]),
           "--cenario", t["cenario"]]
    for k, v in PARAMETROS[t["metodo"]].items():
        cmd += [f"--{k}", str(v)]
    p = subprocess.run(cmd, capture_output=True, text=True, errors="replace",
                       timeout=t["tempo"] * 5 + 60)
    if p.returncode != 0:
        raise RuntimeError(f"{nome_execucao(t)}: codigo {p.returncode}: {p.stderr[-500:]}")
    dados = json.loads(p.stdout.strip().splitlines()[-1])
    # A FO incremental da curva precisa bater com a reavaliacao completa.
    if abs(dados["curva"][-1][2] - dados["melhor"]["fo"]) > 1e-6:
        raise RuntimeError(f"{nome_execucao(t)}: FO incremental difere da reavaliada")
    temp = destino.with_suffix(".tmp")
    temp.write_text(json.dumps({**t, **dados}), encoding="utf-8")
    temp.replace(destino)


def grava(caminho, linhas):
    if not linhas:
        return
    with open(caminho, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0]))
        w.writeheader()
        w.writerows(linhas)


def ponto_ate(curva, tempo):
    """Ultimo ponto da curva com instante <= tempo."""
    return curva[max(0, bisect.bisect_right([p[0] for p in curva], tempo) - 1)]


def exportar(saida, tarefas, limites):
    runs = [json.loads((saida / "bruto" / (nome_execucao(t) + ".json")).read_text(encoding="utf-8"))
            for t in tarefas]
    principais = [r for r in runs if r["fase"] == "principal"]

    melhor = {}
    for r in runs:
        i = r["instancia"]
        if i not in melhor or r["melhor"]["fo"] < melhor[i]["melhor"]["fo"] - 1e-9:
            melhor[i] = r

    def gap(fo, inst):
        ref = melhor[inst]["melhor"]["fo"]
        return 100 * (fo - ref) / ref

    execucoes, curvas = [], []
    for r in runs:
        ident = nome_execucao(r)
        s = r["retornada"]
        execucoes.append(dict(
            id_execucao=ident, fase=r["fase"], instancia=r["instancia"], metodo=r["metodo"],
            semente=r["semente"], limite_s=r["tempo"], duracao_s=r["duracao"],
            avaliacoes=r["avaliacoes"], fo_inicial=r["fo_inicial"], fo_retornada=s["fo"],
            fo_melhor_avaliada=r["melhor"]["fo"], gap_pct=gap(s["fo"], r["instancia"]),
            tempo_ate_melhor_s=r["curva"][-1][0], viavel=s["viavel"], energia=s["energia"],
            interrupcoes=s["interrupcoes"], excedente=s["excedente"], falta=s["falta"],
            deficit_final=s["deficit_final"]))
        for n, (t, av, fo, en, inter) in enumerate(r["curva"]):
            curvas.append(dict(
                id_execucao=ident, fase=r["fase"], instancia=r["instancia"], metodo=r["metodo"],
                semente=r["semente"], ponto=n, tempo_s=t, avaliacoes=av, fo=fo,
                gap_pct=gap(fo, r["instancia"]), energia=en, interrupcoes=inter))

    grupos = defaultdict(list)
    for r in principais:
        grupos[(r["instancia"], r["metodo"])].append(r)

    # Resumo por limite: o limite maximo usa a solucao retornada; os menores
    # sao lidos da curva de convergencia da mesma execucao.
    tmax = max(limites)
    resumo = []
    for (inst, met), g in sorted(grupos.items()):
        for lim in limites:
            if lim == tmax:
                fos = [r["retornada"]["fo"] for r in g]
            else:
                fos = [ponto_ate(r["curva"], lim)[2] for r in g]
            q = st.quantiles(fos, n=4, method="inclusive") if len(fos) > 1 else [fos[0]] * 3
            final = lim == tmax
            resumo.append(dict(
                instancia=inst, metodo=met, limite_s=lim, origem="retorno" if final else "curva",
                n=len(fos), fo_media=st.mean(fos), fo_mediana=st.median(fos),
                fo_desvio=st.stdev(fos) if len(fos) > 1 else 0.0, fo_iqr=q[2] - q[0],
                fo_min=min(fos), fo_max=max(fos), gap_medio_pct=gap(st.mean(fos), inst),
                viaveis_pct=100 * st.mean(r["retornada"]["viavel"] for r in g) if final else "",
                duracao_media_s=st.mean(r["duracao"] for r in g) if final else ""))

    metodos = [m for m in PARAMETROS if any(k[1] == m for k in grupos)]
    media = {(l["instancia"], l["metodo"]): l["fo_media"] for l in resumo if l["limite_s"] == tmax}
    tabela = [dict(instancia=i, **{m: media.get((i, m), "") for m in metodos})
              for i in sorted(melhor)]

    # Melhor solucao de cada metodo (qualquer fase) e melhor de cada instancia.
    por_metodo = {}
    for r in runs:
        k = (r["instancia"], r["metodo"])
        if k not in por_metodo or r["melhor"]["fo"] < por_metodo[k]["melhor"]["fo"] - 1e-9:
            por_metodo[k] = r

    def linha_melhor(r):
        s = r["melhor"]
        return dict(instancia=r["instancia"], metodo=r["metodo"], fo=s["fo"], fase=r["fase"],
                    semente=r["semente"], limite_s=r["tempo"], tempo_encontrada_s=r["curva"][-1][0],
                    viavel=s["viavel"], energia=s["energia"], interrupcoes=s["interrupcoes"],
                    id_execucao=nome_execucao(r))

    melhores_sol = [linha_melhor(por_metodo[k]) for k in sorted(por_metodo)]
    melhores_inst = [linha_melhor(melhor[i]) for i in sorted(melhor)]
    vetores = []
    for k in sorted(por_metodo):
        r = por_metodo[k]
        nh, v = r["n_horas"], r["melhor"]["vetor"]
        for b in range(r["n_bombas"]):
            for h in range(nh):
                vetores.append(dict(instancia=k[0], metodo=k[1], bomba=b, hora=h,
                                    minutos=v[b * nh + h]))

    # Curva media em uma grade comum de tempo, pronta para graficos.
    grade = sorted({round(tmax * k / 100, 4) for k in range(101)} |
                   {round(0.001 * 10 ** (k / 10), 4) for k in range(31) if 0.001 * 10 ** (k / 10) < tmax})
    agregada = []
    for (inst, met), g in sorted(grupos.items()):
        for t in grade:
            fos = [ponto_ate(r["curva"], t)[2] for r in g]
            agregada.append(dict(instancia=inst, metodo=met, tempo_s=t, n=len(fos),
                                 fo_media=st.mean(fos), fo_mediana=st.median(fos),
                                 fo_min=min(fos), fo_max=max(fos),
                                 gap_medio_pct=gap(st.mean(fos), inst)))

    csvs = saida / "csv"
    csvs.mkdir(exist_ok=True)
    for nome, linhas in [
            ("execucoes", execucoes), ("resumo", resumo), ("tabela_fo_media", tabela),
            ("melhor_por_instancia", melhores_inst), ("melhores_solucoes", melhores_sol),
            ("melhores_solucoes_vetores", vetores), ("convergencia", curvas),
            ("convergencia_media", agregada)]:
        grava(csvs / f"{nome}.csv", linhas)
    print(f"CSVs gravados em {csvs}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--perfil", choices=PERFIS, default="teste")
    ap.add_argument("--pasta", help="pasta de saida (padrao: resultados_<perfil>)")
    ap.add_argument("--jobs", type=int, default=max(1, min(4, (os.cpu_count() or 2) - 1)))
    ap.add_argument("--instancias", nargs="+")
    ap.add_argument("--metodos", nargs="+", choices=PARAMETROS, default=list(PARAMETROS))
    ap.add_argument("--sementes", type=int)
    ap.add_argument("--limites", nargs="+", type=float)
    ap.add_argument("--tempo-ref", type=float, help="tempo das rodadas de referencia (0 desliga)")
    ap.add_argument("--sementes-ref", type=int)
    ap.add_argument("--cenario", choices=["A", "B"], default="A",
                    help="cenario de volume final: A = V_N >= V_0 (rho3 = rho_max); B = sem cobranca (rho3 = 0)")
    ap.add_argument("--so-analise", action="store_true", help="apenas refaz os CSVs")
    a = ap.parse_args()

    cfg = dict(PERFIS[a.perfil])
    for k in ("instancias", "sementes", "limites", "tempo_ref", "sementes_ref"):
        if getattr(a, k) is not None:
            cfg[k] = getattr(a, k)
    cfg["metodos"] = a.metodos
    cfg["cenario"] = a.cenario
    saida = Path(a.pasta or f"resultados_{a.perfil}").resolve()
    arq_cfg = saida / "metadados.json"

    if a.so_analise:
        meta = json.loads(arq_cfg.read_text(encoding="utf-8"))
        cfg = meta["config"]
        cfg.setdefault("cenario", "A")
    tmax = max(cfg["limites"])

    tarefas = []
    for i in cfg["instancias"]:
        for m in cfg["metodos"]:
            for s in range(1, cfg["sementes"] + 1):
                tarefas.append(dict(fase="principal", instancia=i, metodo=m, semente=s, tempo=tmax, cenario=cfg["cenario"]))
            if cfg["tempo_ref"] > 0:
                for s in range(1, cfg["sementes_ref"] + 1):
                    tarefas.append(dict(fase="referencia", instancia=i, metodo=m,
                                        semente=1000 + s, tempo=cfg["tempo_ref"], cenario=cfg["cenario"]))

    if not a.so_analise:
        bruto = saida / "bruto"
        bruto.mkdir(parents=True, exist_ok=True)
        # Impressao digital: impede misturar resultados de codigo/parametros diferentes.
        h = hashlib.sha256(json.dumps([cfg, PARAMETROS], sort_keys=True).encode())
        for p in sorted([*(RAIZ / "src").rglob("*"), *(RAIZ / "Instancia").rglob("*.txt"),
                         AQUI / "main_experimento.cpp", AQUI / "rastreador.h"]):
            if p.is_file():
                h.update(p.read_bytes())
        digital = h.hexdigest()
        if arq_cfg.exists():
            if json.loads(arq_cfg.read_text(encoding="utf-8"))["digital"] != digital:
                sys.exit(f"{saida} tem resultados de outra configuracao. Use outra --pasta.")
        arq_cfg.write_text(json.dumps(dict(
            config=cfg, parametros=PARAMETROS, digital=digital, jobs=a.jobs,
            maquina=platform.platform(), processador=platform.processor(),
            inicio=time.strftime("%Y-%m-%d %H:%M:%S")), indent=2), encoding="utf-8")

        exe = compilar(saida)
        pendentes = [t for t in tarefas if not (bruto / (nome_execucao(t) + ".json")).exists()]
        random.Random(0).shuffle(pendentes)  # distribui a carga da maquina entre os metodos
        estimativa = sum(t["tempo"] for t in pendentes) / a.jobs / 60
        print(f"{len(pendentes)} execucoes, {a.jobs} em paralelo, ~{estimativa:.1f} min")
        if "SA_pr" in cfg["metodos"]:
            print("AVISO: SA_pr esta com parametros provisorios (nao calibrados).")

        falhas = []
        with ThreadPoolExecutor(a.jobs) as pool:
            futuros = [pool.submit(rodar, exe, t, bruto) for t in pendentes]
            for n, f in enumerate(as_completed(futuros), 1):
                try:
                    f.result()
                except Exception as e:
                    falhas.append(str(e))
                    print("FALHA:", e)
                if n % 50 == 0 or n == len(futuros):
                    print(f"  {n}/{len(futuros)}", flush=True)
        if falhas:
            sys.exit(f"{len(falhas)} falhas. Rode o mesmo comando para repetir so as que faltam.")

    exportar(saida, tarefas, cfg["limites"])


if __name__ == "__main__":
    main()