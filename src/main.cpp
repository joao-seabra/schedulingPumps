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


void imprimeSolucao(const Instancia &inst, Solucao &s);


int main(int argc, char const *argv[]){
  semente(1000);

  const double tempoMAX = 5; //tempo máximo para cada metaheurística em segundos

  const double penalidade1 = -1;
  const double penalidade2 = -1;
  const double penalidade3 = -1;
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
          std::cout << "\nMulti-Start:\n";
          cron = new Cronometro();
          
          multistart(inst, s, tempoMAX);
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
          cron = new Cronometro();

          int saMAX = 900;
          double tempInicial = temperaturaInicial(inst, s, 1.19, 0.957, saMAX);
          std::cout << std::fixed << std::setprecision(2) 
                    << "\nTemperatura Inicial: " << tempInicial << std::endl;
          simulatedAnnealing(inst, s, 0.996, saMAX, tempoMAX, tempInicial, 1e-4);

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
        cron = new Cronometro();

        ils(inst, s, 4, 18, tempoMAX);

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
        cron = new Cronometro();

        int tamanho_lista_tabu = (int) (s.getVetorSolucao().size()) / 3;
        busca_tabu(inst, s, tamanho_lista_tabu, tempoMAX);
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

      case 8: { // Imprimir solução atual;
        std::cout << "\nSolucao atual:\n";
        imprimeSolucao(inst, s);
        break;
      }

      case 9: { // Imprimir informações da Instância
        std::cout << "\nInstância:\n" << inst << std::endl;
        break;
      }

      case 10: {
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
