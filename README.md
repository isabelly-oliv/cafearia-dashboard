# ☕ CaféAria — Monitoramento Inteligente de Estufa de Café (TCC)

Sistema completo de automação, monitoramento ambiental e análise de dados desenvolvido como **Trabalho de Conclusão de Curso (Técnico em Informática)**. O projeto integra uma microestufa física controlada por microcontrolador a uma interface desktop moderna com banco de dados relacional.

---

### 🎯 Sobre o Projeto
O **CaféAria** acompanha o processo pós-colheita de secagem dos grãos de café, garantindo o controle das condições ambientais internas da estufa e registrando o histórico experimental para análise.

### 🏗️ Arquitetura e Componentes
O sistema opera em conjunto com hardware e software:
- **Hardware (Microestufa Física):** Microcontrolador **ESP32**, sensor de temperatura e umidade **DHT22**, motor de passo (com driver EasyDriver) para movimentação interna, relé, lâmpada de aquecimento e cooler para ventilação.
- **Comunicação (API):** Servidor local em **Flask (Python)** que recebe as leituras do ESP32 via Wi-Fi (`/salvar`) e envia comandos de acionamento remoto (`/comando_motor`).
- **Banco de Dados:** **MySQL** (`estufa_tcc`) armazenando todas as leituras de temperatura, umidade e estado dos equipamentos com data e hora.
- **Interface Desktop:** Desenvolvida em **Python (CustomTkinter)** e **Matplotlib**, exibindo indicadores em tempo real, controle manual do motor, gráficos de variação, cálculos estatísticos (média, máxima e mínima) e exportação de relatórios em **CSV**.

---

### ✨ Funcionalidades do Dashboard (`cafearia_dashboard.py`)
- **Visão Geral & Monitoramento:** Cartões em tempo real e gráficos dinâmicos de temperatura (°C) e umidade (%).
- **Controle de Equipamentos:** Visualização do estado do motor, cooler e lâmpada, além de botões para ligar/desligar o motor remotamente.
- **Histórico & Análises:** Consulta das últimas leituras salvas no MySQL, resumo estatístico automático e exportação dos dados para planilha `.csv`.
- **Modo Demonstração Integrado:** Permite executar e testar toda a interface com simulação de sensores em tempo real, mesmo sem o hardware físico ou o banco de dados conectados.

---

### 🛠️ Tecnologias Utilizadas
- **Linguagens:** Python, SQL, C++ (Arduino/ESP32)
- **Bibliotecas Python:** `customtkinter`, `matplotlib`, `flask`, `mysql-connector-python`
- **Banco de Dados:** MySQL
- **IoT / Hardware:** ESP32, DHT22, Relé, Motor de Passo

---

### 🚀 Como executar o Dashboard no seu computador
1. Certifique-se de ter o **Python 3** instalado.
2. Instale as dependências necessárias pelo terminal:
   ```bash
   pip install customtkinter matplotlib flask mysql-connector-python
