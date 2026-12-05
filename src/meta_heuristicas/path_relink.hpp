#ifndef PATH_RELINK_HPP
#define PATH_RELINK_HPP

class Solucao;
class Instancia;

double indiceDiferenca(Instancia &inst, Solucao &s1, Solucao &s2);

double path_relink(Instancia &inst, Solucao &sAtual, Solucao &sGuia);

#endif