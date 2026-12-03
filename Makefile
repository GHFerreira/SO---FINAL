# ==============================================================================
# Makefile - Simulador de Sistema Operacional & CPU RISC 16-bits (Integração)
# Integra o Loader (clock-loader) com a CPU modular (RegisterBank/ULA/UC).
# ==============================================================================

# Compilador e Flags
CXX       := g++
CXXFLAGS  := -std=c++17 -Wall -Wextra -Wpedantic -O2 -I. -Isrc
LDFLAGS   :=

# Diretórios
SRC_DIR     := src
CPU_DIR     := $(SRC_DIR)/cpu
REG_DIR     := $(CPU_DIR)/registers
ULA_DIR     := $(CPU_DIR)/ula
CONTROL_DIR := $(CPU_DIR)/control
LOADER_DIR  := loader
TESTS_DIR   := src/cpu/test
BUILD_DIR   := build

# Executável principal
TARGET    := simulador

# Fontes dos módulos (excluindo main.cpp)
COMMON_SRCS := \
    $(SRC_DIR)/so.cpp \
    $(SRC_DIR)/config.cpp \
    $(SRC_DIR)/escalonador.cpp \
    $(SRC_DIR)/substituicao.cpp \
    $(SRC_DIR)/simulador.cpp \
    $(SRC_DIR)/logger.cpp \
    $(SRC_DIR)/nucleo.cpp \
    $(SRC_DIR)/memoria.cpp \
    $(SRC_DIR)/mmu.cpp \
    $(SRC_DIR)/pcb.cpp \
    $(CONTROL_DIR)/control_unit.cpp \
    $(CPU_DIR)/cpu.cpp \
    $(REG_DIR)/register_bank.cpp \
    $(REG_DIR)/register_table.cpp \
    $(ULA_DIR)/ula.cpp \
    $(LOADER_DIR)/batch_manager.cpp \
    $(LOADER_DIR)/clock_core.cpp \
    $(LOADER_DIR)/metrics.cpp \
    $(LOADER_DIR)/parser.cpp \
    $(LOADER_DIR)/ram_loader.cpp \
    $(LOADER_DIR)/reporter.cpp

# Objetos correspondentes em build/
COMMON_OBJS := $(patsubst %.cpp, $(BUILD_DIR)/%.o, $(COMMON_SRCS))
MAIN_OBJ    := $(BUILD_DIR)/main.o

