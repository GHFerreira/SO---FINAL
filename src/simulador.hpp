#ifndef SIMULADOR_HPP
#define SIMULADOR_HPP

#include "config.hpp"
#include "nucleo.hpp"
#include "pcb.hpp"
#include <cstdint>
#include <string>
#include <vector>

using namespace std;

struct EventoSimulacao {
    uint64_t ciclo;
    uint64_t fim; // Intervalo [ciclo, fim); um evento pontual tem fim == ciclo.
    int core;
    int pid;
    const char* tipo;
};

struct ResultadoSimulacao {
    vector<EventoSimulacao> eventos;
    vector<PCB> processos;
    vector<int> ordemExecucao;
    uint32_t ciclosPreparacao = 0;
    uint32_t makespan = 0;
    uint32_t ciclosContexto = 0;
    uint32_t tempoTotal = 0;
    vector<ContadoresNucleo> contadoresNucleos;
};

class Simulador {
public:
    static ResultadoSimulacao executarLote(
        const vector<string>& arquivosJobs, const Config& config);
};

#endif // SIMULADOR_HPP
