#ifndef ESCALONADOR_HPP
#define ESCALONADOR_HPP

#include "config.hpp"
#include "pcb.hpp"
#include <cstddef>
#include <memory>
#include <vector>

using namespace std;

class Escalonador {
public:
    virtual ~Escalonador() = default;
    virtual size_t selecionarProximo(
        const vector<PCB>& processos,
        const vector<size_t>& filaProntos) const = 0;
};

unique_ptr<Escalonador> criarEscalonador(PoliticaEscalonamento politica);

#endif // ESCALONADOR_HPP
