# Gerador de instâncias TWLS (v2, alinhado ao artigo)

Requisitos: Python 3, numpy, scipy (HiGHS). Na raiz do projeto:

    python3 ferramentas/gerador/gerar_instancias.py --saida Instancia/Gerados --saida-calibracao Instancia/Calibracao --seed-base 2026

Sobrescreve G01–G14 (teste) e C01–C03 (calibração do irace), com `.txt`, `CONSUMO.txt`, `.meta.json` e `suite_resumo.csv`.
Os arquivos `.txt`/`CONSUMO.txt` têm o mesmo formato lido por `leInstancia()`; nada em `src/` muda.

## Convenções (as do artigo)
N=24, passo 10 min, horário verde (só ponta/fora de ponta), tarifas de Vieira et al. (2018): R$0,7491 / R$0,1409,
ponta padrão 18h–20h59, α=0,5. Reservatórios independentes. Referência exata (MIP) nos cenários A (V_N ≥ V_0) e B (livre).

## Eixos de variação (um fator por vez a partir da família 1, 4 bombas, 96 variáveis)
G01 controle | G02 utilização baixa | G03 utilização alta + consumo na ponta | G04 reservatório apertado |
G05 folgado + volume inicial alto (cenário A muito mais caro que B) | G06 ponta deslocada (17h–19h59) + consumo coincidente |
G07 razão tarifária 2,5 | G08 razão 1,25 + apertado | G09 pequena (48 vars) | G10 bombas heterogêneas 1:8 (120) |
G11 2 reservatórios (144) | G12 3 reservatórios, estresse, Bang-Bang inválido (192) | G13 folgado + volume inicial baixo (A≈B) |
G14 4 reservatórios, 12 bombas (288, opcional).

## Verificação feita (BT e BTPR do código enviado, α=0,5, cenário A)
Gap médio ao ótimo MIP a 5 s (3 sementes): de 0% (G09) a ~14% (G12/G14), com BT×BTPR separáveis em G01, G03–G07, G10, G13;
Em G12 o BTPR fica pior que o BT; em G14 os dois ficam próximos. Bang-Bang fica sempre muito acima do ótimo. G09 é âncora fácil.
Edite `suite.json` para mudar qualquer instância (`tentativa` re-sorteia; mesma `familia` = mesmas bombas e ruído).
`runner.cpp` roda BT/BTPR para conferir dificuldade (compile com os fontes de `src/`).
