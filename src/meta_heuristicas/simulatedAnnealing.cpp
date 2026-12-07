#include "simulatedAnnealing.h"

#include <cmath>

#include "../definicao_problema/instancia.h"
#include "../definicao_problema/solucao.h"
#include "../utilitarios/aleatorio.h"
#include "../utilitarios/cronometro.h"
#include "path_relink.hpp"

double vizinhoSimulatedAnnealing(Instancia &inst, Solucao &s, int &i, int &multiplicador);


double vizinhoSimulatedAnnealing(Instancia &inst, Solucao &s, int &i, int &multiplicador){
  i = inteiroAleatorio(0, s.getVetorSolucao().size() - 1);
  int sinalMultiplicador = inteiroAleatorio(0, 1);
  multiplicador = !sinalMultiplicador ? -1 : 1;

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

      bool elite = elites.inserirElite(s);
      if(!elite){
        Solucao s1 = s;
        Solucao s2 = elites.listaElite.at(inteiroAleatorio(0, elites.getNumElementos() - 1));
          if(s1.getFAvaliacao() - 1e-9 > s2.getFAvaliacao()){
              double fo2 = truncate_path_relink(s2, s1, truncate, cron, tempoMax);
              elites.inserirElite(s2);
              if(sEstrela.getFAvaliacao() - 1e-9 > fo2){
                sEstrela = s2; 
              }
          }
          else{
            truncate_path_relink(s1, s2, truncate, cron, tempoMax);
            elites.inserirElite(s1);
            if(s1.getFAvaliacao() < sEstrela.getFAvaliacao() - 1e-9){
              sEstrela = s1;
            }
          }
      }
  
      temperatura *= alpha;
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

