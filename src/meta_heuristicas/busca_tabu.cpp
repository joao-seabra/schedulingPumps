#include "busca_tabu.h"

#include "../definicao_problema/instancia.h"
#include "../definicao_problema/solucao.h"
#include "../refinamento/descida.h"
#include "../utilitarios/aleatorio.h"
#include "../utilitarios/cronometro.h"
#include "path_relink.hpp"

#include <deque>
#include <vector>
#include <functional>
#include <algorithm>

typedef struct tipoTabu{
    int duracaoTabu;
    int multiplicador;
}tipoTabu;

uint64_t hashTabu(const Solucao &s){
    uint64_t hash = 14695981039346656037ULL; //offset do hash
    uint64_t prime = 1099511628211ULL; //numero primo
    
    for(const auto &valor : s.getVetorSolucao()){
        hash ^= static_cast<uint64_t>(valor);
        hash *= prime;
    }
    return hash;
}


bool estaNaListaTabu(int iter, int posicao, int multiplicador,
                      const std::vector<tipoTabu> &listaTabu)
{
    if(listaTabu.at(posicao).duracaoTabu >= iter){
        if(listaTabu.at(posicao).multiplicador == multiplicador)
            return true;
    }
    return false;
}

bool criterioAspiracao(double foLinha, double foEstrela){
    // subtrair 1e-9 evita aceitar soluções somente por causa de erros de arredondamento 
    return foLinha < foEstrela - 1e-9; // aceita uma solução melhor
}

bool estaNaListaHash(const Solucao &s, const std::deque<uint64_t> &listaHash){
    return std::find(listaHash.begin(), listaHash.end(), hashTabu(s)) != listaHash.end();
}

void atualizaListaTabu(std::vector<tipoTabu> &listaTabu, std::deque<uint64_t> &hash, size_t hashMax, int duracaoTabu, 
                        Solucao &s, int posicao, int multiplicador)
{
    if(hash.size() >= hashMax){
        hash.pop_front();
    }

    hash.push_back(hashTabu(s));
    // proíbe o retorno para uma solução já vista
    listaTabu.at(posicao) = tipoTabu{duracaoTabu, -multiplicador};

}

double vizinhoMelhorTabu(Instancia &inst, Solucao &s, int &melhorI, int &melhorMultiplicador, 
                        double foEstrela, int iter, std::vector<tipoTabu> &listaTabu, 
                        std::deque<uint64_t> &listaHash)
{
    int n = s.getVetorSolucao().size();
    melhorI = 0;
    melhorMultiplicador = 0;
    double melhorFo = std::numeric_limits<double>::max();
    
    Solucao sLinha = s;
    double foLinha = s.getFAvaliacao();

    int multiplicador = 1;
    for(int i = 0; i < n; i++){
        int valorI = sLinha.getVetorSolucao().at(i); // Usado para conferir se o movimento é válido
        for(int j = 0; j < 2; j++){
            multiplicador *= -1;

            //calculando previamente o efeito do movimento naquela posicao da solução
            int proximoValor = valorI + multiplicador * Solucao::getQUANT_MIN();
            if(proximoValor > 60) 
                proximoValor = 60;
            if(proximoValor < 0)
                proximoValor = 0;
            
            if(proximoValor == valorI){
                continue; // movimento sem alteração
            }

            sLinha.movimento(i, multiplicador);
            foLinha = sLinha.getFAvaliacao();

            bool proibido = estaNaListaTabu(iter, i, multiplicador, listaTabu) || estaNaListaHash(sLinha, listaHash);
            if(!proibido || criterioAspiracao(foLinha, foEstrela)){
                if(foLinha < melhorFo){
                    melhorI = i;
                    melhorMultiplicador = multiplicador;
                    melhorFo = foLinha;
                }
            }
            sLinha.movimento(i, -multiplicador); // desfaz o movimento
            foLinha = sLinha.getFAvaliacao();
        }
    }

    return melhorFo;
}

double busca_tabu(Instancia &inst, Solucao &s, int tamanhoLista, double tempoMax){
    Cronometro cron;
    Solucao sEstrela = s;
    double fo = s.getFAvaliacao();
    double foEstrela = sEstrela.getFAvaliacao();

    std::vector<tipoTabu> listaTabu(s.getVetorSolucao().size());
    std::deque<uint64_t> hashsVisitados;
    tamanhoLista = std::max(1, tamanhoLista);


    int iter = 0;
    int duracaoTabu;
    int melhorI, melhorMultiplicador;
    while (cron.segundosDecorridos() < tempoMax){
        fo = vizinhoMelhorTabu(inst, s, melhorI, melhorMultiplicador, foEstrela, iter, listaTabu, hashsVisitados);
        
        if(melhorMultiplicador == 0){
            listaTabu.assign(listaTabu.size(), tipoTabu{0, 0});
            hashsVisitados.clear();
            continue; // Reset da lista tabu quando não encontra vizinho válido
        }
        duracaoTabu = inteiroAleatorio((int)(0.8 * tamanhoLista), (int)(1.2 * tamanhoLista));
        atualizaListaTabu(listaTabu, hashsVisitados, tamanhoLista, iter + duracaoTabu, s, melhorI, melhorMultiplicador);
        s.movimento(melhorI, melhorMultiplicador);

        if(fo < foEstrela - 1e-9){
            foEstrela = fo;
            sEstrela = s;
        }
        iter++;
    }

    s = sEstrela;

    return s.funcaoAvaliacao();    
}

