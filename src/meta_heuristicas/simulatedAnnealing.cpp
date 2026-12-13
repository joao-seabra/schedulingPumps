#include "simulatedAnnealing.h"

#include <cmath>

#include "../definicao_problema/instancia.h"
#include "../definicao_problema/solucao.h"
#include "../utilitarios/aleatorio.h"
#include "../utilitarios/cronometro.h"
#include "../refinamento/descida.h"
#include "path_relink.hpp"

double vizinhoSimulatedAnnealing(Instancia &inst, Solucao &s, int &i, int &multiplicador);


double vizinhoSimulatedAnnealing(Instancia &inst, Solucao &s, int &i, int &multiplicador){
  i = inteiroAleatorio(1, s.getVetorSolucao().size());
  i = i - 1; //evitar overflow do .size() tava dando segmentation fault
  int sinalMultiplicador;
  if(s.getVetorSolucao().at(i) == 0){ //evita movimentos que não alteram a solução
    sinalMultiplicador = 1;
  }
  else if(s.getVetorSolucao().at(i) == 60){
    sinalMultiplicador = -1;
  }
  else{
    sinalMultiplicador = inteiroAleatorio(0, 1);
    sinalMultiplicador = (!sinalMultiplicador) ? -1 : 1;
  }

  multiplicador = sinalMultiplicador;

  double foVizinho = s.calculaDeltaMovimento(i, multiplicador) + s.getFAvaliacao();

  return foVizinho;

}

double temperaturaInicial(Instancia &inst, Solucao &s, double beta, double gamma, int saMAX){
  double fo = s.getFAvaliacao();

  int aceitos = 0, i, multiplicador;
  
  double temperaturaInicial = 0.1;
  double foVizinho, delta, chanceAceitacao;
  
  bool continua = true;
  while(continua){
    aceitos = 0;

    for(int iter = 0; iter < saMAX; iter++){
      foVizinho = vizinhoSimulatedAnnealing(inst, s, i, multiplicador);
      delta = foVizinho - fo;

      if(delta < 0){
        aceitos++;
      }
      else{
        chanceAceitacao = std::exp(-delta/temperaturaInicial);
        if(realAleatorio(0.0, 1) < chanceAceitacao){
          aceitos++;
        }
      }
    }

    if(aceitos < gamma * saMAX)  temperaturaInicial *= beta;
    
    else  continua = false;

  }

  return temperaturaInicial;

}

double simulatedAnnealing(Instancia &inst, Solucao &s, double alpha, int saMAX, double tempoMax,
                          double tempInicial, double tempFinal)
{
  Cronometro cron;
  while(cron.segundosDecorridos() <= tempoMax){
    Solucao sEstrela = s;
    
    double temperatura = tempInicial;
  
    double chanceAceitacao, aceitacao, delta;
    double foVizinho = s.getFAvaliacao();
  
    int i, multiplicador;
    while(temperatura > tempFinal && cron.segundosDecorridos() < tempoMax){
      for(int iter = 0; iter < saMAX && cron.segundosDecorridos() < tempoMax; iter++){
        foVizinho = vizinhoSimulatedAnnealing(inst, s, i, multiplicador);
  
        if(foVizinho < s.getFAvaliacao()){
          s.movimento(i, multiplicador);
          if(s.getFAvaliacao() < sEstrela.getFAvaliacao()){
            sEstrela = s;
          }
        }
        else{
          delta = foVizinho - s.getFAvaliacao();
          
          aceitacao = realAleatorio(0.0, 1);
          chanceAceitacao = std::exp(-delta/temperatura);
  
          if(aceitacao < chanceAceitacao){
            s.movimento(i, multiplicador);
          }
        }
      }
  
      temperatura *= alpha;
    }
                            
    s = sEstrela;

  }

  return s.funcaoAvaliacao();

}

double simulatedAnnealing_path_relinking(Instancia &inst, Solucao &s, double alpha, int saMAX, 
        double tempoMax, double tempInicial, double tempFinal,
        int tamanhoElite, double idMin, double truncate)
{
  Cronometro cron;
  ElitePathRelink elites(tamanhoElite, idMin);

  int nTemp = 1; // prevê quantas vezes a temperatura inicial vai ser decrementada por alpha
  if(tempInicial > tempFinal && alpha > 0.0 && alpha < 1.0){
    nTemp = static_cast<int>(std::ceil(std::log(tempFinal / tempInicial) / std::log(alpha)));
  }

  while(cron.segundosDecorridos() <= tempoMax){
    Solucao sEstrela = s;
    
    double temperatura = tempInicial;
    int contTemp = 0; // conta quantos níveis de temperatura passou
  
    double chanceAceitacao, aceitacao, delta;
    double foVizinho = s.getFAvaliacao();
  
    int i, multiplicador;
    while(temperatura > tempFinal && cron.segundosDecorridos() < tempoMax){
      for(int iter = 0; iter < saMAX && cron.segundosDecorridos() < tempoMax; iter++){
        foVizinho = vizinhoSimulatedAnnealing(inst, s, i, multiplicador);
  
        if(foVizinho < s.getFAvaliacao()){
          s.movimento(i, multiplicador);
          if(s.getFAvaliacao() < sEstrela.getFAvaliacao() - 1e-9){
            sEstrela = s;

          }            
        }
        else{
          delta = foVizinho - s.getFAvaliacao();
          
          aceitacao = realAleatorio(0.0, 1);
          chanceAceitacao = std::exp(-delta/temperatura);
          
          if(aceitacao < chanceAceitacao){
            s.movimento(i, multiplicador);
          }
        }
      }
      
      if(contTemp >= nTemp / 2){
        // Começa a guardar elites somente em temperaturas mais baixas
        Solucao sLinha = s;
        firstImprovement(inst, sLinha);
        if(sLinha.getFAvaliacao() < sEstrela.getFAvaliacao() - 1e-9){
          sEstrela = sLinha;
        }
        elites.inserirElite(sLinha);
      }

      temperatura *= alpha;
      contTemp++;
    }
                            
    s = sEstrela;
    const std::vector<Solucao> copiaElite = elites.listaElite;
    for(const Solucao &sElite : copiaElite){
      truncate_path_relink(s, sElite, truncate, cron, tempoMax);
      elites.inserirElite(s);
      if(s.getFAvaliacao() < sEstrela.getFAvaliacao() - 1e-9) {
        sEstrela = s;
      }
    }
    s = sEstrela;
    
  }

  return s.funcaoAvaliacao();

}

