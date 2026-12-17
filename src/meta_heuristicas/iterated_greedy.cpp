#include "iterated_greedy.hpp"

#include <cmath>

#include "../definicao_problema/instancia.h"
#include "../definicao_problema/solucao.h"
#include "../utilitarios/aleatorio.h"
#include "../utilitarios/cronometro.h"
#include "../refinamento/descida.h"

#include "path_relink.hpp"

void destroi(Solucao &s, size_t &R, int d);
void reconstroi(Solucao &s, size_t R, const Cronometro &cron, double tempoMax);

double iterated_greedy(Instancia &inst, Solucao &s, double alpha, int d, double temperaturaInicial, 
              double tempFinal, double tempoMax)
{

  size_t tam = s.getVetorSolucao().size();
  
  if(d > static_cast<int>(tam) || d <= 0){
    return s.getFAvaliacao();
  }
  
  firstImprovement(inst, s);
  
  Cronometro cron;
  while(cron.segundosDecorridos() < tempoMax){
    Solucao sEstrela = s;
    double temp = temperaturaInicial;
    while(temp > tempFinal && cron.segundosDecorridos() < tempoMax){
      Solucao sLinha = s;
      size_t R = 0;
      destroi(sLinha, R, d);

      reconstroi(sLinha, R, cron, tempoMax);

      firstImprovement(inst, sLinha);
      if(sLinha.getFAvaliacao() < s.getFAvaliacao() - 1e-9){
        s = sLinha;
        if(s.getFAvaliacao() < sEstrela.getFAvaliacao() - 1e-9){
          sEstrela = s;
        }
      }
      else{
        double delta = sLinha.getFAvaliacao() - s.getFAvaliacao();

        double sorteio = realAleatorio(0, 1);
        double chanceAceitacao = std::exp(-delta/temp);
        if(sorteio < chanceAceitacao){
          s = sLinha;
        }
      }

      temp *= alpha;
    }
    
    s = sEstrela;
  }

  return s.funcaoAvaliacao();

}

double iterated_greedy(Instancia &inst, Solucao &s, int d, double temperatura, double tempoMax)
{

  size_t tam = s.getVetorSolucao().size();
  
  if(d > static_cast<int>(tam) || d <= 0){
    return s.getFAvaliacao();
  }
  
  firstImprovement(inst, s);
  
  Cronometro cron;
  while(cron.segundosDecorridos() < tempoMax){
    Solucao sEstrela = s;
    while(cron.segundosDecorridos() < tempoMax){
      Solucao sLinha = s;
      size_t R = 0;
      destroi(sLinha, R, d);

      reconstroi(sLinha, R, cron, tempoMax);

      firstImprovement(inst, sLinha);
      if(sLinha.getFAvaliacao() < s.getFAvaliacao() - 1e-9){
        s = sLinha;
        if(s.getFAvaliacao() < sEstrela.getFAvaliacao() - 1e-9){
          sEstrela = s;
        }
      }
      else{
        double delta = sLinha.getFAvaliacao() - s.getFAvaliacao();

        double sorteio = realAleatorio(0, 1);
        double chanceAceitacao = std::exp(-delta/temperatura);
        if(sorteio < chanceAceitacao){
          s = sLinha;
        }
      }
    }
    
    s = sEstrela;
  }

  return s.funcaoAvaliacao();

}

double iterated_greedy_pr(Instancia &inst, Solucao &s, int d, double temperatura, 
  int tamanhoElite, double id_min, double truncate, int iterAtivaPR, int iteracoesPR, double tempoMax)
{
  size_t tam = s.getVetorSolucao().size();
  
  if(d > static_cast<int>(tam) || d <= 0){
    return s.getFAvaliacao();
  }
  
  firstImprovement(inst, s);

  ElitePathRelink elites(tamanhoElite, id_min);
  
  Cronometro cron;
  int iter = 0, iterSemMelhora = 0;
  Solucao sEstrela = s;
  while(cron.segundosDecorridos() < tempoMax){
    iter++;
    Solucao sLinha = s;
    size_t R = 0;
    destroi(sLinha, R, d);

    reconstroi(sLinha, R, cron, tempoMax);

    firstImprovement(inst, sLinha);

    elites.inserirElite(sLinha);

    if(sLinha.getFAvaliacao() < s.getFAvaliacao() - 1e-9){
      s = sLinha;
      if(s.getFAvaliacao() < sEstrela.getFAvaliacao() - 1e-9){
        sEstrela = s;
        iterSemMelhora = 0;
      }
    }
    else{
      iterSemMelhora++;
      double delta = sLinha.getFAvaliacao() - s.getFAvaliacao();

      double sorteio = realAleatorio(0, 1);
      double chanceAceitacao = std::exp(-delta/temperatura);
      if(sorteio < chanceAceitacao){
        s = sLinha;
      }
    }

    if(iter >= iterAtivaPR && iterSemMelhora % iterAtivaPR < iteracoesPR){
      Solucao s1 = s; // copia para não alterar a busca tabu (Diferente do pseudocódigo base)
      Solucao s2 = s;
      size_t tentativas = 0;
      do{
        s2 = elites.listaElite.at(inteiroAleatorio(0, elites.getNumElementos() - 1));
        tentativas++;
      }while(s2 == s && tentativas < elites.getNumElementos());

      double foPathRelinking;
      if(s1.getFAvaliacao() - 1e-9 > s2.getFAvaliacao()){
        foPathRelinking = truncate_path_relink(s2, s1, truncate, cron, tempoMax);
        elites.inserirElite(s2);
        if(sEstrela.getFAvaliacao() - 1e-9 > foPathRelinking){
          sEstrela = s2; 
          iterSemMelhora = 0;
        }
      }
      else{
        foPathRelinking = truncate_path_relink(s1, s2, truncate, cron, tempoMax);
        elites.inserirElite(s1);
        if(sEstrela.getFAvaliacao() - 1e-9 > foPathRelinking){
            sEstrela = s1; 
            iterSemMelhora = 0;
        }
      }
    }
  }
  
  s = sEstrela;
  

  return s.funcaoAvaliacao();
}


void destroi(Solucao &s, size_t &R, int d){
  R = 0;
  int tam = static_cast<int>(s.getVetorSolucao().size());
  std::vector<int> posicoesDestruidas;
  for(int i = 0; i < tam; i++){
    if(s.getVetorSolucao().at(i) != 0){
      posicoesDestruidas.push_back(i);
    }
  }
  embaralhaVetor(posicoesDestruidas);
  for(int i = 0; i < d && i < static_cast<int>(posicoesDestruidas.size()); i++){
    R += s.getVetorSolucao().at(posicoesDestruidas.at(i)) / s.getQUANT_MIN();
    s.movimento(posicoesDestruidas.at(i), -60);
  }

}

void reconstroi(Solucao &s, size_t R, const Cronometro &cron, double tempoMax)
{
  while(cron.segundosDecorridos() < tempoMax && R > 0){
    int melhorPos = -1, melhorMultiplicador = 0;
    double melhorDelta = -1e-9, delta;
    for(size_t i = 0; i < s.getVetorSolucao().size(); i++){
      int livre = (60 - s.getVetorSolucao().at(i)) /  s.getQUANT_MIN();
      for(int j = 1; j <= livre && j <= R; j++){
        delta = s.calculaDeltaMovimento(i, j);
        if(delta < melhorDelta){
          melhorDelta = delta;
          melhorMultiplicador = j;
          melhorPos = i;
        }
      }
    }
    if(melhorPos < 0)
      return;
    s.movimento(melhorPos, melhorMultiplicador);
    R -= melhorMultiplicador;
  }
}