double busca_tabu_path_relink(Instancia &inst, Solucao &s, int tamanhoLista, double tempoMax, 
        int tamElite, double ID_min, double truncate, double chanceDePR)
{
    Cronometro cron;
    Solucao sEstrela = s;
    double fo = s.getFAvaliacao();
    double foEstrela = sEstrela.getFAvaliacao();

    std::vector<tipoTabu> listaTabu(s.getVetorSolucao().size());
    std::deque<uint64_t> hashsVisitados;
    tamanhoLista = std::max(1, tamanhoLista);

    ElitePathRelink elites(tamElite, ID_min);

    int iter = 0;
    int duracaoTabu;
    int melhorI, melhorMultiplicador;
    while (cron.segundosDecorridos() < tempoMax){
        fo = vizinhoMelhorTabu(inst, s, melhorI, melhorMultiplicador, foEstrela, iter, listaTabu, hashsVisitados);
        
        if(melhorMultiplicador == 0){
            listaTabu.assign(listaTabu.size(), tipoTabu{0, 0});
            hashsVisitados.clear();
            continue; // Reset da lista tabu quando não encontra vizinho válido
        }
        duracaoTabu = inteiroAleatorio((int)(0.8 * tamanhoLista), (int)(1.2 * tamanhoLista));
        atualizaListaTabu(listaTabu, hashsVisitados, tamanhoLista, iter + duracaoTabu, s, melhorI, melhorMultiplicador);
        s.movimento(melhorI, melhorMultiplicador);

        elites.inserirElite(s);
        double sorteio = realAleatorio(0.0, 1.0);
        if(sorteio < chanceDePR){
            Solucao s1 = s; // copia para não alterar a busca tabu
            Solucao s2 = s;
            int tentativas = 0;
            do{
              s2 = elites.listaElite.at(inteiroAleatorio(0, elites.getNumElementos() - 1));
              tentativas++;
            }while(s2 == s && tentativas < elites.getNumElementos());

            double foPathRelinking;
            if(s1.getFAvaliacao() - 1e-9 > s2.getFAvaliacao()){
                foPathRelinking = truncate_path_relink(s2, s1, truncate, cron, tempoMax);
                elites.inserirElite(s2);
                if(foEstrela - 1e-9 > foPathRelinking){
                    foEstrela = foPathRelinking;
                    sEstrela = s2; 
                }
            }
            else{
                foPathRelinking = truncate_path_relink(s1, s2, truncate, cron, tempoMax);
                elites.inserirElite(s1);
                if(foEstrela - 1e-9 > foPathRelinking){
                    foEstrela = foPathRelinking;
                    sEstrela = s1; 
                }
            }
        }

        if(fo < foEstrela - 1e-9){
            foEstrela = fo;
            sEstrela = s;
        }
        iter++;
    }

    s = sEstrela;

    return s.funcaoAvaliacao();
}

double busca_tabu_path_relink(Instancia &inst, Solucao &s, int tamanhoLista, double tempoMax,
        int tamElite, double ID_min, double truncate, int iterAtivRC, int iteracoesRC)
{
    Cronometro cron;
    Solucao sEstrela = s;
    double foEstrela = sEstrela.getFAvaliacao();

    std::vector<tipoTabu> listaTabu(s.getVetorSolucao().size());
    std::deque<uint64_t> hashsVisitados;
    tamanhoLista = std::max(1, tamanhoLista);
    iterAtivRC   = std::max(1, iterAtivRC); // Iterações para ativar o path relinking
    iteracoesRC  = std::max(1, iteracoesRC); // Número máximo de chamadas ao path relinking

    ElitePathRelink elites(tamElite, ID_min);

    int iter = 0, iterSemMelhora = 0;
    int duracaoTabu, melhorI, melhorMultiplicador;
    while (cron.segundosDecorridos() < tempoMax){
        vizinhoMelhorTabu(inst, s, melhorI, melhorMultiplicador, foEstrela, iter, listaTabu, hashsVisitados);
        if(melhorMultiplicador == 0){
            listaTabu.assign(listaTabu.size(), tipoTabu{0, 0});
            hashsVisitados.clear();
            continue;
        }

        duracaoTabu = inteiroAleatorio((int)(0.8 * tamanhoLista), (int)(1.2 * tamanhoLista));
        atualizaListaTabu(listaTabu, hashsVisitados, tamanhoLista, iter + duracaoTabu, s, melhorI, melhorMultiplicador);
        s.movimento(melhorI, melhorMultiplicador);

        elites.inserirElite(s);

        if(iter >= iterAtivRC && iterSemMelhora % iterAtivRC < iteracoesRC){
            Solucao s1 = s; // copia para não alterar a busca tabu
            Solucao s2 = s;
            int tentativas = 0;
            do{
              s2 = elites.listaElite.at(inteiroAleatorio(0, elites.getNumElementos() - 1));
              tentativas++;
            }while(s2 == s && tentativas < elites.getNumElementos());

            double foPathRelinking;
            if(s1.getFAvaliacao() - 1e-9 > s2.getFAvaliacao()){
                foPathRelinking = truncate_path_relink(s2, s1, truncate, cron, tempoMax);
                elites.inserirElite(s2);
                if(foEstrela - 1e-9 > foPathRelinking){
                    foEstrela = foPathRelinking;
                    sEstrela = s2; 
                }
            }
            else{
                foPathRelinking = truncate_path_relink(s1, s2, truncate, cron, tempoMax);
                elites.inserirElite(s1);
                if(foEstrela - 1e-9 > foPathRelinking){
                    foEstrela = foPathRelinking;
                    sEstrela = s1; 
                }
            }
        }

        if(s.getFAvaliacao() < foEstrela - 1e-9){   // usa fa(s), não o fo do vizinho
            foEstrela = s.getFAvaliacao();
            sEstrela = s;
            iterSemMelhora = 0;
        } 
        else {
            iterSemMelhora++;
        }
        iter++;
    }
    s = sEstrela;
    return s.funcaoAvaliacao();
}
