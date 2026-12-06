#include "path_relink.hpp"

#include "../definicao_problema/instancia.h"
#include "../definicao_problema/solucao.h"
#include "../utilitarios/aleatorio.h"

#include <algorithm>
#include <numeric>
#include <cstdlib>


bool ElitePathRelink::inserirElite(Solucao &s){
  if(this->getNumElementos() == 0){
    listaElite.push_back(s);
    return true;
  }
  bool entra = false;
  if(listaElite.front().getFAvaliacao() - 1e-9 > s.getFAvaliacao()) entra = true;


  else if((this->getNumElementos() < tam_max) || listaElite.back().getFAvaliacao() - 1e-9 > s.getFAvaliacao()){
    double ID;
    entra = true;
    for(const Solucao &s2 : listaElite){
      ID = indiceDiferenca(s, s2);
      if(ID < ID_min){
        entra = false;
        break;
      }
    }
  }

  if(entra){
    if(this->getNumElementos() >= tam_max){
      listaElite.pop_back();
    }
    listaElite.push_back(s);
    
    std::sort(listaElite.begin(), listaElite.end(), [](Solucao &s1, Solucao &s2){
      return s1.getFAvaliacao() < s2.getFAvaliacao() - 1e-9;
    });
  }

  return entra;
}

bool ajustaPos(Solucao &sAtual, unsigned short valorAlvo, size_t pos);
double buscaLocalPathRelink(Solucao &s, const std::vector<bool> &posProibidas);

double indiceDiferenca(const Solucao &s1, const Solucao &s2){
  size_t tam = s1.getVetorSolucao().size();
  size_t totalPossibilidades = tam * 60;
  double somaDist = 0;
  for(size_t i = 0; i < tam; i++){
    int dist = std::abs(s1.getVetorSolucao().at(i) - s2.getVetorSolucao().at(i));
    somaDist += dist;
  }

  return somaDist / totalPossibilidades;
}

double truncate_path_relink(Solucao &sAtual, const Solucao &sGuia, double truncate){
  size_t tam1 = sGuia.getVetorSolucao().size() * truncate;
  size_t tam2 = sGuia.getVetorSolucao().size();
  if(tam2 != sAtual.getVetorSolucao().size()){
    return sAtual.getFAvaliacao();
  }
  
  std::vector<bool> vetorProibicaoAtual(tam2);
  for(size_t i = 0; i < tam2; i++){
    if(sAtual.getVetorSolucao().at(i) == sGuia.getVetorSolucao().at(i)){
      vetorProibicaoAtual.at(i) = true; // se já forem iguais evita testes naquela posição
    }
    else{
      vetorProibicaoAtual.at(i) = false;
    }
  }
  
  std::vector<bool> vetorProibicaoMelhor(vetorProibicaoAtual);
  
  Solucao sEstrela = sAtual;
  Solucao sMelhorIter = sAtual;
  double FoMelhorIter = std::numeric_limits<double>::infinity();
  Solucao sLinha = sAtual;
  
  
  for(size_t i = 0; i < tam1; i++){
    double encontrouMelhorIter = false;
    FoMelhorIter = std::numeric_limits<double>::infinity();
    for(size_t j = 0; j < tam2; j++){
      if(!vetorProibicaoAtual.at(j)){
        unsigned short valorGuia = sGuia.getVetorSolucao().at(j);
        unsigned short valorAntigo = sAtual.getVetorSolucao().at(j);
        ajustaPos(sAtual, valorGuia, j);
        vetorProibicaoAtual.at(j) = true;
        sLinha = sAtual;
        buscaLocalPathRelink(sLinha, vetorProibicaoAtual);

        if(sLinha.getFAvaliacao() + 1e-9 < FoMelhorIter){
          sMelhorIter = sLinha;
          FoMelhorIter = sLinha.getFAvaliacao();
          encontrouMelhorIter = true;
          vetorProibicaoMelhor = vetorProibicaoAtual;
        }

        ajustaPos(sAtual, valorAntigo, j);
        vetorProibicaoAtual.at(j) = false;
      }
    }
    if(encontrouMelhorIter){
      sAtual = sMelhorIter;
      vetorProibicaoAtual = vetorProibicaoMelhor;
      
      if(sMelhorIter.getFAvaliacao() < sEstrela.getFAvaliacao() - 1e-9){
        sEstrela = sMelhorIter;
      }
    }
  }

  sAtual = sEstrela;
  return sAtual.funcaoAvaliacao();
}

double reverse_path_relink(Solucao &s1, Solucao &s2){
  if(s1.getFAvaliacao() - 1e-9 > s2.getFAvaliacao()){
    return  truncate_path_relink(s2, s1, 1.0);
  }
     
  return truncate_path_relink(s1, s2, 1.0);
}

double forward_path_relink(Solucao &s1, Solucao &s2){
  if(s1.getFAvaliacao() < s2.getFAvaliacao() - 1e-9){
    return  truncate_path_relink(s2, s1, 1.0);
  }
     
  return truncate_path_relink(s1, s2, 1.0);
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

double vizinhoPathRelink(Solucao &s, const std::vector<bool> posProibidas, int &melhorI, int &melhorMultiplicador){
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
    if(!posProibidas.at(ordem[i])){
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

double buscaLocalPathRelink(Solucao &s, const std::vector<bool> &posProibidas){
  double deltaVizinho = 0;
  int melhorI = 0, melhorMultiplicador = 0;
  bool melhorou = false;

  do{
    melhorou = false;

    deltaVizinho = vizinhoPathRelink(s, posProibidas, melhorI, melhorMultiplicador);
    if(deltaVizinho < -1e-9){
      s.movimento(melhorI, melhorMultiplicador);
      melhorou = true;
    }

  }while(melhorou);
  
  return s.funcaoAvaliacao();
}
