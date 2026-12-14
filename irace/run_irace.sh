#!/bin/bash
# Uso:  ./irace/run_irace.sh <sa|sa_pr|ils|ils_pr|tabu|tabu_pr|brkga|brkga_pr|ig|ig_pr> [maxExperiments]
# Rode a partir da raiz do projeto (ou via: make irace METODO=sa).
#
# Variaveis opcionais:
#   NCORES=4      execucoes em paralelo (use <= nucleos fisicos - 1: o criterio de
#                 parada e por tempo, entao CPU disputada distorce o resultado)
#   TEMPO_MAX=5   segundos por execucao

set -e
METODO=$1
if [ -z "$METODO" ]; then
  echo "Uso: $0 <sa|sa_pr|ils|ils_pr|tabu|tabu_pr|brkga|brkga_pr|ig|ig_pr> [maxExperiments]"; exit 1
fi

cd "$(dirname "$0")/.."
ROOT=$(pwd)

case "$METODO" in
  sa)       FIXED="--metodo 1 --pr 0"; BUDGET=2000 ;;
  sa_pr)    FIXED="--metodo 1 --pr 1"; BUDGET=2500 ;;
  ils)      FIXED="--metodo 2 --pr 0"; BUDGET=800  ;;
  ils_pr)   FIXED="--metodo 2 --pr 1"; BUDGET=1500 ;;
  tabu)     FIXED="--metodo 3 --pr 0"; BUDGET=600  ;;
  tabu_pr)  FIXED="--metodo 3 --pr 1"; BUDGET=2000 ;;
  # BRKGA sem PR = nPR 0 (main_irace.cpp forca nPR=0 quando --pr 0).
  # 4 parametros -> 4 iteracoes do irace, ~50 configuracoes iniciais.
  brkga)    FIXED="--metodo 4 --pr 0"; BUDGET=1200 ;;
  # 5 parametros (inclui nPR); estocasticidade alta -> um pouco mais de budget.
  brkga_pr) FIXED="--metodo 4 --pr 1"; BUDGET=1500 ;;
  ig)       FIXED="--metodo 5 --pr 0"; BUDGET=800  ;;
  ig_pr)    FIXED="--metodo 5 --pr 1"; BUDGET=2500 ;;
  *) echo "Metodo invalido: $METODO"; exit 1 ;;
esac
[ -n "$2" ] && BUDGET=$2

make exe_irace
mkdir -p irace/resultados
chmod +x irace/target-runner

export IRACE_ROOT="$ROOT"
export IRACE_FIXED_ARGS="$FIXED"
export TEMPO_MAX="${TEMPO_MAX:-5}"
export IRACE_METODO="$METODO"
export IRACE_BUDGET="$BUDGET"
export IRACE_NCORES="${NCORES:-1}"

Rscript -e '
root   <- Sys.getenv("IRACE_ROOT")
metodo <- Sys.getenv("IRACE_METODO")
sc <- irace::readScenario(filename = file.path(root, "irace", "scenario.txt"))
sc$parameterFile       <- file.path(root, "irace", paste0("parameters_", metodo, ".txt"))
sc$targetRunner        <- file.path(root, "irace", "target-runner")
sc$trainInstancesFile  <- file.path(root, "irace", "instances-list.txt")
sc$trainInstancesDir   <- ""
sc$execDir             <- root
sc$logFile             <- file.path(root, "irace", "resultados", paste0("irace_", metodo, ".Rdata"))
sc$maxExperiments      <- as.integer(Sys.getenv("IRACE_BUDGET"))
sc$parallel            <- as.integer(Sys.getenv("IRACE_NCORES"))
irace::irace(scenario = sc)
'
echo "Concluido. Resultado: irace/resultados/irace_${METODO}.Rdata"
echo "Melhores configuracoes (no R):"
echo "  load(\"irace/resultados/irace_${METODO}.Rdata\"); irace::print_configurations(irace::removeConfigurationsMetaData(iraceResults\$allElites[[length(iraceResults\$allElites)]]))"