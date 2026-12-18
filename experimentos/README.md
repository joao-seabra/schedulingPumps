# Experimentos — Scheduling de Bombas Hidráulicas

Executa as metaheurísticas do projeto sobre as instâncias G01–G13 (padrão do perfil `completo`; a G14 entra com `--instancias`) e exporta os resultados em CSV: FO média, melhor FO, duração, melhor solução e dados de convergência.

## Métodos

`SA`, `SA_pr`, `ILS`, `ILS_pr`, `TABU`, `TABU_pr`, `BRKGA`, `BRKGA_pr`, `IG`, `IG_pr` (o sufixo `_pr` indica path relinking).

Todos partem da solução **Bang-Bang** (a mesma usada na calibração com irace) e param por **tempo de parede**. Para o SA, o cálculo da temperatura inicial conta dentro do limite.

## Requisitos

- `g++` com suporte a C++17
- Python 3.8 ou superior (somente biblioteca padrão)

## Instalação

Extraia a pasta `experimentos/` na **raiz do projeto**, ao lado de `src/` e `Instancia/`:

```
schedulingPumps_git/
├── src/
├── Instancia/
└── experimentos/
    ├── executar_experimento.py
    ├── main_experimento.cpp
    ├── rastreador.h
    └── README.md
```

Os fontes de `src/` **não são alterados nem copiados**, com uma exceção: o script gera `<pasta>/build/solucao_instrumentada.cpp`, uma cópia de `solucao.cpp` com os ganchos de rastreamento, e compila `build/experimento` usando essa cópia no lugar do original e os demais arquivos direto de `src/`. A compilação é pulada quando o executável já existe e o código (`src/`, `main_experimento.cpp`, `rastreador.h`) não mudou. Se `solucao.cpp` mudar a ponto de os ganchos não encontrarem seus pontos de inserção, o script aborta com uma mensagem.

## Uso

```bash
# Teste rápido (cerca de 1 min): G01 e G10, 3 sementes, limites de 0,5 e 1 s
python3 experimentos/executar_experimento.py --perfil teste

# Somente o iterated greedy
python3 experimentos/executar_experimento.py --perfil teste --pasta resultados_ig --metodos IG IG_pr

# Experimento completo (cerca de 1 h 40 min com 3 processos)
python3 experimentos/executar_experimento.py --perfil completo --jobs 3

# Refazer apenas os CSVs a partir dos resultados já gerados
python3 experimentos/executar_experimento.py --perfil completo --so-analise
```

### Perfis

| | `teste` | `completo` |
|---|---|---|
| Instâncias | G01, G10 | G01–G13 |
| Sementes por método e instância | 3 | 30 (1 a 30) |
| Limites de tempo | 0,5 s e 1 s | 1 s, 2 s e 5 s |
| Referência (tempo / sementes) | 5 s / 1 | 10 s / 3 (sementes 1001 a 1003) |

### Opções

| Opção | Descrição |
|---|---|
| `--perfil {teste,completo}` | Perfil base (padrão: `teste`). |
| `--pasta DIR` | Pasta de saída (padrão: `resultados_<perfil>`). |
| `--jobs N` | Processos em paralelo (padrão: mín(4, núcleos − 1)). |
| `--instancias G01 G02 ...` | Sobrescreve a lista de instâncias (ex.: para incluir a G14). |
| `--cenario {A,B}` | Cenário de volume final (padrão: `A`). Ver a seção abaixo. |
| `--metodos SA ILS ...` | Sobrescreve a lista de métodos. |
| `--sementes N` | Sobrescreve o número de sementes (1..N). |
| `--limites 1 2 5` | Sobrescreve os limites; **o maior é o tempo real das execuções**. |
| `--tempo-ref S` | Tempo das execuções de referência; `0` desliga. |
| `--sementes-ref N` | Número de sementes da referência. |
| `--so-analise` | Não executa nada; apenas regera os CSVs. |

### Boas práticas de execução

- A parada é por tempo, então processos disputando CPU distorcem os resultados. Use `--jobs` **menor ou igual ao número de núcleos físicos menos 1** e não use a máquina para outras tarefas durante a rodada.
- Se a execução for interrompida, rode **o mesmo comando** de novo: apenas as execuções que faltam são refeitas.
- A pasta guarda uma impressão digital da configuração (parâmetros, instâncias, código-fonte e script). Se algo disso mudou, o script se recusa a misturar resultados e pede outra `--pasta`.

