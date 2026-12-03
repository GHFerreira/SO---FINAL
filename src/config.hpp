#ifndef CONFIG_HPP
#define CONFIG_HPP

#include <cstdint>
#include <string>
#include <vector>
#include <optional>

using namespace std;

enum class PoliticaEscalonamento {
    FCFS,
    SJN,
    ROUND_ROBIN,
    PRIORIDADE
};

enum class ModoExecucao {
    NAO_PREEMPTIVO,
    PREEMPTIVO
};

enum class PoliticaSubstituicao {
    FIFO,
    LRU
};

struct Config {
    uint32_t numeroNucleos = 1;
    PoliticaEscalonamento politica = PoliticaEscalonamento::FCFS;
    ModoExecucao modo = ModoExecucao::NAO_PREEMPTIVO;
    uint32_t quantum = 1;
    uint32_t custoTrocaContexto = 0;
    uint32_t bitsDeslocamento = 4;
    uint32_t quadros = 8;
    PoliticaSubstituicao substituicao = PoliticaSubstituicao::FIFO;
    bool contencaoBarramento = false;
    bool ajudaSolicitada = false;
    optional<int64_t> semente;

    static bool analisarArgumentos(int argc, char* argv[], Config& config,
                                   vector<string>& arquivosJobs,
                                   string& erro);
    bool validarExecucaoFase42(string& erro) const;
    static string textoAjuda();
};

#endif // CONFIG_HPP
