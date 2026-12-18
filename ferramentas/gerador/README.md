# Gerador de instâncias TWLS (v2, alinhado ao artigo)

Requisitos: Python 3 e numpy. Na raiz do projeto:

    python3 ferramentas/gerador/gerar_instancias.py --saida Instancia/Gerados --saida-calibracao Instancia/Calibracao --seed-base 2026

Sobrescreve G01–G14 (teste) e C01–C03 (calibração do irace), com `.txt`, `CONSUMO.txt`, `.meta.json` e `suite_resumo.csv`.
O gerador é determinístico: com `--seed-base 2026` e o `suite.json` do repositório, os `.txt` e `CONSUMO.txt` saem idênticos aos versionados.
Os arquivos `.txt`/`CONSUMO.txt` têm o mesmo formato lido por `leInstancia()`; nada em `src/` muda.

## Convenções (as do artigo)
N=24, passo 10 min, horário verde (só ponta/fora de ponta), tarifas de Vieira et al. (2018): R$0,7491 / R$0,1409,
ponta padrão 18h–20h59, α=0,5. Reservatórios independentes. Os metadados trazem o desempenho do Bang-Bang nos cenários A (V_N ≥ V_0) e B (livre).
Não há solver exato: as instâncias não têm ótimo conhecido e a referência dos experimentos é a melhor solução conhecida (BKS), obtida das próprias execuções (ver `experimentos/README.md`).

## Eixos de variação (um fator por vez a partir da família 1, 4 bombas, 96 variáveis)
G01 controle | G02 utilização baixa | G03 utilização alta + consumo na ponta | G04 reservatório apertado |
G05 folgado + volume inicial alto (cenário A muito mais caro que B) | G06 ponta deslocada (17h–19h59) + consumo coincidente |
G07 razão tarifária 2,5 | G08 razão 1,25 + apertado | G09 pequena (48 vars) | G10 bombas heterogêneas 1:8 (120) |
G11 2 reservatórios (144) | G12 3 reservatórios, estresse, Bang-Bang inválido (192) | G13 folgado + volume inicial baixo (A≈B) |
G14 4 reservatórios, 12 bombas (288, opcional).

## Arquivos gerados

| Arquivo | Conteúdo |
|---|---|
| `<id>.txt`, `<id>CONSUMO.txt` | Instância no formato lido por `leInstancia()` |
| `<id>.meta.json` | Semente, parâmetros do `suite.json`, descritores de cada reservatório (utilização, pico de consumo/capacidade, folga em horas, posição do volume inicial, heterogeneidade das bombas, consumo na ponta) e resultado do Bang-Bang nos cenários A e B |
| `suite_resumo.csv` | Uma linha por instância (e por α) com os descritores e o resultado do Bang-Bang |

## Observações

- O gerador **não verifica viabilidade** (antes, um MIP detectava instâncias inviáveis e reduzia o consumo em 3% por vez). As instâncias versionadas já foram validadas, e nenhuma precisou de redução. Se criar uma instância nova no `suite.json`, confira com `runner.cpp` (BT/BTPR) que as soluções encontradas são viáveis.
- O Bang-Bang é inválido (viola `vmin`/`vmax`) em G08, G12 e G14 no cenário A, e em C02 e C03; `exigir_bb_invalido` força isso em G12. G09 é uma âncora fácil.
- Edite `suite.json` para mudar qualquer instância (`tentativa` re-sorteia; mesma `familia` = mesmas bombas e ruído).
- `runner.cpp` roda BT/BTPR para conferir dificuldade (compile com os fontes de `src/`).
