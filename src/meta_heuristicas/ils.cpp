#include "ils.h"


#include "../definicao_problema/instancia.h"
#include "../definicao_problema/solucao.h"
#include "../refinamento/descida.h"
#include "../utilitarios/aleatorio.h"
#include "../utilitarios/cronometro.h"
#include "path_relink.hpp"

void selecionaVizinho(Solucao &s);

Solucao perturbacao(Instancia &inst, Solucao &s, int nivel){
  Solucao solucaoPerturbada = s;
  int nModificacoes = nivel + 1;
  int cont = 0;
  while (cont < nModificacoes){
    selecionaVizinho(solucaoPerturbada);
    cont++;
  }


  return solucaoPerturbada;
}

void selecionaVizinho(Solucao &s){
  int pos = inteiroAleatorio(1, s.getVetorSolucao().size());
  pos = pos - 1; //evitar overflow do .size() tava dando segmentation fault
  int sinalMultiplicador;
  if(s.getVetorSolucao().at(pos) == 0){ //evita movimentos que não alteram a solução
    sinalMultiplicador = 1;
  }
  else if(s.getVetorSolucao().at(pos) == 60){
    sinalMultiplicador = -1;
  }
  else{
    sinalMultiplicador = inteiroAleatorio(0, 1);
    sinalMultiplicador = (!sinalMultiplicador) ? -1 : 1;
  }


  s.movimento(pos, sinalMultiplicador);
}

double ils(Instancia &inst, Solucao &s, int vezesMax, int nivelMax, double tempoMax){

  Cronometro cron;
  int nivel = 1, contNivel = 1;

  firstImprovement(inst, s);
  Solucao sLinha = s;
  
  while(cron.segundosDecorridos() < tempoMax){
    sLinha = perturbacao(inst, s, nivel);
    firstImprovement(inst, sLinha);

    if(sLinha.getFAvaliacao() < s.getFAvaliacao() - 1e-9){
      s = sLinha;
      nivel = 1;
      contNivel = 1;
    }

    else if(++contNivel > vezesMax) {
      nivel++;
      if(nivel > nivelMax)
        nivel = 1;
      contNivel = 1;
    }
  }

  return s.funcaoAvaliacao();
}

double ils_path_relinking(Instancia &inst, Solucao &s, int vezesMax, int nivelMax, 
          double tempoMax, int tamanhoElite, double idMin, double truncate)
{
    Cronometro cron;
  int nivel = 1, contNivel = 1;

  firstImprovement(inst, s);
  Solucao sLinha = s;

  ElitePathRelink elites(tamanhoElite, idMin);
  elites.inserirElite(s);

  while(cron.segundosDecorridos() < tempoMax){
    sLinha = perturbacao(inst, s, nivel);
    firstImprovement(inst, sLinha);

    elites.inserirElite(sLinha);

    if(sLinha.getFAvaliacao() < s.getFAvaliacao() - 1e-9){
      int membroElite = (elites.getNumElementos() > 1) ? 
      inteiroAleatorio(1, elites.getNumElementos() - 1) : 0; 
      // garante não acertar sLinha (por ser a melhor solução conhecida)
      Solucao s2 = elites.listaElite.at(membroElite);
      truncate_path_relink(sLinha, s2, truncate, cron, tempoMax);
      elites.inserirElite(sLinha);
      s = sLinha;
      nivel = 1;
      contNivel = 1;
    }

    else if(++contNivel > vezesMax) {
      nivel++;
      if(nivel > nivelMax)
        nivel = 1;
      contNivel = 1;
    }
  }

  return s.funcaoAvaliacao();
}
