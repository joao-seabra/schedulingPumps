#ifndef PATH_RELINK_HPP
#define PATH_RELINK_HPP

#include <vector>

class Solucao;
class Instancia;

class ElitePathRelink{
  private:
  double ID_min;
  size_t tam_max;
  public:
  ElitePathRelink(size_t _tam_max = 5, double _ID_min = 0.4):
  ID_min(_ID_min), tam_max(_tam_max){}
  
  virtual ~ElitePathRelink(){}
  
  std::vector<Solucao> listaElite;
    
    // GETTERS
    // const std::vector<Solucao>& getVetorElite() const { return listaElite; }
    double getIDMin() const { return ID_min; }
    size_t getTamMax() const { return tam_max; }
    size_t getNumElementos() const { return listaElite.size(); }


    bool inserirElite(Instancia &inst, Solucao &s);
    
};


double indiceDiferenca(Instancia &inst, const Solucao &s1, const Solucao &s2);

double truncate_path_relink(Instancia &inst, Solucao &sAtual, const Solucao &sGuia, double truncate);
double reverse_path_relink(Instancia &inst, Solucao &s1, Solucao &s2);
double forward_path_relink(Instancia &inst, Solucao &s1, Solucao &s2);

#endif