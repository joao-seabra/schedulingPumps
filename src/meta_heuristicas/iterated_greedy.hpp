#ifndef ITERATED_GREEDY
#define ITERATED_GREEDY

#include <vector>
#include "simulatedAnnealing.h"

class Instancia;
class Solucao;

double iterated_greedy(Instancia &inst, Solucao &s, double alpha, int d, double temperaturaInicial, double tempFinal, double tempoMax);

double iterated_greedy(Instancia &inst, Solucao &s, int d, double temperatura, double tempoMax);

double iterated_greedy_pr(Instancia &inst, Solucao &s, int d, double temperatura, 
  int tamanhoElite, double id_min, double truncate, int iterAtivaPR, int iteracoesPR, double tempoMax);

#endif