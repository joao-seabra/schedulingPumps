// Executa BT e BTPR do projeto (sem altera-los). uso: runner inst consumo metodo seed tempo alpha
// metodo: bb | tabu | tabu_pr (parametros do experimento do artigo). Imprime: f valida deficit_final
#include <algorithm>
#include <cstdio>
#include <string>
#include "definicao_problema/instancia.h"
#include "definicao_problema/solucao.h"
#include "utilitarios/aleatorio.h"
#include "construtivos/construcao.h"
#include "utilitarios/util.h"
#include "meta_heuristicas/busca_tabu.h"

int main(int argc, char **argv){
  if(argc < 7) return 2;
  const std::string m = argv[3];
  const double tempo = std::stod(argv[5]);
  Instancia inst = leInstancia(argv[1], argv[2]);
  Solucao s(inst, 10, -1, -1, -1, std::stod(argv[6]));
  semente(std::stoul(argv[4]));
  solucaoBangBang(inst, s);
  if(m != "bb"){
    if(!validaSolucao(inst, s)) solucaoAleatoria(inst, s);
    const int n = s.getVetorSolucao().size();
    if(m == "tabu") busca_tabu(inst, s, std::max(1, (int)(n * 1.5)), tempo);
    else if(m == "tabu_pr") busca_tabu_path_relink(inst, s, std::max(1, (int)(n * 1.2)), tempo, 12, 0.012, 0.62, 200, 1);
    else return 2;
  }
  double exc, falta, var;
  s.calculaNivel(exc, falta, var);
  std::printf("%.9f %d %.6f\n", s.funcaoAvaliacao(), (int)validaSolucao(inst, s), var);
}
