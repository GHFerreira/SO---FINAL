#ifndef SUBSTITUICAO_HPP
#define SUBSTITUICAO_HPP

#include "config.hpp"
#include <cstddef>
#include <deque>
#include <memory>
#include <vector>

using namespace std;

class Substituicao {
public:
    virtual ~Substituicao() = default;

    virtual void registrarCarga(size_t quadro) = 0;
    virtual void registrarAcesso(size_t quadro) = 0;
    virtual size_t selecionarVitima() const = 0;
    virtual void removerQuadro(size_t quadro) = 0;
    virtual void limpar() = 0;
};

class SubstituicaoFIFO : public Substituicao {
private:
    deque<size_t> ordemCarga;

public:
    void registrarCarga(size_t quadro) override;
    void registrarAcesso(size_t quadro) override;
    size_t selecionarVitima() const override;
    void removerQuadro(size_t quadro) override;
    void limpar() override;
};

class SubstituicaoLRU : public Substituicao {
private:
    vector<size_t> ordemUso;

public:
    void registrarCarga(size_t quadro) override;
    void registrarAcesso(size_t quadro) override;
    size_t selecionarVitima() const override;
    void removerQuadro(size_t quadro) override;
    void limpar() override;
};

unique_ptr<Substituicao> criarSubstituicao(
    PoliticaSubstituicao politica);

#endif // SUBSTITUICAO_HPP