## Cenários de volume final (A e B)

| Cenário | Exigência | Penalidade `p3` | Execução é viável se |
|---|---|---|---|
| `A` (padrão) | Volume final ≥ volume inicial | `ρ_max` | níveis horários OK **e** `deficit_final` ≤ 1e-3 |
| `B` | Nenhuma sobre o volume final | `0` | níveis horários OK |

O cenário vale para a pasta inteira (execuções principais e de referência) e entra na impressão digital da configuração, então **cada cenário deve ter sua própria `--pasta`** (por exemplo `resultados_A` e `resultados_B`). A FO não é comparável entre cenários, e a BKS e o RPD são calculados dentro de cada cenário.

## Reproduzindo o protocolo do artigo

O artigo compara `TABU` (BT) e `TABU_pr` (BTPR) em **dez instâncias**, nos cenários A e B, com 30 sementes (1 a 30, as mesmas para os dois métodos) e limite de 5 s. Os IDs 1 a 10 das tabelas do artigo seguem a ordem abaixo:

| ID no artigo | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| Instância | G01 | G02 | G03 | G05 | G06 | G09 | G10 | G11 | G12 | G14 |
| Reservatórios / bombas | 1 / 4 | 1 / 4 | 1 / 4 | 1 / 4 | 1 / 4 | 1 / 2 | 1 / 5 | 2 / 6 | 3 / 8 | 4 / 12 |

As demais instâncias de `Instancia/Gerados/` (G04, G07, G08, G13) não entram no artigo. O ID do artigo é a posição da instância na lista `instancias` do `metadados.json` (é assim que `gerar_tabelas_paper.py` numera as linhas).

A forma mais simples é o script da raiz, que roda os dois cenários, a análise e, no fim, o irace:

```bash
INSTANCIAS="G01 G02 G03 G05 G06 G09 G10 G11 G12 G14" bash rodar_experimentos.sh   # sem INSTANCIAS, usa todas as G*.txt
SMOKE=1 bash rodar_experimentos.sh        # teste rápido (~10 min) para validar o ambiente
SKIP_IRACE=1 bash rodar_experimentos.sh   # só os cenários A e B e a análise
```

Variáveis do script: `OUT` (padrão `resultados_paper`), `JOBS` (3), `SEEDS` (30), `LIMITES` ("1 2 5"; o maior é o tempo real), `TEMPO_REF` (60) e `SEEDS_REF` (3) para a busca da BKS, `IRACE_METODOS` ("sa sa_pr brkga brkga_pr"), `SKIP_IRACE` e `SKIP_ANALISE`. Se interromper, rode o mesmo comando de novo: só o que falta é refeito. Saída em `resultados_paper/`: `ambiente.txt` (CPU, SO, compilador), `cenario_A/` e `cenario_B/` (CSVs, figuras e `analise/relatorio.md`), `irace/` (elites e `parametros_sugeridos.txt`), `logs/` e `RESUMO.txt`.

O mesmo, sem o script (por cenário):

```bash
python3 experimentos/executar_experimento.py --perfil completo --cenario A --pasta resultados_paper/cenario_A \
    --instancias G01 G02 G03 G05 G06 G09 G10 G11 G12 G14 --metodos TABU TABU_pr \
    --sementes 30 --limites 1 2 5 --tempo-ref 60 --sementes-ref 3 --jobs 3
python3 experimentos/analisar_resultados.py --pasta resultados_paper/cenario_A --bks resultados_paper/cenario_A
# repita com --cenario B e a pasta cenario_B
```

As tabelas LaTeX do artigo (`tabelas_resultados.tex`) saem de `python3 gerar_tabelas_paper.py [resultados_paper] [saida.tex]`, que lê `csv/execucoes.csv` e `analise/tabelas/melhor_conhecida.csv` de cada cenário (limite de 5 s, só execuções viáveis).

