# Scheduling de Bombas (TWLS)

Implementação em C++ de metaheurísticas para o problema de **escalonamento de bombas de estações elevatórias de água**: decidir, hora a hora, por quantos minutos cada bomba fica ligada, de forma a minimizar o custo de energia e o número de liga/desliga, mantendo o nível dos reservatórios dentro dos limites.

O projeto reúne:

- o modelo do problema e a função de avaliação;
- construtivos e métodos de refinamento;
- cinco metaheurísticas (**SA**, **ILS**, **Busca Tabu**, **BRKGA** e **Iterated Greedy**, esta usada nos experimentos e no irace), cada uma com e sem **Path Relinking** (PR);
- um gerador de instâncias artificiais reprodutível (`ferramentas/gerador/`);
- dois cenários de volume final (A e B), que mudam a exigência sobre o nível do reservatório no fim do dia;
- calibração de parâmetros com **irace**;
- um pipeline de experimentos e de análise estatística (Python).

A formulação segue a do artigo *"Use of Computational Intelligence for Scheduling of Pumps in Water Distribution Systems"* (CEC 2018, Vieira, Almeida, Meireles, Souza), com adaptações descritas em [Função objetivo](#função-objetivo).

## GitHub do projeto:
https://github.com/joao-seabra/schedulingPumps.git

---

## Sumário

1. [Estrutura do projeto](#estrutura-do-projeto)
2. [Requisitos](#requisitos)
3. [Compilação e execução](#compilação-e-execução)
4. [Modelo do problema](#modelo-do-problema)
5. [Formato das instâncias](#formato-das-instâncias)
6. [Algoritmos](#algoritmos)
7. [Calibração com irace](#calibração-com-irace)
8. [Experimentos e análise](#experimentos-e-análise)
9. [Observações](#observações)

---

## Estrutura do projeto

```
.
├── Makefile
├── Instancia/
│   ├── T1R2B.txt, T2.txt, T3.txt, richmond_estresse.txt   # instâncias de referência
│   ├── Calibracao/   C01–C06                              # usadas no irace
│   └── Gerados/      G01–G14                              # usadas nos experimentos
│       (cada instância X tem também o arquivo XCONSUMO.txt)
├── src/
│   ├── main.cpp                    # programa interativo (menu)
│   ├── definicao_problema/         # Instancia, Bomba, Reservatorio, Solucao (FO e movimentos)
│   ├── construtivos/               # Bang-Bang e solução aleatória
│   ├── refinamento/                # descida randômica e primeira melhora
│   ├── meta_heuristicas/           # SA, ILS, Busca Tabu, BRKGA, Multi-Start, Path Relinking
│   ├── interfaces/                 # menus
│   └── utilitarios/                # aleatório, cronômetro, validação
├── irace/                          # calibração: main_irace.cpp, parameters_*.txt, scripts
├── rodar_experimentos.sh           # pipeline do artigo: cenários A e B, análise e irace
├── gerar_tabelas_paper.py          # tabelas LaTeX do artigo a partir de resultados_paper/
├── ferramentas/gerador/            # gerador de instâncias artificiais (ver README próprio)
└── experimentos/                   # execução em lote e análise estatística (ver README próprio)
```

---

## Requisitos

| Para | Necessário |
|---|---|
| Compilar e rodar | `g++` com C++17 e `make` (Linux, ou Windows com MinGW-w64) |
| Calibração | R com o pacote [`irace`](https://mlopez-ibanez.github.io/irace/) e `bash` |
| Experimentos | Python 3.8+ (biblioteca padrão) |
| Análise dos resultados | `numpy`, `pandas`, `scipy`, `matplotlib` |
| Gerador de instâncias | Python 3 e `numpy` |

---

## Compilação e execução

```bash
make              # compila o executável principal: ./exe
make run          # compila e executa
make exe_irace    # compila o executável usado pelo irace
make clean        # remove obj/ e os executáveis
```

### Programa interativo

```bash
./exe                                   # instância padrão: Instancia/T1R2B.txt
./exe <arquivo_TWLS> <arquivo_CONSUMO>  # outra instância
```

Exemplo:

```bash
./exe Instancia/Gerados/G01.txt Instancia/Gerados/G01CONSUMO.txt
```

Menu principal:

| Opção | Ação |
|---|---|
| 1 | Gerar solução inicial (Bang-Bang ou aleatória) |
| 2 | Descida randômica |
| 3 | Descida com primeira melhora |
| 4 | Multi-Start |
| 5 | Simulated Annealing (com ou sem PR) |
| 6 | ILS (com ou sem PR) |
| 7 | Busca Tabu (com ou sem PR) |
| 8 | BRKGA |
| 9 | Imprimir solução atual |
| 10 | Imprimir informações da instância |
| 11 | Imprimir informações dos níveis dos reservatórios |
| 0 | Sair |

Os métodos refinam a **solução atual**, então gere uma solução inicial (opção 1) antes de usá-los.

Os parâmetros fixos do programa estão no início de `main()` (`src/main.cpp`): tempo máximo por metaheurística (`tempoMAX = 5` s), semente (`1000`), `quant_min = 10`, peso da energia `alpha = 0.6` (os experimentos usam 0,5) e penalidades (`-1` = calculadas automaticamente). Os parâmetros de cada metaheurística ficam nos respectivos `case` do `switch`.

---

## Modelo do problema

### Representação da solução

Um vetor de inteiros de tamanho `nHoras × nBombas`. A posição `hora + bomba * nHoras` guarda **quantos minutos** (0 a 60) a bomba fica ligada naquela hora. Os valores são múltiplos de `quant_min` (que deve dividir 60; padrão 10).

### Vizinhança

Um movimento escolhe uma posição `i` e soma `±quant_min` ao valor, limitando o resultado ao intervalo [0, 60]. O custo do movimento é calculado de forma incremental (`calculaDeltaMovimento`): a energia e o número de interrupções são atualizados apenas nas posições afetadas, e o nível dos reservatórios é recalculado.

### Função objetivo

```
FO(s) = α · E(s) / Fa  +  β · I(s) / Fb  +  (p1·excedente + p2·falta + p3·variação) · Fc / Fa
```

| Termo | Significado |
|---|---|
| `E(s)` | Custo de energia: Σ γ·Q·H/η × tarifa da hora × minutos ligados (por bomba) |
| `I(s)` | Número de interrupções (ver abaixo) |
| `excedente` | Soma dos volumes acima da capacidade máxima do reservatório, hora a hora |
| `falta` | Soma dos volumes abaixo do limite inferior, hora a hora |
| `variação` | Quanto o nível final ficou abaixo do volume inicial (evita que o dia seguinte comece em desvantagem) |
| `α`, `β` | Pesos: `β = 1 − α`. `α = 0.6` no `main.cpp` interativo e `α = 0.5` nos experimentos e no artigo. Não confundir com o nível de significância (`--alpha` do analisador, 0,05) nem com a taxa de resfriamento do SA |
| `Fa`, `Fb`, `Fc` | Constantes de normalização: custo de todas as bombas ligadas o dia todo, máximo estimado de liga/desliga, `2·(nHoras − 2)·nBombas`, e soma das capacidades dos reservatórios (`F_V` no artigo) |
| `p1`, `p2`, `p3` | Penalidades. Com valor `-1` (padrão), `p = ρ_max = Fc / min_b(Q_b · quant_min)` (`calculaPenalidadeDura`): uma violação de um passo de bombeamento custa 1 na parcela normalizada, então uma solução inviável nunca é melhor que uma viável. Os pesos são calculados a partir dos dados da instância, sem ajuste manual |

**Interrupções.** Cada mudança de estado (ligada ↔ desligada) entre horas consecutivas de uma mesma bomba conta 1. Uma hora parcial (0 < minutos < 60) entre duas horas vizinhas ligadas forma uma "lacuna" e conta 2.

**Energia.** A potência é calculada pela fórmula física `γ·Q·H/η` (γ = 9810 N/m³) a partir de vazão, altura de topo e eficiência da bomba, e não pelo valor de potência (kW) do arquivo. A tarifa pode ser única (pico/normal) ou por hora (ver formato das instâncias).

**Viabilidade.** `validaSolucao` verifica se o nível de cada reservatório respeita os limites. A FO trata as violações por penalidade, então as metaheurísticas podem passar por soluções inviáveis.

### Cenários de volume final

Sem nenhuma exigência sobre o fim do dia, o otimizador tende a esvaziar o reservatório nas últimas horas, porque a água não bombeada não custa energia. Há dois cenários, escolhidos por `p3` (e, nos experimentos, por `--cenario`):

| Cenário | Exigência | `p3` | Viabilidade no experimento |
|---|---|---|---|
| **A** (padrão) | Volume final ≥ volume inicial em cada reservatório (agendamento repetível dia após dia) | `ρ_max` | níveis horários **e** `deficit_final ≈ 0` |
| **B** | Nenhuma sobre o volume final | `0` | só os níveis horários |

A FO (`fa`) **não é comparável entre cenários nem entre instâncias**: dentro de cada cenário compare pelo desvio em relação à melhor solução conhecida (RPD); entre cenários compare `fo` junto com o volume final. Todas as soluções comparadas nos experimentos são viáveis, então a penalidade é nula e `fa = fo`.

---

## Formato das instâncias

Cada instância tem dois arquivos: `X.txt` (sistema) e `XCONSUMO.txt` (demanda). Linhas começadas por `#` são comentários.

**`X.txt`** (o primeiro caractere de cada linha define o tipo):

| Linha | Campos | Descrição |
|---|---|---|
| `t` | `tarifa_pico tarifa_normal` | Tarifas únicas |
| `n` | `N` | Número de horas do horizonte (padrão 24) |
| `v` | `N valores` | Tarifa de cada hora (usa-se `n` antes de `v`) |
| `r` | `vol_max vol_inicial vol_min` | Reservatório. `vol_min < 0` usa 1/3 do máximo |
| `b` | `eficiência potência_kW fluxo_m³/h H_topo_mca ref_reservatório` | Bomba, ligada ao reservatório de índice `ref` (a partir de 0) |

**`XCONSUMO.txt`**: primeira linha com o número de horas, seguida de um valor de consumo por linha.

Exemplo (`T1R2B`: 1 reservatório e 2 bombas):

```
t 0.7491 0.1409
r 400 280 -1
b 0.75 5.516 21.1 38 0
b 0.75 7.354 32.2 40 0
```

Instâncias com vários reservatórios e bombas (como `richmond_estresse`, com 5 reservatórios e 7 bombas) usam as mesmas linhas `r` e `b`, e as bombas indicam o reservatório de destino. Os reservatórios são independentes: a bomba adiciona água ao seu reservatório e não retira de outro.

As instâncias `G*` e `C01–C03` são geradas por `ferramentas/gerador/gerar_instancias.py` (semente-base 2026, descrição de cada eixo de variação em `ferramentas/gerador/README.md`). Não há solução ótima conhecida; a referência é a melhor solução conhecida (BKS) obtida das execuções.

| Conjunto | Uso |
|---|---|
| `T1R2B`, `T2`, `T3`, `Calibracao/C01–C06` | Calibração (irace). O irace usa C01–C06 (`irace/instances-list.txt`); `C01–C03` são regeneráveis pelo gerador |
| `Gerados/G01–G14` | Experimentos. O perfil `completo` usa G01–G13; a G14 (4 reservatórios, 12 bombas) é opcional (`--instancias`) |
| `richmond_estresse` | Teste com rede maior |

---

## Algoritmos

### Construtivos

- **Bang-Bang** (`solucaoBangBang`): liga as bombas de cada reservatório quando o nível cai abaixo do limite inferior e desliga quando a próxima etapa ultrapassaria a capacidade.
- **Aleatória** (`solucaoAleatoria`).

### Refinamento

- **Descida randômica** (`randomDescent`) e **primeira melhora** (`firstImprovement`).
- **Multi-Start**: soluções aleatórias seguidas de descida randômica, até o limite de tempo.

### Metaheurísticas

Todas param por **tempo de parede** (`tempoMax`).

| Método | Descrição | Parâmetros principais |
|---|---|---|
| **SA** | Vizinho aleatório com aceitação de Metropolis. A temperatura inicial é calculada por aquecimento (`beta`, `gamma`) até aceitar a fração `gamma` dos vizinhos. Reinicia o resfriamento enquanto houver tempo | `samax`, `alpha`, `tempfinal`, `beta`, `gamma` |
| **ILS** | Busca local por primeira melhora. A perturbação aplica `nível + 1` movimentos aleatórios; o nível sobe após `vezesmax` tentativas sem melhora e volta a 1 ao passar de `nivelmax` | `vezesmax`, `nivelmax` |
| **Busca Tabu** | Examina todos os movimentos e escolhe o melhor não tabu. O movimento reverso da posição fica tabu por um prazo sorteado em [0,8; 1,2] × tamanho da lista (|vetor| / divisor). Há critério de aspiração | `tamanho_lista_tabu` (denominador) |
| **BRKGA** | Chaves aleatórias decodificadas em soluções. Mantém elite, mutantes e filhos por cruzamento com herança de pai elite | `tamanhoPop`, `porcentagemElite`, `porcentagemMutante`, `chanceHerdar` |

### Path Relinking

`ElitePathRelink` mantém um conjunto elite de tamanho limitado, em que cada nova solução precisa ter índice de diferença mínimo (`idMin`) em relação às demais. `truncate_path_relink` caminha da solução atual em direção a uma solução guia e percorre apenas a fração `truncate` das posições diferentes.

| Método | Quando o PR é chamado |
|---|---|
| SA, ILS | Quando uma nova melhor solução é encontrada |
| Busca Tabu | A cada `iterAtivRC` passos, por até `iteracoesRC` chamadas (também existe uma versão com probabilidade `chancePR` por passo) |
| BRKGA | A cada `geracaoAtivPR + 1` gerações, sobre cópias das soluções da elite (a versão com `nPR` aplica a uma fração da elite a cada geração) |

Parâmetros comuns do PR: `tamanhoelite`, `idmin`, `truncate`.

---

## Calibração com irace

A calibração usa `exe_irace`, que recebe todos os parâmetros por linha de comando (CLI11), sempre parte da solução Bang-Bang e imprime **somente o custo final** em `stdout`.

```bash
# Uso: make irace METODO=<método> [NCORES=n]
make irace METODO=sa
make irace METODO=tabu_pr NCORES=4
```

Métodos aceitos: `sa`, `sa_pr`, `ils`, `ils_pr`, `tabu`, `tabu_pr`, `brkga`, `brkga_pr`, `ig`, `ig_pr`.

| Item | Descrição |
|---|---|
| `irace/parameters_<método>.txt` | Espaço de parâmetros de cada método |
| `irace/scenario.txt` | Configurações estatísticas (teste de Friedman, `firstTest = 4`) |
| `irace/instances-list.txt` | Instâncias de treino: `Calibracao/C01` a `Calibracao/C06` |
| `irace/run_irace.sh` | Define o orçamento por método e chama o irace |
| `irace/target-runner` | Executa `exe_irace` e devolve o custo |

Variáveis de ambiente úteis: `NCORES` (execuções em paralelo; use no máximo o número de núcleos físicos menos 1, porque o critério de parada é por tempo) e `TEMPO_MAX` (segundos por execução, padrão 5).

O resultado fica em `irace/resultados/irace_<método>.Rdata`.

Execução direta de uma configuração:

```bash
./exe_irace -i T1R2B --metodo 1 --pr 0 --tempo_max 5 --seed 1 \
            --samax 2930 --alpha 0.995 --tempfinal 1e-5 --beta 1.787 --gamma 0.079
```

(`--metodo`: 1 = SA, 2 = ILS, 3 = Busca Tabu, 4 = BRKGA, 5 = Iterated Greedy; `--pr`: 0 ou 1. A instância é procurada em `Instancia/<nome>.txt`, por exemplo `-i Calibracao/C01`.)

---

## Experimentos e análise

**Instâncias do artigo.** O artigo compara BT (`TABU`) e BTPR (`TABU_pr`) em dez instâncias artificiais, nos cenários A e B, com limite de 5 s e 30 sementes:

| ID no artigo | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| Instância | G01 | G02 | G03 | G05 | G06 | G09 | G10 | G11 | G12 | G14 |
| Reservatórios / bombas | 1 / 4 | 1 / 4 | 1 / 4 | 1 / 4 | 1 / 4 | 1 / 2 | 1 / 5 | 2 / 6 | 3 / 8 | 4 / 12 |

O pipeline completo está em `rodar_experimentos.sh` (veja `experimentos/README.md`), e `gerar_tabelas_paper.py` gera as tabelas LaTeX a partir de `resultados_paper/`:

```bash
INSTANCIAS="G01 G02 G03 G05 G06 G09 G10 G11 G12 G14" bash rodar_experimentos.sh
python3 gerar_tabelas_paper.py resultados_paper tabelas_resultados.tex
```

A pasta `experimentos/` contém o pipeline de comparação entre os métodos (`SA`, `ILS`, `TABU`, `BRKGA`, `IG` e suas versões `_pr`) nas instâncias G01–G13 (padrão do perfil `completo`):

```bash
# Teste rápido (cerca de 1 min)
python3 experimentos/executar_experimento.py --perfil teste

# Experimento completo
python3 experimentos/executar_experimento.py --perfil completo --jobs 3

# Cenário B (sem exigência de volume final); o padrão é o cenário A
python3 experimentos/executar_experimento.py --perfil completo --cenario B --pasta resultados_completo_B --jobs 3

# Análise estatística (figuras, tabelas e relatório)
python3 experimentos/analisar_resultados.py --pasta resultados_completo
```

O executor grava CSVs com FO, gap, convergência e melhores soluções; o analisador gera curvas de convergência, RPD, testes estatísticos (Kruskal-Wallis, Friedman, Wilcoxon, Mann-Whitney, Nemenyi, entre outros) e o efeito do Path Relinking. Os detalhes de opções, parâmetros e arquivos de saída estão em [`experimentos/README.md`](experimentos/README.md).

---

## Observações

- O parâmetro de tempo é um critério de parada, então repetir a mesma semente pode dar resultados ligeiramente diferentes.
- Instâncias de calibração (`T*`, `C*`) não devem ser usadas na comparação final, pois participaram da calibração.
- O `SA_pr` ainda aparece como não calibrado nos experimentos (veja o aviso em `experimentos/README.md`).
- Os valores de parâmetros no `main.cpp` e em `experimentos/executar_experimento.py` vêm de calibrações diferentes; confira qual conjunto usar em cada caso. O `main.cpp` usa `α = 0.6` e o executor de experimentos usa `α = 0.5`.
- Resultados de cenários diferentes devem ficar em pastas diferentes e ser analisados separadamente (a BKS é definida por cenário).
- Não há solver exato (MIP) no projeto: nenhuma instância tem ótimo conhecido, e o BKS não é um limite inferior.
- O `.gitignore` ignora executáveis, objetos, arquivos `.Rdata` e as pastas de resultados (`resultados_*`).