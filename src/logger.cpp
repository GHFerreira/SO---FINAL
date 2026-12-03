#include "logger.hpp"
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <sstream>
#include <stdexcept>
#include <iterator>
#include <algorithm>
#include <locale>

#ifndef REVISAO_GIT
#define REVISAO_GIT "desconhecida"
#endif

using namespace std;
namespace fs = filesystem;

namespace {
double razao(uint64_t numerador, uint64_t denominador) {
    return denominador ? static_cast<double>(numerador) / denominador : 0.0;
}

string hashEstavel(const string& texto) {
    // FNV-1a de 64 bits, independente da implementacao da biblioteca padrao.
    uint64_t valor = 14695981039346656037ULL;
    for (unsigned char byte : texto) {
        valor ^= byte;
        valor *= 1099511628211ULL;
    }
    ostringstream saida;
    saida << hex << setfill('0') << setw(16) << valor;
    return saida.str();
}

string textoJson(const string& texto) {
    ostringstream saida;
    saida << '"';
    for (unsigned char c : texto) {
        if (c == '"' || c == '\\') saida << '\\' << c;
        else if (c < 32) saida << "\\u" << hex << setw(4) << setfill('0') << unsigned(c);
        else saida << c;
    }
    saida << '"';
    return saida.str();
}

string campoCsv(const string& texto) {
    string saida = "\"";
    for (char c : texto) {
        if (c == '"') saida += '"';
        saida += c;
    }
    return saida + '"';
}

string configuracao(const Config& c, const vector<string>& arquivos) {
    const char* politicas[] = {"fcfs", "sjn", "rr", "priority"};
    ostringstream s;
    s << "{\n  \"cores\": " << c.numeroNucleos
      << ",\n  \"policy\": \"" << politicas[static_cast<int>(c.politica)] << '"'
      << ",\n  \"mode\": \"" << (c.modo == ModoExecucao::PREEMPTIVO ? "preemptive" : "non-preemptive") << '"'
      << ",\n  \"quantum\": " << c.quantum << ",\n  \"ctx_cost\": " << c.custoTrocaContexto
      << ",\n  \"bits_offset\": " << c.bitsDeslocamento << ",\n  \"frames\": " << c.quadros
      << ",\n  \"replacement\": \"" << (c.substituicao == PoliticaSubstituicao::FIFO ? "fifo" : "lru") << '"'
      << ",\n  \"bus_contention\": " << boolalpha << c.contencaoBarramento
      << ",\n  \"custo_ram\": 1,\n  \"custo_carga_job\": 50,\n  \"custo_falta\": 50,"
      << "\n  \"semente\": " << (c.semente ? to_string(*c.semente) : "null")
      << ",\n  \"commit_base\": \"" << REVISAO_GIT << "\",\n  \"carga\": [";
    for (size_t i = 0; i < arquivos.size(); ++i) {
        ifstream entrada(arquivos[i], ios::binary);
        string hash = "null";
        if (entrada) {
            string conteudo{istreambuf_iterator<char>(entrada), {}};
            hash = textoJson(hashEstavel(conteudo));
        }
        s << (i ? ",\n    " : "\n    ") << "{\"nome\": "
          << textoJson(fs::path(arquivos[i]).filename().string())
          << ", \"hash\": " << hash << "}";
    }
    s << "\n  ]\n}\n";
    return s.str();
}

void linhaMemoria(ostream& s, const string& pid, uint64_t hits, uint64_t faltas, uint64_t trocas) {
    s << pid << ',' << hits + faltas << ',' << hits << ',' << faltas << ',' << trocas
      << ',' << razao(faltas, hits + faltas) << '\n';
}

void escreverArquivos(const fs::path& pasta, const string& parametros, const ResultadoSimulacao& r) {
    auto abrir = [&](const char* nome) {
        ofstream s;
        s.exceptions(ios::badbit | ios::failbit);
        s.open(pasta / nome, ios::binary);
        s.imbue(locale::classic());
        s << setprecision(12);
        return s;
    };
    auto config = abrir("config.json");
    config << parametros;
    config.close();

    auto processos = abrir("processos.csv");
    auto memoria = abrir("memoria.csv");
    processos << "pid,nome,prioridade,burst,fim,retorno,espera,exec,stall,stall_falta,stall_mmu,stall_barramento,trocas_contexto,faltas,status\n";
    memoria << "pid,acessos,hits,faltas,substituicoes,taxa_falta\n";
    uint64_t hits = 0, faltas = 0, trocas = 0, espera = 0, retorno = 0, concluidos = 0;
    for (const auto& p : r.processos) {
        uint64_t stallFalta = uint64_t(p.faltasPagina) * 50;
        processos << p.pid << ',' << campoCsv(fs::path(p.nome).filename().string()) << ','
                  << p.prioridade << ',' << p.burstEstimado << ',' << p.cicloFim << ','
                  << p.calcularTempoRetorno() << ',' << p.ciclosEspera << ',' << p.ciclosExecucao
                  << ',' << p.ciclosStall << ',' << stallFalta << ','
                  << p.ciclosStall - stallFalta - p.ciclosContencaoBarramento << ','
                  << p.ciclosContencaoBarramento << ',' << p.trocasContexto << ','
                  << p.faltasPagina << ',' << PCB::estadoParaTexto(p.estado) << '\n';
        linhaMemoria(memoria, to_string(p.pid), p.hitsMemoria, p.faltasPagina, p.substituicoesPagina);
        hits += p.hitsMemoria;
        faltas += p.faltasPagina;
        trocas += p.substituicoesPagina;
        espera += p.ciclosEspera;
        retorno += p.calcularTempoRetorno();
        if (p.estado == EstadoProcesso::FINALIZADO) ++concluidos;
    }
    linhaMemoria(memoria, "TOTAL", hits, faltas, trocas);
    memoria.close();
    processos.close();

    auto nucleos = abrir("nucleos.csv");
    nucleos << "core,ciclos_exec,ciclos_stall,ciclos_ctx,ciclos_ocioso,utilizacao,eficiencia\n";
    uint64_t totalOcupado = 0;
    for (size_t i = 0; i < r.contadoresNucleos.size(); ++i) {
        const auto& n = r.contadoresNucleos[i];
        uint64_t ocupado = uint64_t(n.ciclosExecucao) + n.ciclosStall + n.ciclosContexto;
        totalOcupado += ocupado;
        nucleos << i << ',' << n.ciclosExecucao << ',' << n.ciclosStall << ',' << n.ciclosContexto
                << ',' << n.ciclosOciosos << ',' << razao(ocupado, r.makespan)
                << ',' << razao(n.ciclosExecucao, ocupado) << '\n';
    }
    nucleos.close();

    auto eventos = abrir("eventos.csv");
    eventos << "ciclo,fim,core,pid,evento\n";
    for (const auto& e : r.eventos)
        eventos << e.ciclo << ',' << e.fim << ',' << e.core << ',' << e.pid << ',' << e.tipo << '\n';
    eventos.close();

    auto resumo = abrir("resumo.csv");
    resumo << "processos,concluidos,preparacao,makespan,tempo_total,espera_media,retorno_medio,utilizacao_media,throughput,throughput_por_1000,faltas_totais\n"
           << r.processos.size() << ',' << concluidos << ',' << r.ciclosPreparacao << ','
           << r.makespan << ',' << r.tempoTotal << ',' << razao(espera, r.processos.size()) << ','
           << razao(retorno, r.processos.size()) << ','
           << razao(totalOcupado, uint64_t(r.makespan) * r.contadoresNucleos.size()) << ','
           << razao(concluidos, r.makespan) << ',' << razao(concluidos * 1000, r.makespan)
           << ',' << faltas << '\n';
    resumo.close();
}
}

