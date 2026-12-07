// Executa as metaheuristicas do projeto (sem altera-las) e imprime: f niveis_ok deficit_final
// uso: runner inst consumo metodo seed tempo alpha     (metodo eval: le o vetor solucao do stdin)
#include <algorithm>
#include <cstdio>
#include <iostream>
#include <string>
#include "definicao_problema/instancia.h"
#include "definicao_problema/solucao.h"
#include "utilitarios/aleatorio.h"
#include "utilitarios/cronometro.h"
#include "utilitarios/util.h"
#include "construtivos/construcao.h"
#include "meta_heuristicas/multiStart.h"
#include "meta_heuristicas/simulatedAnnealing.h"
#include "meta_heuristicas/ils.h"
#include "meta_heuristicas/busca_tabu.h"

int main(int argc, char **argv){
  if(argc < 7) return 2;
  const std::string m = argv[3];
  const double tempo = std::stod(argv[5]);
  Instancia inst = leInstancia(argv[1], argv[2]);
  Solucao s(inst, 10, -1, -1, -1, std::stod(argv[6]));
  semente(std::stoul(argv[4]));

  if(m == "eval" || m == "bb"){
    if(m == "bb") solucaoBangBang(inst, s);
    else{
      TipoVetorSolucao v(inst.nBombas * inst.nHoras);
      for(auto &x : v) std::cin >> x;
      s.alteraVetorSolucao(v);
    }
  }
  else{
    if(m != "multi"){ // Bang-Bang; se violar os niveis, solucao aleatoria
      solucaoBangBang(inst, s);
      if(!validaSolucao(inst, s)) solucaoAleatoria(inst, s);
    }
    const int n = s.getVetorSolucao().size();
    const bool pr = m.size() > 3 && m.compare(m.size() - 3, 3, "_pr") == 0;
    const std::string base = pr ? m.substr(0, m.size() - 3) : m;
    if(base == "multi") multistart(inst, s, tempo);
    else if(base == "sa"){ // parametros padrao do main.cpp
      Cronometro cron;
      double t0 = std::max(temperaturaInicial(inst, s, 1.19, 0.05, 1000), 1.0001e-4);
      double resta = std::max(0.0, tempo - cron.segundosDecorridos());
      if(pr) simulatedAnnealing_path_relinking(inst, s, 0.99, 1000, resta, t0, 1e-4, 6, 0.3, 1.0);
      else simulatedAnnealing(inst, s, 0.99, 1000, resta, t0, 1e-4);
    }
    else if(base == "ils"){
      if(pr) ils_path_relinking(inst, s, 4, 18, tempo, 6, 0.3, 1.0);
      else ils(inst, s, 4, 18, tempo);
    }
    else if(base == "tabu"){
      if(pr) busca_tabu_path_relink(inst, s, n / 2, tempo, 5, 0.3, 1.0);
      else busca_tabu(inst, s, n / 2, tempo);
    }
    else return 2;
  }
  double exc, falta, var;
  s.calculaNivel(exc, falta, var);
  std::printf("%.9f %d %.6f\n", s.funcaoAvaliacao(), (int)validaSolucao(inst, s), var);
}
