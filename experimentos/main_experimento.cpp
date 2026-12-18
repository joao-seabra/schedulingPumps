// Executa UMA rodada (instancia, metodo, semente, tempo) e imprime um JSON.
#include <algorithm>
#include <iomanip>
#include <iostream>
#include <map>
#include <string>

#include "definicao_problema/instancia.h"
#include "definicao_problema/solucao.h"
#include "utilitarios/aleatorio.h"
#include "utilitarios/cronometro.h"
#include "utilitarios/util.h"
#include "construtivos/construcao.h"
#include "meta_heuristicas/simulatedAnnealing.h"
#include "meta_heuristicas/ils.h"
#include "meta_heuristicas/busca_tabu.h"
#include "meta_heuristicas/BRKGA.hpp"
#include "meta_heuristicas/iterated_greedy.hpp"
#include "rastreador.h"

static std::map<std::string, std::string> args;

static std::string txt(const std::string &k){
  if(!args.count(k)){ std::cerr << "Falta o argumento --" << k << "\n"; std::exit(2); }
  return args[k];
}
static double num(const std::string &k){ return std::stod(txt(k)); }
static int inteiro(const std::string &k){ return std::stoi(txt(k)); }

static void imprimeVetor(const TipoVetorSolucao &v){
  std::cout << "[";
  for(size_t i = 0; i < v.size(); i++) std::cout << (i ? "," : "") << v[i];
  std::cout << "]";
}

// Reavalia do zero e imprime as caracteristicas da solucao.
static void imprimeSolucao(Instancia &inst, const Solucao &base, const TipoVetorSolucao &v, bool exigeVolumeFinal){
  Solucao s = base;
  s.alteraVetorSolucao(v);
  double excedente, falta, variacao;
  s.calculaNivel(excedente, falta, variacao);
  // Cenario A: alem dos limites horarios, exige V_N >= V_0 (deficit_final == 0).
  // Cenario B: so os limites horarios.
  const bool viavel = validaSolucao(inst, s) && (!exigeVolumeFinal || variacao <= 1e-3);
  std::cout << "{\"fo\":" << s.getFAvaliacao()
            << ",\"energia\":" << s.getCustoEnergia()
            << ",\"interrupcoes\":" << s.getNInterrupcoes()
            << ",\"viavel\":" << (viavel ? 1 : 0)
            << ",\"excedente\":" << excedente
            << ",\"falta\":" << falta
            << ",\"deficit_final\":" << variacao
            << ",\"vetor\":";
  imprimeVetor(v);
  std::cout << "}";
}

