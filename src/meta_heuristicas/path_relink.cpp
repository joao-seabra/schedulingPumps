#include "path_relink.hpp"

#include "../definicao_problema/instancia.h"
#include "../definicao_problema/solucao.h"
#include "../refinamento/descida.h"
#include "../utilitarios/aleatorio.h"
#include "../utilitarios/cronometro.h"

#include <vector>

bool ajustaPos(Solucao &sAtual, unsigned short valorAlvo, size_t pos);
double buscaLocalPathRelink(Instancia &inst, Solucao &s, const std::vector<bool> posProibidas);

double indiceDiferenca(Instancia &inst, Solucao &s1, Solucao &s2){
  size_t tam = s1.getVetorSolucao().size();
  size_t totalPossibilidades = tam * 60;
  double somaDist = 0;
  for(size_t i = 0; i < tam; i++){
    int dist = std::abs(s1.getVetorSolucao().at(i) - s2.getVetorSolucao().at(i));
    somaDist += dist;
  }

  return somaDist / totalPossibilidades;
}

double path_relink(Instancia &inst, Solucao &sAtual, const Solucao &sGuia){
  size_t tam = sGuia.getVetorSolucao().size();
  if(tam != sAtual.getVetorSolucao().size()){
    return sAtual.getFAvaliacao();
  }
  
  std::vector<bool> vetorProibicaoAtual(tam);
  vetorProibicaoAtual.assign(tam, false);
  
  std::vector<bool> vetorProibicaoMelhor(vetorProibicaoAtual);
  
  Solucao sEstrela = sAtual;
  Solucao sMelhorIter = sAtual;
  Solucao sLinha = sAtual;
  
  
  for(size_t i = 0; i < tam; i++){
    sMelhorIter.zerarVetorSolucao();
    for(size_t j = i; j < tam; j++){
      if(!vetorProibicaoAtual.at(j)){
        unsigned short valorGuia = sGuia.getVetorSolucao().at(j);
        unsigned short valorAntigo = sAtual.getVetorSolucao().at(j);
        ajustaPos(sAtual, valorGuia, j);
        vetorProibicaoAtual.at(j) = true;
        sLinha = sAtual;
        buscaLocalPathRelink(inst, sLinha, vetorProibicaoAtual);

        if(sLinha.getFAvaliacao() < sMelhorIter.getFAvaliacao() - 1e-9){
          sMelhorIter = sLinha;
          vetorProibicaoMelhor = vetorProibicaoAtual;
        }

        ajustaPos(sAtual, valorAntigo, j);
        vetorProibicaoAtual.at(j) = false;
      }
    }
    sAtual = sMelhorIter;
    vetorProibicaoAtual = vetorProibicaoMelhor;

    if(sMelhorIter.getFAvaliacao() < sEstrela.getFAvaliacao() - 1e-9){
      sEstrela = sMelhorIter;
    }
  }

  sAtual = sEstrela;
  return sAtual.funcaoAvaliacao();
}

bool ajustaPos(Solucao &sAtual, unsigned short valorAlvo, size_t pos){
  unsigned short valorAtual = sAtual.getVetorSolucao().at(pos);

  if(valorAtual != valorAlvo){
    int movimento = valorAlvo - valorAtual;
    sAtual.movimento(static_cast<int>(pos), movimento / sAtual.getQUANT_MIN());
    return true;
  }

  
  return false;
}

double vizinhoPathRelink(Instancia &inst, Solucao &s, const std::vector<bool> posProibidas, int &melhorI, int &melhorMultiplicador){
  int n = s.getVetorSolucao().size();
  melhorI = 0;
  melhorMultiplicador = 0;
  double delta = 0;
  bool melhorou = false;

  std::vector<int> ordem(n);
  std::iota(ordem.begin(), ordem.end(), 0);
  embaralhaVetor(ordem);

  int multiplicador = 1;
  for(int i = 0; i < n && !melhorou; i++){
    if(!posProibidas.at(i)){
      for(int j = 0; j < 2 && !melhorou; j++){
        multiplicador *= -1;
        delta = s.calculaDeltaMovimento(ordem[i], multiplicador);
        if(delta < -1e-9){
          melhorou = true;
          melhorI = ordem[i];
          melhorMultiplicador = multiplicador;
        }
      }
    }
  }

  return delta;

}

double buscaLocalPathRelink(Instancia &inst, Solucao &s, const std::vector<bool> posProibidas){
  double deltaVizinho = 0;
  int melhorI = 0, melhorMultiplicador = 0;
  bool melhorou = false;

  do{
    melhorou = false;

    deltaVizinho = vizinhoPathRelink(inst, s, posProibidas, melhorI, melhorMultiplicador);
    if(deltaVizinho < -1e-9){
      s.movimento(melhorI, melhorMultiplicador);
      melhorou = true;
    }

  }while(melhorou);
  
  return s.funcaoAvaliacao();
}
