#ifndef BUSCA_TABU_H
#define BUSCA_TABU_H

class Solucao;
class Instancia;

double busca_tabu(Instancia &inst, Solucao &s, int tamanhoLista, double tempoMax);

double busca_tabu_path_relink(Instancia &inst, Solucao &s, int tamanhoLista, double tempoMax, int tamElite, double ID_min, double truncate, double chanceDePR);
double busca_tabu_path_relink(Instancia &inst, Solucao &s, int tamanhoLista, double tempoMax,
        int tamElite, double ID_min, double truncate, int iterAtivRC, int iteracoesRC);

#endif