string Logger::salvar(const Config& config, const vector<string>& arquivos,
                      const ResultadoSimulacao& resultado) {
    string parametros = configuracao(config, arquivos);
    fs::path destino = fs::path("results") / hashEstavel(parametros);
    fs::create_directories(destino.parent_path());
    fs::path temporaria;
    for (unsigned i = 0;; ++i) {
        temporaria = destino.string() + ".tmp-" + to_string(i);
        if (fs::create_directory(temporaria)) break;
    }
    try {
        escreverArquivos(temporaria, parametros, resultado);
        error_code erroPublicacao;
        fs::rename(temporaria, destino, erroPublicacao);
        if (erroPublicacao) {
            if (!fs::is_directory(destino))
                throw fs::filesystem_error("Falha ao publicar resultados", destino, erroPublicacao);
            // Uma repeticao so reutiliza a pasta se os seis arquivos forem identicos.
            for (const auto& novo : fs::directory_iterator(temporaria)) {
                auto salvo = destino / novo.path().filename();
                ifstream a(novo.path(), ios::binary), b(salvo, ios::binary);
                using Leitor = istreambuf_iterator<char>;
                if (!a || !b || !equal(Leitor(a), Leitor(), Leitor(b), Leitor()))
                    throw runtime_error("Resultados divergentes na pasta " + destino.string());
            }
            fs::remove_all(temporaria);
        }
    } catch (...) {
        error_code erro;
        fs::remove_all(temporaria, erro);
        throw;
    }
    return destino.generic_string();
}
