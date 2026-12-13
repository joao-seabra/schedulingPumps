// Registra a curva de convergencia. Usado apenas pelo build dos experimentos.
#ifndef RASTREADOR_H
#define RASTREADOR_H

#include <vector>
#include "utilitarios/cronometro.h"

struct PontoConvergencia {
  double tempo;
  long long avaliacoes;
  double fo;
  double energia;
  int interrupcoes;
};

struct Rastreador {
  bool ativo = false;
  Cronometro cron;
  long long avaliacoes = 0;
  std::vector<PontoConvergencia> pontos;
  std::vector<unsigned short> melhorVetor;

  void registra(const std::vector<unsigned short> &v, double fo, double energia, int interrupcoes){
    if(!ativo || (!pontos.empty() && fo >= pontos.back().fo - 1e-9)) return;
    pontos.push_back({cron.segundosDecorridos(), avaliacoes, fo, energia, interrupcoes});
    melhorVetor = v;
  }
};

inline Rastreador rastreador;

#endif
