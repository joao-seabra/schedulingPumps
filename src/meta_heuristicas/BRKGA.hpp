#ifndef BRKGA_H
#define BRKGA_H

class Solucao;
class Instancia;

double brkga(Instancia &inst, Solucao &s, int tamanhoPopulacao, double tamanhoElite, 
  double tamanhoMutante, double chanceDeHerdarElite, double nPR, double tempoMax);

double brkga(Instancia &inst, Solucao &s, int tamanhoPopulacao, double tamanhoElite, 
  double tamanhoMutante, double chanceDeHerdarElite, double truncate,
   int geracaoAtivPR, double tempoMax);


#endif