A BKS é a menor `fo` viável entre as 3 execuções de 60 s e todas as execuções principais do mesmo cenário. Ela **não é o ótimo** e inclui as execuções dos próprios métodos comparados, então o RPD não é negativo. Como as execuções são limitadas por tempo, o resultado depende da máquina e da carga durante a rodada (o artigo usa um AMD Ryzen 7 3700U, 4 núcleos e 8 *threads*, com 3 execuções em paralelo); use no máximo (núcleos físicos − 1) processos.

## Parâmetros dos métodos

Definidos em `PARAMETROS`, no início de `executar_experimento.py`. Permanecem fixos em todas as repetições; apenas a semente varia.

| Método | Parâmetros |
|---|---|
| SA | `samax`=1000, `alpha`=0,99, `tempfinal`=1e-4, `beta`=1,19, `gamma`=0,05 |
| SA_pr | **provisório**: `samax`=2210, `alpha`=0,995, `tempfinal`=1e-4, `beta`=1,778, `gamma`=0,101, `tamanhoelite`=31, `idmin`=0,279, `truncate`=0,72 |
| ILS | `vezesmax`=4, `nivelmax`=18 |
| ILS_pr | `vezesmax`=5, `nivelmax`=9, `tamanhoelite`=17, `idmin`=0,18, `truncate`=0,43 |
| TABU | `multiplicador`=1,95 (lista tabu `L` = ⌊\|vetor\| · multiplicador⌋; o tempo tabu é sorteado em [0,8 L; 1,2 L]) |
| TABU_pr | `multiplicador`=2,1, `iterAtivRC`=200, `iteracoesRC`=1, `tamanhoelite`=4, `idmin`=0,023, `truncate`=0,41 (versão com `chancepr` comentada no código) |
| BRKGA | `pop`=2250, `elite`=0,2555, `mutante`=0,126, `herdar`=0,73 |
| BRKGA_pr | `pop`=2311, `elite`=0,24, `mutante`=0,17, `herdar`=0,748, `truncate`=0,741, `geracaoAtivPR`=1000 |
| IG | `d`=2, `temperatura`=0,0002 |
| IG_pr | `d`=2, `temperatura`=0,0024, `tamanhoelite`=18, `idmin`=0,0624, `truncate`=0,53, `iterAtivRC`=200, `iteracoesRC`=36 |

Função objetivo: peso da energia α = 0,5 (β = 0,5), `quant_min` = 10 (o `main.cpp` interativo usa α = 0,6). Os parâmetros de TABU e TABU_pr são os do artigo (calibrados com irace), em que `k` = `multiplicador`, `E_max` = `tamanhoelite`, `ID_min` = `idmin`, `τ` = `truncate`, `I_ativ` = `iterAtivRC` e `I_PR` = `iteracoesRC`.

> **Atenção:** o SA_pr ainda não foi calibrado. Rode `make irace METODO=sa_pr` e atualize os valores acima antes da rodada definitiva. O script imprime um aviso enquanto isso não for feito.

## Como as medições são feitas

- **Cronômetro:** inicia depois da leitura da instância e da construção Bang-Bang. `duracao_s` é o tempo de parede do método.
- **Semente:** `semente(seed)` é chamada antes da construção, como em `main_irace.cpp`.
- **Convergência:** cada vez que uma solução avaliada tem FO menor que a melhor vista até então, o programa registra tempo, número de avaliações, FO, energia e interrupções. O ponto `t≈0` é a solução Bang-Bang.
- **Avaliações:** conta cada cálculo de FO (cálculos de delta de movimento e avaliações completas).
- **Limites menores que o máximo:** os métodos usam o tempo apenas como critério de parada, então a curva de uma execução de 5 s contém o que uma execução de 1 s ou 2 s com a mesma semente teria encontrado. O `resumo.csv` lê esses limites da curva (`origem = curva`); o limite máximo usa a solução realmente retornada (`origem = retorno`).
- **Verificação:** o programa reavalia do zero a solução final e a melhor encontrada. Se a FO incremental diferir da reavaliada, a execução é rejeitada.
- **Reprodutibilidade:** como a parada é por tempo, repetir a mesma semente pode dar resultados ligeiramente diferentes.

## Arquivos gerados

