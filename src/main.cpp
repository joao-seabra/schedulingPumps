#include <iostream>
#include <iomanip>
#include <string>
#include <vector>

#include "definicao_problema/instancia.h"
#include "definicao_problema/solucao.h"
#include "utilitarios/cronometro.h"
#include "utilitarios/util.h"
#include "utilitarios/aleatorio.h"
#include "interfaces/menu.h"

#include "construtivos/construcao.h"
#include "refinamento/descida.h"
#include "meta_heuristicas/multiStart.h"
#include "meta_heuristicas/simulatedAnnealing.h"
#include "meta_heuristicas/ils.h"
#include "meta_heuristicas/busca_tabu.h"
#include "meta_heuristicas/BRKGA.hpp"
#include "meta_heuristicas/iterated_greedy.hpp"


void imprimeSolucao(const Instancia &inst, Solucao &s);


int main(int argc, char const *argv[]){
  semente(1000);

  const double tempoMAX = 5; // tempo máximo para cada metaheurística em segundos

  const double penalidade1 = -1;
  const double penalidade2 = -1;
  const double penalidade3 = -1; // Colocar em 0 caso não importe o nível final do reservatório
  const double alpha = 0.6;

  const int quant_min = 10;
  
  std::string nomeArquivoTWLS("Instancia/T1R2B.txt");
  std::string nomeArquivoConsumo("Instancia/T1R2BCONSUMO.txt");

  if(argc > 2){
    nomeArquivoTWLS = argv[1];
    nomeArquivoConsumo = argv[2];
  } 

  Instancia inst = leInstancia(nomeArquivoTWLS, nomeArquivoConsumo);
  Solucao s(inst, quant_min, penalidade1, penalidade2, penalidade3, alpha);

  std::cout << "\nInstância:\n" << inst << std::endl;
  std::cout << "\nSolução:\n";
  imprimeSolucao(inst, s);

  Cronometro *cron = nullptr;
  int escolha = 0;
  do {
    escolha = menuPrincipal();
    if (escolha != 0 && escolha != 1) {
        std::cout << "\nLembre-se de gerar uma solucao " <<
                "inicial caso necessario (opcao 1)!\n";
        //continue;
    }

    switch (escolha) {
      case 1: { // Geração de uma solução inicial
        switch (menuSolucaoInicial()) {
          case 1: //Solução bang bang
          cron = new Cronometro();
          solucaoBangBang(inst, s);
          std::cout << "\nSolucao construida pelo método Bang-Bang:\n";
          break;
          case 2: //solução aleatoria
          cron = new Cronometro();
          solucaoAleatoria(inst, s);
          std::cout << "\nSolucao aleatória:\n";
          break;
        }

        if(cron != nullptr){
            std::cout << std ::fixed << std::setprecision(8)
                      << "Tempo de execução = " << cron->segundosDecorridos()
                      << "s\n";
          delete cron;
          cron = nullptr;
        }
        imprimeSolucao(inst, s);
        break;
      }

      case 2: { // Descida Randômica
          std::cout << "\nDescida Randômica:\n";
          cron = new Cronometro();
          randomDescent(inst, s, 0.7 * inst.nHoras * inst.nBombas);
          if(cron != nullptr){
            std::cout << std ::fixed << std::setprecision(8)
                      << "Tempo de execução = " << cron->segundosDecorridos()
                      << "s\n";
            delete cron;
            cron = nullptr;
          }
          imprimeSolucao(inst, s);
          break;
      }

      case 3: { // First improvement
          std::cout << "\nPrimeira melhora:\n";
          cron = new Cronometro();
          firstImprovement(inst, s);
          if(cron != nullptr){
            std::cout << std ::fixed << std::setprecision(8)
                      << "Tempo de execução = " << cron->segundosDecorridos()
                      << "s\n";;
            delete cron;
            cron = nullptr;
          }
          imprimeSolucao(inst, s);
          break;
      }

      case 4: { // multi-start
          // std::cout << "\nMulti-Start:\n";
          cron = new Cronometro();
          
          // multistart(inst, s, tempoMAX);
          // multistartS(inst, s, tempoMAX);
          // iterated_greedy(inst, s, 0.99, 4, 20, 0.0001, tempoMAX);
          // iterated_greedy(inst, s, 2, 2e-4, tempoMAX);
          int d = 2;
          double temperatura = 0.0024;
          int tamanhoElite = 18;
          double id_min = 0.06;
          double truncate = 0.53;
          int iterAtivaPR = 200;
          int iteracoesPR = 36;
          iterated_greedy_pr(inst, s, d, temperatura, tamanhoElite, id_min, truncate, iterAtivaPR, iteracoesPR, tempoMAX);
          if(cron != nullptr){
            std::cout << std ::fixed << std::setprecision(8)
                      << "Tempo de execução = " << cron->segundosDecorridos()
                      << "s\n";
            delete cron;
            cron = nullptr;
          }
          imprimeSolucao(inst, s);
          break;
      }

      case 5: { // Simulated Annealing
          std::cout << "\nSimulated Annealing:\n";

          int saMAX = 1000;
          double alphaSA = 0.99;
          double tempFinal = 1e-4;
          double beta = 1.19;
          double gamma = 0.05;
          double tempInicial = temperaturaInicial(inst, s, beta, gamma, saMAX);
          std::cout << std::fixed << std::setprecision(2) 
                    << "\nTemperatura Inicial: " << tempInicial << std::endl;

          switch (menuPathRelinking()) {
          case 1: //sem path relinking
          cron = new Cronometro();
          
          simulatedAnnealing(inst, s, alphaSA, saMAX, tempoMAX, tempInicial, tempFinal);

          

          std::cout << "\nSolucao do simulated annealing sem Path Relinking:\n";
          break;

          case 2: // com path relinking
          saMAX = 2210;
          alphaSA = 0.995;
          tempFinal = 1e-4;
          beta = 1.778;
          gamma = 0.101;
          tempInicial = temperaturaInicial(inst, s, beta, gamma, saMAX);
          
          
          int tamanhoElite = 31;
          double truncate = 0.72, idMin = 0.28;

          cron = new Cronometro();
          simulatedAnnealing_path_relinking(inst, s, alphaSA, saMAX, tempoMAX, 
            tempInicial, tempFinal, tamanhoElite, idMin, truncate);

          std::cout << "\nSolucao do simulated annealing com Path Relinking:\n";
          break;
        }

          if(cron != nullptr){
            std::cout << std ::fixed << std::setprecision(8)
                      << "Tempo de execução = " << cron->segundosDecorridos()
                      << "s\n";
            delete cron;
            cron = nullptr;
          }
          imprimeSolucao(inst, s);
          break;
      }

      case 6: { // ILS
        std::cout << "\nIterated local search:\n";

        int vezesMax = 4;
        int nivelMax = 18;
        

        switch (menuPathRelinking()) {
          case 1: //sem path relinking
          cron = new Cronometro();
          
          ils(inst, s, vezesMax, nivelMax, tempoMAX);

          
          std::cout << "\nSolucao do ILS sem Path Relinking:\n";
          break;

          case 2: // com path relinking
          cron = new Cronometro();

          int tamanhoElite = 6;
          double truncate = 1.0, idMin = 0.3;
          ils_path_relinking(inst, s, vezesMax, nivelMax, tempoMAX, tamanhoElite, idMin, truncate);

          std::cout << "\nSolucao do ILS com Path Relinking:\n";
          break;
        }

        if(cron != nullptr){
          std::cout << std ::fixed << std::setprecision(8)
                    << "Tempo de execução = " << cron->segundosDecorridos()
                    << "s\n";
          delete cron;
          cron = nullptr;
        }
        imprimeSolucao(inst, s);
        break;
      }

      case 7: { // busca tabu 
        std::cout << "\nBusca Tabu:\n";

        int tamanho_lista_tabu = (int) (s.getVetorSolucao().size() * 1.5);
        
        switch (menuPathRelinking()) {
          case 1: //sem path relinking
          cron = new Cronometro();
          
          busca_tabu(inst, s, tamanho_lista_tabu, tempoMAX);
          

          std::cout << "\nSolucao da Busca Tabu sem Path Relinking:\n";
          break;

          case 2: // com path relinking
          
          int iterAtivRC = 100;
          int iteracoesRC = 4;
          int tamanhoElite = 5;
          double truncate = 0.55, idMin = 0.14, chancePR = 0.7;
          
          cron = new Cronometro();
          /*
          busca_tabu_path_relink(inst, s, tamanho_lista_tabu, tempoMAX, tamanhoElite,
                                 idMin, truncate, chancePR);*/
          busca_tabu_path_relink(inst, s, tamanho_lista_tabu, tempoMAX, tamanhoElite, idMin, 
            truncate, iterAtivRC, iteracoesRC);

          std::cout << "\nSolucao da Busca Tabu com Path Relinking:\n";
          break;
        }

        if(cron != nullptr){
          std::cout << std ::fixed << std::setprecision(8)
                    << "Tempo de execução = " << cron->segundosDecorridos()
                    << "s\n";
          delete cron;
          cron = nullptr;
        }
        imprimeSolucao(inst, s);
        break;
      }

      case 8: { // BRKGA
        std::cout << "\nBRKGA:\n";
        cron = new Cronometro();
        int tamanhoPop = 2310;
        double porcentagemElite = 0.24;
        double porcentagemMutante = 0.17;
        double chanceHerdar = 0.748;
        double nPR = 0.5;
        
        brkga(inst, s, tamanhoPop, porcentagemElite, porcentagemMutante, chanceHerdar, 0.74, 1000, tempoMAX);

        std::cout << "\nSolucao do BRKGA:\n";


        if(cron != nullptr){
          std::cout << std ::fixed << std::setprecision(8)
                    << "Tempo de execução = " << cron->segundosDecorridos()
                    << "s\n";
          delete cron;
          cron = nullptr;
        }
        imprimeSolucao(inst, s);
        break;
      }

      case 9: { // Imprimir solução atual;
        std::cout << "\nSolucao atual:\n";
        imprimeSolucao(inst, s);
        break;
      }

      case 10: { // Imprimir informações da Instância
        std::cout << "\nInstância:\n" << inst << std::endl;
        break;
      }

      case 11: {
        validaEImprimeSolucao(inst, s);
        break;
      }

      default:
          break;
    }
  } while (escolha != 0);



  return 0;
}

void imprimeSolucao(const Instancia &inst, Solucao &s){
  double falta, excedente, variacaoNivel;
  s.calculaNivel(excedente, falta, variacaoNivel);
  std::cout << std::fixed << std::setprecision(3);
  std::cout << s << std::endl;
  std::cout << "\nCusto de energia elétrica de s:" << s.getCustoEnergia() << std::endl;
  std::cout << "\nPeso do Custo de energia elétrica de s:" << s.getAlpha() << std::endl;
  std::cout << "\nPeso do Custo de manutenção de s:" << s.getBeta() << std::endl;
  std::cout << "\nExcedente de s:" << excedente << std::endl;
  std::cout << "\nPenalidade por excedente de s:" << s.getPenalidade1() << std::endl;
  std::cout << "\nFalta de s:" << falta << std::endl;
  std::cout << "\nPenalidade por falta de s:" << s.getPenalidade2() << std::endl;
  std::cout << "\nVariacao em relação ao volume inicial:" << variacaoNivel << std::endl;
  std::cout << "\nPenalidade por variação de volume:" << s.getPenalidade3() << std::endl;

  if (validaSolucao(inst, s)) std::cout << "\nSolução válida\n";
  else std::cout << "\nSolução Inválida\n";

}