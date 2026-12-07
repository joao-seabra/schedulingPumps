# Gerador de instancias TWLS

Requisitos: Python 3, numpy, scipy (com HiGHS) e g++. Rodar na raiz do projeto.

    python3 ferramentas/gerador/gerar_instancias.py --saida Instancia/Gerados --seed-base 2026
    python3 ferramentas/gerador/calibrar.py          # retoma do CSV; apague-o para refazer

ATENCAO: regenerar sobrescreve os meta.json; rode calibrar.py depois. Em outra maquina,
apague Instancia/calibracao_execucoes.csv antes de calibrar.

## Arquivos
- suite.json: uma entrada por instancia (G01-G11 teste, C01-C03 calibracao do irace).
- gerar_instancias.py: sorteio, validacoes e meta.json. modelo.py: avaliador e MIP.
- runner.cpp / calibrar.py: usam o codigo de src/ sem altera-lo.

## Experimento final (secao 6 do documento)

    python3 ferramentas/gerador/calibrar.py --pastas Instancia/Gerados --seeds 10 \
      --metodos sa sa_pr ils ils_pr tabu tabu_pr --saida Instancia/experimento/execucoes.csv

(crie antes a pasta Instancia/experimento). Usa os parametros padrao do main.cpp: depois do
irace, atualize os valores em runner.cpp. Para alpha 0,3 so a G07 esta configurada.

## Decisoes
- G01-G07 compartilham bombas e ruido (familia 1). Tentativa 0 rejeitada na calibracao
  (G03 trivial); usada a tentativa 1 para a familia toda.
- G10 e sorteada ate o Bang-Bang violar os niveis (tentativas rejeitadas no meta.json).
- f* exige volume final >= inicial. vmin gravado explicitamente.
- Parametro extra pico_cap fixa a razao pico de consumo / capacidade (G03, G10).
- Tarifas: dois_picos 0,742 (7-9h e 18-20h), 0,30 (10-17h), 0,14 no resto;
  tres_patamares 0,14 (0-6h), 0,30 (7-17h), 0,742 (18-23h).
- A calibracao nao resorteia sozinha: edite "tentativa" no suite.json.