```
resultados_<perfil>/
├── metadados.json      configuração, parâmetros, máquina, impressão digital
├── bruto/              um .json por execução (curva e soluções completas)
├── build/              solucao_instrumentada.cpp e o executável
└── csv/                arquivos de análise (abaixo)
```

Os CSVs usam vírgula como separador e ponto como decimal.

Definição usada em todos os arquivos: `gap_pct = 100 · (FO − FO_ref) / FO_ref`, onde `FO_ref` é a melhor FO já avaliada na instância, entre todos os métodos, fases e sementes (principal e referência).

### `execucoes.csv` — uma linha por execução

| Coluna | Significado |
|---|---|
| `id_execucao`, `fase`, `instancia`, `metodo`, `semente` | Identificação (`fase` = `principal` ou `referencia`). |
| `limite_s`, `duracao_s` | Limite nominal e duração real. |
| `avaliacoes` | Avaliações de FO realizadas. |
| `fo_inicial` | FO da solução Bang-Bang. |
| `fo_retornada` | FO da solução que o método devolveu. |
| `fo_melhor_avaliada` | Menor FO avaliada durante a execução. |
| `gap_pct` | Gap de `fo_retornada` para a melhor FO da instância. |
| `tempo_ate_melhor_s` | Instante em que a melhor FO foi encontrada. |
| `viavel` | 1 se a solução retornada respeita os limites do reservatório. |
| `energia`, `interrupcoes` | Custo de energia e número de interrupções da solução retornada. |
| `excedente`, `falta`, `deficit_final` | Violações de nível da solução retornada. |

`fo_retornada` e `fo_melhor_avaliada` deveriam coincidir. Diferenças indicam que o método descartou uma solução que ele mesmo havia avaliado.

### `resumo.csv` — instância × método × limite (30 sementes)

`instancia`, `metodo`, `limite_s`, `origem`, `n`, `fo_media`, `fo_mediana`, `fo_desvio`, `fo_iqr`, `fo_min`, `fo_max`, `gap_medio_pct`, `viaveis_pct` e `duracao_media_s`. As duas últimas só são preenchidas no limite máximo.

### `tabela_fo_media.csv`

FO média no limite máximo, com instâncias nas linhas e métodos nas colunas.

### `melhor_por_instancia.csv`

Melhor FO encontrada em cada instância (qualquer método, fase ou semente), com `metodo`, `fase`, `semente`, `tempo_encontrada_s`, `viavel`, `energia`, `interrupcoes` e `id_execucao`.

### `melhores_solucoes.csv` e `melhores_solucoes_vetores.csv`

A primeira traz, para cada par instância × método, a melhor solução avaliada (mesmas colunas do arquivo anterior). A segunda traz essas soluções em formato longo: `instancia`, `metodo`, `bomba`, `hora`, `minutos` (0 a 60 por hora e bomba).

### `convergencia.csv` — uma linha por melhora

`id_execucao`, `fase`, `instancia`, `metodo`, `semente`, `ponto`, `tempo_s`, `avaliacoes`, `fo`, `gap_pct`, `energia`, `interrupcoes`. Serve para curvas individuais e para convergência por avaliações.

### `convergencia_media.csv` — curva agregada pronta para gráficos

Só execuções principais. Para cada instância × método, em uma grade de tempo comum (101 pontos lineares até o limite máximo mais pontos logarítmicos a partir de 1 ms): `tempo_s`, `n`, `fo_media`, `fo_mediana`, `fo_min`, `fo_max`, `gap_medio_pct`. O valor em cada instante é a melhor FO que cada execução já tinha alcançado até ali.

## Observações para a análise

- Em algumas instâncias (por exemplo G02) a solução Bang-Bang inicial é inviável e tem FO da ordem de 10⁶. Em gráficos de convergência use escala logarítmica ou omita o ponto inicial.
- A G14 existe em `Instancia/Gerados/` mas não faz parte da configuração padrão (o perfil `completo` vai até a G13). Instâncias de calibração (`C01`–`C06`) e `T1R2B`, `T2`, `T3` não devem ser usadas na comparação, pois foram usadas no irace.
- O BRKGA não compara a última geração com a melhor solução antes de retornar, o que pode fazer `fo_retornada` ser pior que `fo_melhor_avaliada` (visto em limites curtos). Confira essa diferença no `execucoes.csv` e decida se corrige o código antes da rodada definitiva.
- Para uma melhor FO de referência mais forte, aumente `--tempo-ref` (por exemplo 60).

