#include "BRKGA.hpp"

#include "../definicao_problema/instancia.h"
#include "../definicao_problema/solucao.h"
#include "../refinamento/descida.h"
#include "../utilitarios/aleatorio.h"
#include "../utilitarios/cronometro.h"
#include "path_relink.hpp"

#include <cmath>
#include <vector>
#include <functional>
#include <algorithm>

typedef std::pair<Solucao, std::vector<double>> Individuo;
typedef std::vector<Individuo> Populacao;

void geraChavesAleatorias(std::vector<double> &result, size_t n);
Solucao decoder(const Solucao &s, std::vector<double> &r);
Individuo Combinar(Individuo &elite, Individuo &comum, double chanceDeHerdarElite);


double brkga(Instancia &inst, Solucao &s, int tamanhoPopulacao, double tamanhoElite, 
  double tamanhoMutante, double chanceDeHerdarElite, double nPR, double tempoMax)
{
  Cronometro cron;
  size_t tamanhoVetorS = s.getVetorSolucao().size();
  Populacao pop;
  Solucao sEstrela = s;
  int nElite = static_cast<int>(std::ceil(tamanhoElite * tamanhoPopulacao));
  int nMutante = static_cast<int>(std::ceil(tamanhoMutante * tamanhoPopulacao));

  for(int i = 0; i < tamanhoPopulacao; i++){
    std::vector<double> temp;
    geraChavesAleatorias(temp, tamanhoVetorS);
    pop.push_back({decoder(s, temp), temp});
  }
  
  Populacao proxPop(pop);
  while(cron.segundosDecorridos() < tempoMax){

    std::sort(pop.begin(), pop.end(), [](Individuo &a, 
      Individuo &b){
      return a.first.getFAvaliacao() < b.first.getFAvaliacao();
  });

  if(pop.front().first.getFAvaliacao() < sEstrela.getFAvaliacao()){
    sEstrela = pop.front().first;
  }

  for(int i = 0; i < nElite; i++){
    proxPop.at(i) = pop.at(i);
  }

  for(int i = nElite; i < nElite + nMutante; i++){
    std::vector<double> temp;
    geraChavesAleatorias(temp, tamanhoVetorS);
    proxPop.at(i) = {decoder(s, temp), temp};
  }
  
  for(int i = nElite + nMutante; i < tamanhoPopulacao; i++){
    int pai1 = inteiroAleatorio(0, nElite - 1);
    int pai2 = inteiroAleatorio(nElite, tamanhoPopulacao - 1);
    proxPop.at(i) = Combinar(pop.at(pai1), pop.at(pai2), chanceDeHerdarElite);
  }

  for(int i = 0; i < nElite * nPR; i++){
    int guia = inteiroAleatorio(nElite, tamanhoPopulacao - 1);
    s = proxPop.at(i).first;
    truncate_path_relink(s, proxPop.at(guia).first, 1.0, cron, tempoMax);
    if(s.getFAvaliacao() < sEstrela.getFAvaliacao()){
      sEstrela = s;
    }
  }

  pop = proxPop;
  }

  for(const Individuo &ind : pop){
    if(ind.first.getFAvaliacao() < sEstrela.getFAvaliacao()) 
      sEstrela = ind.first; // procura por um possível melhor indivíduo na população
  }
  s = sEstrela;

  return s.getFAvaliacao();
}

double brkga(Instancia &inst, Solucao &s, int tamanhoPopulacao, double tamanhoElite, 
  double tamanhoMutante, double chanceDeHerdarElite, double truncate,
   int geracaoAtivPR, double tempoMax)
{
  Cronometro cron;
  size_t tamanhoVetorS = s.getVetorSolucao().size();
  Populacao pop;
  Solucao sEstrela = s;
  int nElite = static_cast<int>(std::ceil(tamanhoElite * tamanhoPopulacao));
  int nMutante = static_cast<int>(std::ceil(tamanhoMutante * tamanhoPopulacao));

  for(int i = 0; i < tamanhoPopulacao; i++){
    std::vector<double> temp;
    geraChavesAleatorias(temp, tamanhoVetorS);
    pop.push_back({decoder(s, temp), temp});
  }
  
  Populacao proxPop(pop);
  int iterSemPR = 0;
  while(cron.segundosDecorridos() < tempoMax){

    std::sort(pop.begin(), pop.end(), [](Individuo &a, 
      Individuo &b){
      return a.first.getFAvaliacao() < b.first.getFAvaliacao();
  });

  if(pop.front().first.getFAvaliacao() < sEstrela.getFAvaliacao()){
    sEstrela = pop.front().first;
  }

  for(int i = 0; i < nElite; i++){
    proxPop.at(i) = pop.at(i);
  }

  for(int i = nElite; i < nElite + nMutante; i++){
    std::vector<double> temp;
    geraChavesAleatorias(temp, tamanhoVetorS);
    proxPop.at(i) = {decoder(s, temp), temp};
  }
  
  for(int i = nElite + nMutante; i < tamanhoPopulacao; i++){
    int pai1 = inteiroAleatorio(0, nElite - 1);
    int pai2 = inteiroAleatorio(nElite, tamanhoPopulacao - 1);
    proxPop.at(i) = Combinar(pop.at(pai1), pop.at(pai2), chanceDeHerdarElite);
  }

  if(iterSemPR >= geracaoAtivPR){
    for(int i = 0; i < nElite ; i++){
      int guia = inteiroAleatorio(nElite, tamanhoPopulacao - 1);
      s = proxPop.at(i).first;
      truncate_path_relink(s, proxPop.at(guia).first, truncate, cron, tempoMax);
      if(s.getFAvaliacao() < sEstrela.getFAvaliacao()){
        sEstrela = s;
      }
    }
    iterSemPR = 0;
  }
  else{
    iterSemPR++;
  }

  pop = proxPop;
  }

  for(const Individuo &ind : pop){
    if(ind.first.getFAvaliacao() < sEstrela.getFAvaliacao()) 
      sEstrela = ind.first; // procura por um possível melhor indivíduo na população
  }
  s = sEstrela;

  return s.getFAvaliacao();
}

void geraChavesAleatorias(std::vector<double> &result, size_t n){
  for(size_t i = 0; i < n; i++){
    result.push_back(realAleatorio(0.0, 1.0));
  }
}

Solucao decoder(const Solucao &s, std::vector<double> &r){
  const int quant_min = Solucao::getQUANT_MIN();
  TipoVetorSolucao tempV(r.size(), 0);
  for(size_t i = 0; i < r.size(); i++){
    double chave = r.at(i);
    int minutos;
    if(chave >= 0.8){
      minutos = 60;
    }
    else if(chave <= 0.2){ 
      minutos = 0;
    }
    else {
      double m = 60 * (chave - 0.2) / 0.6; // 60 minutos distribuidos na janela que sobrou
      minutos = static_cast<int>(std::round(m / quant_min)) * quant_min;
    }
    tempV.at(i) = minutos;
  }

  Solucao result = s;
  result.alteraVetorSolucao(tempV);

  return result;
}

Individuo Combinar(Individuo &elite, Individuo &comum, double chanceDeHerdarElite){
  std::vector<double> filho;
  filho = elite.second;
  size_t tam = filho.size();
  for(size_t i = 0; i < tam; i++){
    double sorteio = realAleatorio(0.0, 1.0);
    if(sorteio > chanceDeHerdarElite){
      filho.at(i) = comum.second.at(i);
    }
  }
  
  return (Individuo){decoder(elite.first, filho), filho};
}