-include $(COMMON_OBJS:.o=.d) $(MAIN_OBJ:.o=.d) $(wildcard $(BUILD_DIR)/tests/*.d $(BUILD_DIR)/src/cpu/test/*.d)
.DEFAULT_GOAL := all

# Objetos específicos para testes
TEST_ULA_BIN     := $(BUILD_DIR)/test_ula
TEST_REG_BIN     := $(BUILD_DIR)/test_registers
TEST_CPU_BIN     := $(BUILD_DIR)/test_cpu
TEST_CONTROL_BIN := $(BUILD_DIR)/test_control_unit
TEST_MEM_BIN     := $(BUILD_DIR)/test_memoria
TEST_CPU_MEM_BIN := $(BUILD_DIR)/test_cpu_memoria
TEST_MMU_BIN     := $(BUILD_DIR)/test_mmu
TEST_PCB_BIN     := $(BUILD_DIR)/test_pcb
TEST_CONFIG_BIN  := $(BUILD_DIR)/test_config
TEST_NUCLEO_BIN  := $(BUILD_DIR)/test_nucleo
TEST_SIMULADOR_BIN := $(BUILD_DIR)/test_simulador
TEST_ESCALONADORES_BIN := $(BUILD_DIR)/test_escalonadores
TEST_SUBSTITUICAO_BIN := $(BUILD_DIR)/test_substituicao
TEST_MMU_PAGINADA_BIN := $(BUILD_DIR)/test_mmu_paginada

.PHONY: all run test test_ula test_registers test_cpu test_control_unit test_memoria test_cpu_memoria test_mmu test_pcb test_config test_nucleo test_simulador test_escalonadores test_substituicao test_mmu_paginada clean help

# Target padrão
all: $(TARGET)

$(MAIN_OBJ) $(BUILD_DIR)/src/simulador.o $(BUILD_DIR)/src/logger.o $(BUILD_DIR)/tests/teste_simulador.o: src/simulador.hpp

# Atualiza a revisão registrada mesmo em builds incrementais após um commit.
REVISAO := $(shell git rev-parse --verify HEAD 2>/dev/null || echo desconhecida)
ifneq ($(filter experiments experiments_quick,$(MAKECMDGOALS)),)
ifneq ($(wildcard docs/REVISAO_EXPERIMENTOS),)
REVISAO := $(shell cat docs/REVISAO_EXPERIMENTOS)
endif
endif
$(BUILD_DIR)/src/logger.o: CXXFLAGS += -DREVISAO_GIT='"$(REVISAO)"'
$(BUILD_DIR)/src/logger.o: $(BUILD_DIR)/revisao-$(REVISAO)
$(BUILD_DIR)/revisao-$(REVISAO):
	@mkdir -p $(BUILD_DIR)
	@rm -f $(BUILD_DIR)/revisao-*
	@touch $@

# ------------------------------------------------------------------------------
# Regra de Ligação do Executável Principal
# ------------------------------------------------------------------------------
$(TARGET): $(MAIN_OBJ) $(COMMON_OBJS)
	@echo "==> Ligando executável: $@"
	$(CXX) $(CXXFLAGS) $^ -o $@ $(LDFLAGS)
	@echo "==> Compilação concluída com sucesso: ./$(TARGET)"

# ------------------------------------------------------------------------------
# Regra Genérica para Objetos C++ (.cpp -> .o)
# ------------------------------------------------------------------------------
$(BUILD_DIR)/%.o: %.cpp
	@mkdir -p $(dir $@)
	@echo "==> Compilando: $<"
	$(CXX) $(CXXFLAGS) -MMD -MP -c $< -o $@

# ------------------------------------------------------------------------------
# Execução do Simulador (lote com os jobs padrão de tests/)
# ------------------------------------------------------------------------------
run: $(TARGET)
	@echo "==> Executando $(TARGET)..."
	@./$(TARGET)

# ------------------------------------------------------------------------------
# Testes Automatizados (suítes unitárias da CPU modular)
# ------------------------------------------------------------------------------
$(TEST_ULA_BIN): $(BUILD_DIR)/$(TESTS_DIR)/test_ula.o $(BUILD_DIR)/$(ULA_DIR)/ula.o
	@mkdir -p $(BUILD_DIR)
	$(CXX) $(CXXFLAGS) $^ -o $@

$(TEST_REG_BIN): $(BUILD_DIR)/$(TESTS_DIR)/test_registers.o $(BUILD_DIR)/$(REG_DIR)/register_bank.o $(BUILD_DIR)/$(REG_DIR)/register_table.o
	@mkdir -p $(BUILD_DIR)
	$(CXX) $(CXXFLAGS) $^ -o $@

$(TEST_CPU_BIN): $(BUILD_DIR)/$(TESTS_DIR)/test_cpu_integration.o $(COMMON_OBJS)
	@mkdir -p $(BUILD_DIR)
	$(CXX) $(CXXFLAGS) $^ -o $@

$(TEST_CONTROL_BIN): $(BUILD_DIR)/$(TESTS_DIR)/test_control_unit.o \
                      $(BUILD_DIR)/$(CONTROL_DIR)/control_unit.o \
                      $(BUILD_DIR)/$(SRC_DIR)/memoria.o \
                      $(BUILD_DIR)/$(SRC_DIR)/mmu.o \
                      $(BUILD_DIR)/$(SRC_DIR)/substituicao.o \
                      $(BUILD_DIR)/$(REG_DIR)/register_bank.o \
                      $(BUILD_DIR)/$(ULA_DIR)/ula.o
	@mkdir -p $(BUILD_DIR)
	$(CXX) $(CXXFLAGS) $^ -o $@

$(TEST_MEM_BIN): $(BUILD_DIR)/tests/teste_memoria.o \
                 $(BUILD_DIR)/$(SRC_DIR)/memoria.o \
                 $(BUILD_DIR)/$(LOADER_DIR)/parser.o \
                 $(BUILD_DIR)/$(LOADER_DIR)/clock_core.o \
                 $(BUILD_DIR)/$(LOADER_DIR)/metrics.o
	@mkdir -p $(BUILD_DIR)
	$(CXX) $(CXXFLAGS) $^ -o $@

$(TEST_CPU_MEM_BIN): $(BUILD_DIR)/tests/teste_cpu_memoria.o \
                      $(BUILD_DIR)/$(SRC_DIR)/memoria.o \
                      $(BUILD_DIR)/$(SRC_DIR)/mmu.o \
                      $(BUILD_DIR)/$(SRC_DIR)/substituicao.o \
                      $(BUILD_DIR)/$(CPU_DIR)/cpu.o \
                      $(BUILD_DIR)/$(CONTROL_DIR)/control_unit.o \
                      $(BUILD_DIR)/$(REG_DIR)/register_bank.o \
                      $(BUILD_DIR)/$(REG_DIR)/register_table.o \
                      $(BUILD_DIR)/$(ULA_DIR)/ula.o
	@mkdir -p $(BUILD_DIR)
	$(CXX) $(CXXFLAGS) $^ -o $@

$(TEST_MMU_BIN): $(BUILD_DIR)/tests/teste_mmu.o \
                 $(BUILD_DIR)/$(SRC_DIR)/memoria.o \
                 $(BUILD_DIR)/$(SRC_DIR)/mmu.o \
                 $(BUILD_DIR)/$(SRC_DIR)/substituicao.o
	@mkdir -p $(BUILD_DIR)
	$(CXX) $(CXXFLAGS) $^ -o $@

$(TEST_PCB_BIN): $(BUILD_DIR)/tests/teste_pcb.o \
                 $(BUILD_DIR)/$(SRC_DIR)/pcb.o \
                 $(BUILD_DIR)/$(REG_DIR)/register_bank.o \
                 $(BUILD_DIR)/$(REG_DIR)/register_table.o \
                 $(BUILD_DIR)/$(LOADER_DIR)/parser.o \
                 $(BUILD_DIR)/$(LOADER_DIR)/clock_core.o \
                 $(BUILD_DIR)/$(LOADER_DIR)/metrics.o
	@mkdir -p $(BUILD_DIR)
	$(CXX) $(CXXFLAGS) $^ -o $@

$(TEST_CONFIG_BIN): $(BUILD_DIR)/tests/teste_config.o $(BUILD_DIR)/$(SRC_DIR)/config.o
	@mkdir -p $(BUILD_DIR)
	$(CXX) $(CXXFLAGS) $^ -o $@

$(TEST_NUCLEO_BIN): $(BUILD_DIR)/tests/teste_nucleo.o \
                    $(BUILD_DIR)/$(SRC_DIR)/nucleo.o \
                    $(BUILD_DIR)/$(SRC_DIR)/memoria.o \
                    $(BUILD_DIR)/$(SRC_DIR)/mmu.o \
                    $(BUILD_DIR)/$(SRC_DIR)/substituicao.o \
                    $(BUILD_DIR)/$(CPU_DIR)/cpu.o \
                    $(BUILD_DIR)/$(CONTROL_DIR)/control_unit.o \
                    $(BUILD_DIR)/$(REG_DIR)/register_bank.o \
                    $(BUILD_DIR)/$(REG_DIR)/register_table.o \
                    $(BUILD_DIR)/$(ULA_DIR)/ula.o
	@mkdir -p $(BUILD_DIR)
	$(CXX) $(CXXFLAGS) $^ -o $@

$(TEST_SIMULADOR_BIN): $(BUILD_DIR)/tests/teste_simulador.o $(COMMON_OBJS)
	@mkdir -p $(BUILD_DIR)
	$(CXX) $(CXXFLAGS) $^ -o $@

$(TEST_ESCALONADORES_BIN): $(BUILD_DIR)/tests/teste_escalonadores.o \
                           $(BUILD_DIR)/$(SRC_DIR)/escalonador.o \
                           $(BUILD_DIR)/$(SRC_DIR)/pcb.o \
                           $(BUILD_DIR)/$(REG_DIR)/register_bank.o \
                           $(BUILD_DIR)/$(REG_DIR)/register_table.o
	@mkdir -p $(BUILD_DIR)
	$(CXX) $(CXXFLAGS) $^ -o $@

$(TEST_SUBSTITUICAO_BIN): $(BUILD_DIR)/tests/teste_substituicao.o \
                           $(BUILD_DIR)/$(SRC_DIR)/substituicao.o
	@mkdir -p $(BUILD_DIR)
	$(CXX) $(CXXFLAGS) $^ -o $@

$(TEST_MMU_PAGINADA_BIN): $(BUILD_DIR)/tests/teste_mmu_paginada.o \
                          $(BUILD_DIR)/$(SRC_DIR)/memoria.o \
                          $(BUILD_DIR)/$(SRC_DIR)/mmu.o \
                          $(BUILD_DIR)/$(SRC_DIR)/substituicao.o
	@mkdir -p $(BUILD_DIR)
	$(CXX) $(CXXFLAGS) $^ -o $@

test_ula: $(TEST_ULA_BIN)
	@echo ""
	@echo "--- Executando Testes da ULA ---"
	@./$(TEST_ULA_BIN)

test_registers: $(TEST_REG_BIN)
	@echo ""
	@echo "--- Executando Testes dos Registradores ---"
	@./$(TEST_REG_BIN)

test_cpu: $(TEST_CPU_BIN)
	@echo ""
	@echo "--- Executando Teste de Integração da CPU ---"
	@./$(TEST_CPU_BIN)

test_control_unit: $(TEST_CONTROL_BIN)
	@echo ""
	@echo "--- Executando Testes da Unidade de Controle ---"
	@./$(TEST_CONTROL_BIN)

test_memoria: $(TEST_MEM_BIN)
	@echo ""
	@echo "--- Executando Testes de Memoria ---"
	@./$(TEST_MEM_BIN)

test_cpu_memoria: $(TEST_CPU_MEM_BIN)
	@echo ""
	@echo "--- Executando Testes CPU + Memoria ---"
	@./$(TEST_CPU_MEM_BIN)

test_mmu: $(TEST_MMU_BIN)
	@echo ""
	@echo "--- Executando Testes de Memoria e MMU ---"
	@./$(TEST_MMU_BIN)

test_pcb: $(TEST_PCB_BIN)
	@echo ""
	@echo "--- Executando Testes de PCB e Parser ---"
	@./$(TEST_PCB_BIN)

test_config: $(TEST_CONFIG_BIN)
	@echo ""
	@echo "--- Executando Testes de Config CLI ---"
	@./$(TEST_CONFIG_BIN)

test_nucleo: $(TEST_NUCLEO_BIN)
	@echo ""
	@echo "--- Executando Testes do Nucleo ---"
	@./$(TEST_NUCLEO_BIN)

test_simulador: $(TEST_SIMULADOR_BIN)
	@echo ""
	@echo "--- Executando Testes do Simulador ---"
	@./$(TEST_SIMULADOR_BIN)

test_escalonadores: $(TEST_ESCALONADORES_BIN)
	@echo ""
	@echo "--- Executando Testes dos Escalonadores ---"
	@./$(TEST_ESCALONADORES_BIN)

test_substituicao: $(TEST_SUBSTITUICAO_BIN)
	@echo ""
	@echo "--- Executando Testes de Substituicao de Paginas ---"
	@./$(TEST_SUBSTITUICAO_BIN)

test_mmu_paginada: $(TEST_MMU_PAGINADA_BIN)
	@echo ""
	@echo "--- Executando Testes da MMU Paginada ---"
	@./$(TEST_MMU_PAGINADA_BIN)

# Executa todos os testes
.PHONY: test_logger
test_logger: $(TARGET)
	python3 tests/teste_logger.py

.PHONY: workloads test_workloads
workloads:
	python3 scripts/gerar_workloads.py

test_workloads: $(TARGET)
	python3 tests/teste_workloads.py

test: test_workloads

.PHONY: experiments experiments_quick plots
.PHONY: test_experiments
test_experiments: $(TARGET) workloads
	python3 tests/teste_experimentos.py

test: test_experiments

experiments: $(TARGET) workloads
	python3 scripts/rodar_experimentos.py
	python3 scripts/plot.py

experiments_quick: $(TARGET) workloads
	python3 scripts/rodar_experimentos.py --rapido --saida build/experimentos_rapidos
	python3 scripts/plot.py --matriz build/experimentos_rapidos/matriz.csv --saida build/experimentos_rapidos/figuras

plots:
	python3 scripts/plot.py

test: test_logger
test: test_registers test_ula test_control_unit test_cpu test_memoria test_cpu_memoria test_mmu test_mmu_paginada test_pcb test_config test_nucleo test_escalonadores test_substituicao test_simulador
	@echo ""
	@echo "=========================================="
	@echo "  TODOS OS TESTES PASSARAM COM SUCESSO!   "
	@echo "=========================================="

# ------------------------------------------------------------------------------
# Limpeza
# ------------------------------------------------------------------------------
clean:
	@echo "==> Limpando arquivos de build..."
	rm -rf $(BUILD_DIR) $(TARGET) output.dat log
	@echo "==> Limpeza concluída."

# ------------------------------------------------------------------------------
# Ajuda
# ------------------------------------------------------------------------------
help:
	@echo "Comandos disponíveis no Makefile:"
	@echo "  make                - Compila o simulador (loader + CPU modular)"
	@echo "  make run            - Compila e executa o lote de jobs padrão"
	@echo "  make test           - Compila e executa todas as suítes de teste"
	@echo "  make workloads      - Gera os 24 jobs e o manifesto com semente 42"
	@echo "  make experiments    - Executa a matriz completa e gera os graficos"
	@echo "  make experiments_quick - Valida uma matriz reduzida em build/"
	@echo "  make plots          - Gera graficos da matriz completa existente"
	@echo "  make test_experiments - Confere retomada, determinismo e graficos"
	@echo "  make test_workloads - Valida a carga na baseline e no simulador"
	@echo "  make test_ula       - Executa apenas os testes unitários da ULA"
	@echo "  make test_registers - Executa apenas os testes dos Registradores"
	@echo "  make test_control_unit - Executa apenas os testes da Unidade de Controle"
	@echo "  make test_cpu       - Executa o teste de integração da CPU"
	@echo "  make test_memoria   - Executa os testes unitários de Memória"
	@echo "  make test_cpu_memoria - Executa os testes de integração CPU + Memória"
	@echo "  make test_mmu         - Executa os testes da classe Memoria e MMU"
	@echo "  make test_pcb         - Executa os testes do PCB e diretivas do Parser"
	@echo "  make test_config      - Executa os testes de parsing da configuracao CLI"
	@echo "  make test_nucleo      - Executa os testes de estado e contadores do nucleo"
	@echo "  make test_simulador   - Executa os testes do motor de um nucleo"
	@echo "  make test_escalonadores - Executa os testes das politicas de escalonamento"
	@echo "  make test_substituicao - Executa os testes FIFO e LRU"
	@echo "  make test_mmu_paginada - Executa os testes da MMU paginada"
	@echo "  make clean          - Remove os binários e diretório de build"
	@echo "  make help           - Exibe esta mensagem de ajuda"