## Análise dos resultados

Depois que o executor terminar, `analisar_resultados.py` lê os CSVs e gera figuras, tabelas de testes estatísticos e um relatório.

```bash
python3 -m pip install numpy pandas scipy matplotlib
python3 experimentos/analisar_resultados.py --pasta resultados_completo
```

### Gráficos TTT (time-to-target)

```bash
# apenas os TTT
python3 experimentos/analisar_resultados.py --pasta resultados_completo_p3_0 --so-ttt
```

A BKS de cada instância é a menor FO das pastas `resultados_comparativo*` (ou das passadas em `--bks`). Os alvos fácil, médio e difícil são `BKS × 1,15`, `× 1,10` e `× 1,05`, isto é, 15%, 10% e 5% **acima** da BKS (`--alvos` recebe as qualidades `q` = 0,85, 0,90 e 0,95, e o alvo é `BKS × (2 − q)`; mude com `--alvos`). A pasta da BKS precisa ter sido gerada com a mesma função objetivo **e o mesmo cenário (A ou B)** da pasta analisada. Saídas: `figuras/ttt_<instância>`, `figuras/ttt_geral` e `tabelas/ttt_*.csv`. A figura agregada (`ttt_geral`) soma todas as instâncias (n execuções por método = instâncias × sementes); o patamar inicial em torno de 10% vem de instâncias em que o alvo é atingido quase de imediato, e a curva agregada pode esconder instâncias em que um método é pior.

A saída vai para `resultados_completo/analise/` (`figuras/`, `tabelas/` e `relatorio.md`).

| Opção | Descrição |
|---|---|
| `--pasta DIR` | Pasta de resultados (a que contém `csv/`). Obrigatória. |
| `--saida DIR` | Pasta de saída (padrão: `<pasta>/analise`). |
| `--limite S` | Limite de tempo usado nos testes e nas figuras de RPD (padrão: o maior). |
| `--referencia-extra DIR [DIR ...]` | Pastas de resultados adicionais (ex.: execuções longas) usadas para recalcular a melhor FO conhecida. |
| `--bks DIR [DIR ...]` | Pastas de onde sai a BKS dos gráficos TTT (padrão: `resultados_comparativo*`). |
| `--alvos Q [Q ...]` | Qualidades `q` dos alvos TTT, em (0, 1]; o alvo é `BKS × (2 − q)` (padrão: 0,85 0,90 0,95, isto é, BKS + 15%, 10% e 5%). |
| `--so-ttt` | Gera apenas os gráficos TTT. |
| `--alpha A` | **Nível de significância** (padrão: 0,05). Não é o peso α da energia da função objetivo. |
| `--dpi N` | Resolução das figuras (padrão: 150). |
| `--formatos png pdf svg` | Formatos das figuras (padrão: `png`). |
| `--escala-x {log,linear}` | Eixo do tempo nas curvas de convergência (padrão: `log`). |
| `--escala-y {symlog,log,linear}` | Eixo y das curvas (padrão: `symlog`). |
| `--ymax Y` | Limite superior do eixo y nas curvas, em % (padrão: automático). |

**Melhor FO conhecida:** por padrão é a menor FO avaliada na pasta analisada (execuções principais e de referência). Para fortalecer a referência, rode execuções longas em outra pasta e passe-a ao analisador:

```bash
python3 experimentos/executar_experimento.py --perfil completo \
    --pasta resultados_referencia_longa --metodos TABU TABU_pr SA SA_pr \
    --sementes 3 --limites 60 --tempo-ref 0 --jobs 3

python3 experimentos/analisar_resultados.py --pasta resultados_completo \
    --referencia-extra resultados_referencia_longa
```

O analisador usa o menor valor entre as pastas, confere se as instâncias são as mesmas (a FO da solução Bang-Bang precisa coincidir) e grava `tabelas/melhor_conhecida.csv` com a origem de cada valor, o instante em que foi achado e quanto a referência extra reduziu a melhor da pasta principal. A melhor conhecida não é limite inferior. Métodos baseados em ordem (Mann-Whitney, Kruskal-Wallis, Friedman, Nemenyi, Wilcoxon) não mudam com uma referência menor; mudam os valores de RPD e os testes sensíveis à escala (ANOVA de medidas repetidas e t pareado).