int main(int argc, char *argv[]){
  for(int i = 1; i + 1 < argc; i += 2) args[std::string(argv[i]).substr(2)] = argv[i + 1];

  const std::string metodo = txt("metodo");
  const double tempoMax = num("tempo");

  Instancia inst = leInstancia(txt("arq"), txt("consumo"));
  // Cenario de volume final (Tabela 1 do paper):
  //   A (padrao): penalidade3 = -1 -> o construtor calcula rho3 = rho_max (volume final >= inicial)
  //   B         : penalidade3 =  0 -> sem cobranca pelo volume final
  const std::string cenario = args.count("cenario") ? args["cenario"] : "A";
  if(cenario != "A" && cenario != "B"){ std::cerr << "--cenario deve ser A ou B\n"; return 2; }
  const double penalidade3 = (cenario == "B") ? 0.0 : -1.0;
  const bool exigeVolumeFinal = (cenario == "A");
  Solucao s(inst, 10, -1, -1, penalidade3, 0.5);   // quant_min = 10, peso da energia = 0.5
  semente(static_cast<unsigned>(inteiro("seed")));
  solucaoBangBang(inst, s);               // mesma solucao inicial do irace
  const Solucao inicial = s;

  rastreador.ativo = true;
  rastreador.cron = Cronometro();
  rastreador.registra(s.getVetorSolucao(), s.getFAvaliacao(), s.getCustoEnergia(), s.getNInterrupcoes());

  Cronometro cron;
  if(metodo == "SA" || metodo == "SA_pr"){
    const int saMax = inteiro("samax");
    const double tempFinal = num("tempfinal");
    double t0 = temperaturaInicial(inst, s, num("beta"), num("gamma"), saMax);
    t0 = std::max(t0, tempFinal * 1.0001);
    const double resta = std::max(0.0, tempoMax - cron.segundosDecorridos());
    if(metodo == "SA")
      simulatedAnnealing(inst, s, num("alpha"), saMax, resta, t0, tempFinal);
    else
      simulatedAnnealing_path_relinking(inst, s, num("alpha"), saMax, resta, t0, tempFinal,
                                        inteiro("tamanhoelite"), num("idmin"), num("truncate"));
  }
  else if(metodo == "ILS")
    ils(inst, s, inteiro("vezesmax"), inteiro("nivelmax"), tempoMax);
  else if(metodo == "ILS_pr")
    ils_path_relinking(inst, s, inteiro("vezesmax"), inteiro("nivelmax"), tempoMax,
                       inteiro("tamanhoelite"), num("idmin"), num("truncate"));
  else if(metodo == "TABU" || metodo == "TABU_pr"){
    const int lista = std::max(1, (int)(s.getVetorSolucao().size() * num("multiplicador")));
    if(metodo == "TABU")
      busca_tabu(inst, s, lista, tempoMax);
    else
      /*busca_tabu_path_relink(inst, s, lista, tempoMax, inteiro("tamanhoelite"),
                             num("idmin"), num("truncate"), num("chancepr")); */
        busca_tabu_path_relink(inst, s, lista, tempoMax, inteiro("tamanhoelite"), num("idmin"),
          num("truncate"), inteiro("iterAtivRC"), inteiro("iteracoesRC"));
  }
  else if(metodo == "BRKGA"){
    brkga(inst, s, inteiro("pop"), num("elite"), num("mutante"), num("herdar"),
          metodo == "BRKGA" ? 0.0 : num("npr"), tempoMax);
  }
  else if(metodo == "BRKGA_pr"){
    brkga(inst, s, inteiro("pop"), num("elite"), num("mutante"), num("herdar"),
          num("truncate"), inteiro("geracaoAtivPR"), tempoMax);
  }
  else if(metodo == "IG")
    iterated_greedy(inst, s, inteiro("d"), num("temperatura"), tempoMax);
  else if(metodo == "IG_pr")
    iterated_greedy_pr(inst, s, inteiro("d"), num("temperatura"), inteiro("tamanhoelite"), num("idmin"),
                       num("truncate"), inteiro("iterAtivRC"), inteiro("iteracoesRC"), tempoMax);
  else { std::cerr << "Metodo desconhecido: " << metodo << "\n"; return 2; }

  const double duracao = cron.segundosDecorridos();
  rastreador.ativo = false;

  std::cout << std::setprecision(15);
  std::cout << "{\"cenario\":\"" << cenario << "\",\"duracao\":" << duracao
            << ",\"avaliacoes\":" << rastreador.avaliacoes
            << ",\"fo_inicial\":" << inicial.getFAvaliacao()
            << ",\"n_bombas\":" << inst.nBombas
            << ",\"n_horas\":" << inst.nHoras
            << ",\"retornada\":";
  imprimeSolucao(inst, inicial, s.getVetorSolucao(), exigeVolumeFinal);
  std::cout << ",\"melhor\":";
  imprimeSolucao(inst, inicial, rastreador.melhorVetor, exigeVolumeFinal);
  std::cout << ",\"curva\":[";
  for(size_t i = 0; i < rastreador.pontos.size(); i++){
    const PontoConvergencia &p = rastreador.pontos[i];
    std::cout << (i ? "," : "") << "[" << p.tempo << "," << p.avaliacoes << "," << p.fo
              << "," << p.energia << "," << p.interrupcoes << "]";
  }
  std::cout << "]}" << std::endl;
  return 0;
}