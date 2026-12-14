#include <iostream>
#include <iomanip>
#include <string>
#include <algorithm>
#include "CLI11.hpp"

#include "../src/definicao_problema/instancia.h"
#include "../src/definicao_problema/solucao.h"
#include "../src/utilitarios/cronometro.h"
#include "../src/utilitarios/aleatorio.h"

#include "../src/construtivos/construcao.h"
#include "../src/meta_heuristicas/simulatedAnnealing.h"
#include "../src/meta_heuristicas/ils.h"
#include "../src/meta_heuristicas/busca_tabu.h"
#include "../src/meta_heuristicas/BRKGA.hpp"
#include "../src/meta_heuristicas/iterated_greedy.hpp"

// Calibracao via irace. Solucao inicial: SEMPRE Bang-Bang.
// Saida (stdout): somente o custo final, em notacao fixa (sem 'e+06').
int main(int argc, char* argv[]) {

  CLI::App app{"Sintonia das metaheuristicas de pump scheduling via irace"};

  std::string nomeInstancia;
  int seed = 12345;
  double tempoMax = 5.0;      // limite TOTAL (inclui o calculo da temperatura inicial do SA)

  int metodo = 1;             // 1 = SA, 2 = ILS, 3 = Busca Tabu, 4 = BRKGA
  int usaPR = 0;              // 0 = sem Path Relinking, 1 = com Path Relinking

  // --- Simulated Annealing ---
  int    saMax = 1000;
  double alphaSA = 0.99;
  double tempFinal = 1e-4;
  double beta = 1.19;
  double gamma = 0.05;

  // --- ILS ---
  int vezesMax = 4;
  int nivelMax = 18;

  // --- Busca Tabu ---
  int tamanhoListaTabuDen = 2; // tamanho da lista = |vetor solucao| / denominador
  double chancePR = 0.7;
  int iterAtivRC = 50;
  int iteracoesRC = 20;

  // --- BRKGA ---
  // Sem PR (--pr 0): brkga(..., nPR = 0.0, ...). O irace nao sintoniza PR nesse caso.
  // Com PR (--pr 1): brkga(..., truncate, geracaoAtivPR, ...). O PR e aplicado a
  // TODAS as elites a cada (geracaoAtivPR + 1) geracoes, com o truncate do irace.
  int    tamanhoPop = 100;
  double porcentagemElite = 0.2;
  double porcentagemMutante = 0.1;
  double chanceHerdar = 0.7;
  int    geracaoAtivPR = 1000;

  // --- Iterated Greedy (com PR tambem usa iterAtivRC e iteracoesRC) ---
  int    dIG = 4;
  double temperaturaIG = 0.005;

  // --- Path Relinking ---
  int    tamanhoElite = 6;
  double idMin = 0.3;
  double truncate = 1.0;

  // --- Funcao objetivo (fixos) ---
  int    penalidade1 = -1;
  int    penalidade2 = -1;
  double penalidade3 = -1;
  int    quantMin = 10;
  double alphaFO = 0.6;

  app.add_option("-i,--instancia", nomeInstancia, "Nome da instancia (ex: T1R2B)")->required();
  app.add_option("--seed", seed, "Semente aleatoria enviada pelo irace");
  app.add_option("--tempo_max", tempoMax, "Tempo maximo total em segundos");
  app.add_option("--metodo", metodo, "1=SA, 2=ILS, 3=Busca Tabu, 4=BRKGA");
  app.add_option("--pr", usaPR, "0=sem Path Relinking, 1=com Path Relinking");

  app.add_option("--samax", saMax, "SAmax");
  app.add_option("--alpha", alphaSA, "Taxa de resfriamento do SA");
  app.add_option("--tempfinal", tempFinal, "Temperatura final do SA");
  app.add_option("--beta", beta, "Fator de aquecimento (temperatura inicial calculada)");
  app.add_option("--gamma", gamma, "Taxa de aceitacao (temperatura inicial calculada)");

  app.add_option("--vezesmax", vezesMax, "ILS: vezes no mesmo nivel");
  app.add_option("--nivelmax", nivelMax, "ILS: nivel maximo de perturbacao");
  
  app.add_option("--tamanho_lista_tabu", tamanhoListaTabuDen,
            "Denominador do tamanho da lista tabu (|vetor solucao| / valor)");
  app.add_option("--chancePR", chancePR, "Busca Tabu com PR: chance de fazer um PR por passo");
  app.add_option("--iterAtivRC", iterAtivRC, "Busca Tabu com PR: número de passos antes de chamar PR");
  app.add_option("--iteracoesRC", iteracoesRC, "Busca Tabu com PR: número máximo de PR chamados");

  app.add_option("--tamanhoPop", tamanhoPop, "BRKGA: tamanho da populacao");
  app.add_option("--porcentagemElite", porcentagemElite, "BRKGA: fracao da populacao mantida como elite");
  app.add_option("--porcentagemMutante", porcentagemMutante, "BRKGA: fracao da populacao de mutantes");
  app.add_option("--chanceHerdar", chanceHerdar, "BRKGA: probabilidade de herdar a chave do pai elite");
  app.add_option("--geracaoAtivPR", geracaoAtivPR,
            "BRKGA com PR: o PR roda a cada (geracaoAtivPR + 1) geracoes (so com --pr 1)");


  app.add_option("--d", dIG, "IG: posicoes destruidas");
  app.add_option("--temperatura", temperaturaIG, "IG: temperatura constante");

  app.add_option("--tamanhoelite", tamanhoElite, "Path Relinking: tamanho do conjunto elite");
  app.add_option("--idmin", idMin, "Path Relinking: indice de diferenca minimo");
  app.add_option("--truncate", truncate, "Path Relinking: fracao do caminho percorrido");

  app.add_option("--penalidade1", penalidade1, "penalidade de excesso");
  app.add_option("--penalidade2", penalidade2, "penalidade de falta");
  app.add_option("--penalidade3", penalidade3, "penalidade de variacao do nivel");
  app.add_option("--quant_min", quantMin, "minutos minimos por movimento");

  CLI11_PARSE(app, argc, argv);

  const std::string arqTWLS = "Instancia/" + nomeInstancia + ".txt";
  const std::string arqConsumo = "Instancia/" + nomeInstancia + "CONSUMO.txt";

  Instancia inst = leInstancia(arqTWLS, arqConsumo);
  Solucao s(inst, quantMin, penalidade1, penalidade2, penalidade3, alphaFO);

  semente(seed);

  // Construtivo: Bang-Bang (fixo)
  solucaoBangBang(inst, s);
  const double foBangBang = s.getFAvaliacao();

  double foFinal = foBangBang;
  const int tamTabu = std::max(1, (int)(s.getVetorSolucao().size()) / std::max(1, tamanhoListaTabuDen));

  switch (metodo) {
    case 1: { // Simulated Annealing
      Cronometro cron; // o calculo de T0 conta no limite de tempo
      double tInicial = temperaturaInicial(inst, s, beta, gamma, saMax);
      tInicial = std::max(tInicial, tempFinal * 1.0001); // evita laco vazio

      const double restante = std::max(0.0, tempoMax - cron.segundosDecorridos());
      if (usaPR)
        foFinal = simulatedAnnealing_path_relinking(inst, s, alphaSA, saMax, restante,
                    tInicial, tempFinal, tamanhoElite, idMin, truncate);
      else
        foFinal = simulatedAnnealing(inst, s, alphaSA, saMax, restante, tInicial, tempFinal);
      break;
    }
    case 2: // ILS
      if (usaPR)
        foFinal = ils_path_relinking(inst, s, vezesMax, nivelMax, tempoMax,
                    tamanhoElite, idMin, truncate);
      else
        foFinal = ils(inst, s, vezesMax, nivelMax, tempoMax);
      break;
    case 3: // Busca Tabu
      if (usaPR)
        // foFinal = busca_tabu_path_relink(inst, s, tamTabu, tempoMax, tamanhoElite, idMin, truncate, chancePR);
        foFinal = busca_tabu_path_relink(inst, s, tamTabu, tempoMax, tamanhoElite, idMin, truncate, iterAtivRC, iteracoesRC);
      else
        foFinal = busca_tabu(inst, s, tamTabu, tempoMax);
      break;
    case 4: // BRKGA
      if (usaPR)
        foFinal = brkga(inst, s, tamanhoPop, porcentagemElite, porcentagemMutante,
                        chanceHerdar, truncate, geracaoAtivPR, tempoMax);
      else // sem PR = versao com nPR = 0
        foFinal = brkga(inst, s, tamanhoPop, porcentagemElite, porcentagemMutante,
                        chanceHerdar, 0.0, tempoMax);
      break;
    case 5: // Iterated Greedy
      if (usaPR)
        foFinal = iterated_greedy_pr(inst, s, dIG, temperaturaIG, tamanhoElite, idMin,
                    truncate, iterAtivRC, iteracoesRC, tempoMax);
      else
        foFinal = iterated_greedy(inst, s, dIG, temperaturaIG, tempoMax);
      break;
    default:
      break;
  }

  // UNICA saida em stdout: custo em notacao fixa
  std::cout << std::fixed << std::setprecision(6) << foFinal << std::endl;
  return 0;
}