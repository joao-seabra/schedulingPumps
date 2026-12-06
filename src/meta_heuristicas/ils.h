#ifndef ILS_H
#define ILS_H

class Solucao;
class Instancia;

double ils(Instancia &inst, Solucao &s, int vezesMax, int nivelMax, double tempoMax);

double ils_path_relinking(Instancia &inst, Solucao &s, int vezesMax, int nivelMax, 
          double tempoMax, int tamanhoElite, double idMin, double truncate);

#endif