**RPD:** `RPD = 100 · (f − f_bk) / f_bk`, com `f_bk` a melhor FO conhecida da instância (`melhor_por_instancia.csv`). Para a média, `f` é a FO média: `RPD_médio = 100 · (f_médio − f_bk) / f_bk`. Nas curvas, o eixo y recorta o início (Bang-Bang inviável, RPD enorme) para destacar a região final; use `--ymax` para controlar.

### Figuras (`analise/figuras/`)

| Arquivo | Conteúdo |
|---|---|
| `convergencia_<instância>` | RPD médio × tempo por método, com faixa interquartil. |
| `convergencia_todas_tempo`, `convergencia_todas_avaliacoes` | Todas as instâncias em uma figura, por tempo e por número de avaliações. |
| `convergencia_geral_tempo`, `convergencia_geral_avaliacoes` | Média sobre as instâncias. |
| `rpd_mapa_de_calor`, `rpd_barras`, `rpd_boxplots` | RPD médio por instância e método; barras com desvio padrão; distribuição por execução. |
| `rpd_vs_limite` | Sensibilidade ao limite de tempo (se houver mais de um limite). |
| `diagrama_diferenca_critica` | Ranks médios com a diferença crítica de Nemenyi. |
| `matriz_vitorias_mannwhitney` | Em quantas instâncias cada método vence outro de forma significativa. |

Métodos com o mesmo nome base têm a mesma cor, e a versão com path relinking é tracejada (ou hachurada, nas barras e boxplots).

### Testes estatísticos (`analise/tabelas/`)

| Nível | Paramétrico | Não paramétrico |
|---|---|---|
| Pressupostos, por instância | Shapiro-Wilk (normalidade), Levene/Brown-Forsythe (variâncias) | |
| Global, por instância (amostras independentes) | ANOVA e ANOVA de Welch | Kruskal-Wallis |
| Pares, por instância (Holm em todos os pares) | t de Welch | Mann-Whitney, δ de Cliff e A12 |
| Global, entre instâncias (instância = bloco) | ANOVA de medidas repetidas | Friedman e Iman-Davenport |
| Pares, entre instâncias (Holm) | t pareado | Wilcoxon e Nemenyi |

Tabelas adicionais: `rpd_por_instancia` (RPD médio, desvio, mediana, IQR, mínimo e máximo, para cada limite), `rpd_geral`, `ranking_medio`, e `efeito_path_relinking_por_instancia` / `efeito_path_relinking_global`, que comparam cada método com a sua versão `_pr`.

O `relatorio.md` resume tudo isso em texto, sem conclusões sobre superioridade; ele apenas reporta os resultados dos testes.

Para comparar apenas BT e BTPR (como no artigo), o teste por instância é o U de Mann-Whitney bilateral sobre o RPD das 30 execuções (amostras independentes, pois a mesma semente não implica o mesmo caminho), com o δ de Cliff como tamanho do efeito (desprezível < 0,147, pequeno < 0,33, médio < 0,474, grande acima). Entre instâncias usam-se o Wilcoxon dos postos sinalizados e o t pareado sobre o RPD médio. Com só dois métodos não há ajuste de Holm entre métodos, e o ajuste para as dez instâncias deve ser indicado à parte.

**Limitações a considerar ao interpretar:**

- Entre instâncias, com N = 10, o Wilcoxon exato bilateral tem p mínimo de cerca de 0,002. Com 45 pares, o ajuste de Holm pode impedir qualquer resultado significativo; nesse caso use o diagrama de diferença crítica ou as comparações por instância.
- A ANOVA de medidas repetidas não corrige a esfericidade.
- Nos limites menores que o máximo, as FOs vêm da curva de convergência e não da solução retornada.

## Estimativa de tempo

Com 4 processos, o perfil completo leva cerca de 1 h nas execuções principais (10 métodos × 10 instâncias × 30 sementes × 5 s) mais cerca de 13 min de referência. O script mostra a estimativa antes de começar.