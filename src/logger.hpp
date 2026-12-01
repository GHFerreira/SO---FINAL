#pragma once

#include "simulador.hpp"

using namespace std;

class Logger {
public:
    static string salvar(const Config& config, const vector<string>& arquivos,
                              const ResultadoSimulacao& resultado);
};
