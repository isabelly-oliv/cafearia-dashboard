
import customtkinter as ctk
import tkinter as tk
from tkinter import messagebox, filedialog
import mysql.connector
from mysql.connector import Error
from flask import Flask, request
from threading import Thread
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
import csv
import random
import time
import os
from datetime import datetime

# =========================================================
# CONFIGURAÇÕES
# =========================================================

MODO_DE_DEMONSTRACAO = True

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "",
    "database": "estufa_tcc",
    "charset": "utf8"
}

PORTA_FLASK = 5000
INTERVALO = 3000

# Comando compartilhado entre o Tkinter e o servidor Flask local
comando_motor_tk = "DESLIGADO"
versao_comando_motor_tk = 0

# Cores
FUNDO = "#F4F1E8"
VERDE_ESCURO = "#263F2D"
VERDE = "#547A46"
VERDE_CLARO = "#DCE8D2"
VERMELHO = "#B94B45"
BRANCO = "#FFFFFF"
MARROM = "#79543B"
DOURADO = "#C59A50"
CINZA = "#77766F"

ctk.set_appearance_mode("light")
ctk.set_default_color_theme("green")


# =========================================================
# FLASK - RECEBIMENTO DOS DADOS DO ESP32
# =========================================================

app = Flask(__name__)

@app.route("/comando_motor", methods=["GET"])
def consultar_comando_motor():
    # O ESP32 consulta este endereço para saber se o Tkinter pediu
    # para ligar ou desligar o motor. A versão evita reaplicar o comando
    # continuamente e permite que o Blynk continue funcionando.
    return f"{comando_motor_tk}|{versao_comando_motor_tk}", 200


@app.route("/salvar", methods=["GET"])
def salvar_dados():

    temperatura = request.args.get("temp")
    umidade = request.args.get("umid")
    motor = request.args.get("motor")
    cooler = request.args.get("cooler")
    lampada = request.args.get("lampada")

    try:
        if any(v is None for v in [
            temperatura, umidade, motor, cooler, lampada
        ]):
            return "Erro: faltam parâmetros.", 400

        temperatura = float(temperatura)
        umidade = float(umidade)

        conexao = mysql.connector.connect(**DB_CONFIG)
        cursor = conexao.cursor()

        sql = """
        INSERT INTO leituras
        (temperatura, umidade, motor, cooler, lampada)
        VALUES (%s, %s, %s, %s, %s)
        """

        cursor.execute(sql, (
            temperatura,
            umidade,
            motor,
            cooler,
            lampada
        ))

        conexao.commit()

        cursor.close()
        conexao.close()

        return "Salvo com sucesso!", 200

    except Exception as erro:
        print("Erro Flask/MySQL:", erro)
        return f"Erro: {erro}", 500


def iniciar_flask():
    app.run(
        host="0.0.0.0",
        port=PORTA_FLASK,
        debug=False,
        use_reloader=False
    )


# =========================================================
# CLASSE DE CONEXÃO COM MYSQL
# =========================================================

class BancoMySQL:

    def conectar(self):
        try:
            return mysql.connector.connect(**DB_CONFIG)
        except Error as erro:
            print("Erro de conexão MySQL:", erro)
            return None

    def ultima_leitura(self):

        conexao = self.conectar()

        if not conexao:
            return None

        cursor = None

        try:
            cursor = conexao.cursor(dictionary=True)

            cursor.execute("""
                SELECT *
                FROM leituras
                ORDER BY id DESC
                LIMIT 1
            """)

            return cursor.fetchone()

        except Error as erro:
            print("Erro ao consultar:", erro)
            return None

        finally:
            if cursor:
                cursor.close()
            conexao.close()

    def historico(self, limite=100):

        conexao = self.conectar()

        if not conexao:
            return []

        cursor = None

        try:
            cursor = conexao.cursor(dictionary=True)

            cursor.execute("""
                SELECT *
                FROM leituras
                ORDER BY id DESC
                LIMIT %s
            """, (limite,))

            return cursor.fetchall()

        except Error as erro:
            print("Erro no histórico:", erro)
            return []

        finally:
            if cursor:
                cursor.close()
            conexao.close()


# =========================================================
# CARTÕES DE INDICADORES
# =========================================================

class Cartao(ctk.CTkFrame):

    def __init__(self, master, titulo, icone, cor):
        super().__init__(
            master,
            fg_color=BRANCO,
            corner_radius=18,
            border_width=1,
            border_color="#E8E3D7"
        )

        self.pack_propagate(False)

        self.icone = ctk.CTkLabel(
            self,
            text=icone,
            font=("Arial", 28)
        )
        self.icone.pack(anchor="w", padx=18, pady=(15, 3))

        ctk.CTkLabel(
            self,
            text=titulo,
            font=("Arial", 13),
            text_color=CINZA
        ).pack(anchor="w", padx=18)

        self.valor = ctk.CTkLabel(
            self,
            text="--",
            font=("Arial", 29, "bold"),
            text_color=cor
        )
        self.valor.pack(anchor="w", padx=18)

        self.status = ctk.CTkLabel(
            self,
            text="Aguardando dados",
            font=("Arial", 11),
            text_color=CINZA
        )
        self.status.pack(anchor="w", padx=18, pady=(0, 12))

    def atualizar(self, valor, status="Atualizado"):
        self.valor.configure(text=str(valor))
        self.status.configure(text=status)


# =========================================================
# APLICAÇÃO PRINCIPAL
# =========================================================

class CafeAria(ctk.CTk):

    def __init__(self):

        super().__init__()

        self.title("CaféAria | Monitoramento da Estufa de Café")
        self.geometry("1400x850")
        self.minsize(1050, 650)
        self.configure(fg_color=FUNDO)

        self.banco = BancoMySQL()

        self.demo = MODO_DE_DEMONSTRACAO
        self.temperatura = 25.0
        self.umidade = 65.0

        self.motor = "DESLIGADO"
        self.cooler = "DESLIGADO"
        self.lampada = "DESLIGADO"

        self.historico_demo = []
        self.pagina_atual = "Visão geral"

        self.criar_layout()
        self.mostrar_pagina("Visão geral")

        self.after(1000, self.atualizar_dados)

    # =====================================================
    # ESTRUTURA
    # =====================================================

    def criar_layout(self):

        self.sidebar = ctk.CTkFrame(
            self,
            width=245,
            corner_radius=0,
            fg_color=VERDE_ESCURO
        )
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        ctk.CTkLabel(
            self.sidebar,
            text="☕",
            font=("Arial", 52)
        ).pack(pady=(25, 0))

        ctk.CTkLabel(
            self.sidebar,
            text="CAFÉARIA",
            font=("Georgia", 25, "bold"),
            text_color=BRANCO
        ).pack()

        ctk.CTkLabel(
            self.sidebar,
            text="ESTUFA INTELIGENTE",
            font=("Arial", 10),
            text_color="#C5D7BE"
        ).pack(pady=(0, 30))

        paginas = [
            ("⌂", "Visão geral"),
            ("✿", "Sobre o projeto"),
            ("⚙", "Componentes"),
            ("☕", "Processo do café"),
            ("◉", "Monitoramento"),
            ("▣", "Equipamentos"),
            ("▤", "Histórico"),
            ("◫", "Análises"),
            ("⚙", "Configurações")
        ]

        for icone, nome in paginas:

            ctk.CTkButton(
                self.sidebar,
                text=f"  {icone}   {nome}",
                anchor="w",
                height=42,
                corner_radius=9,
                fg_color="transparent",
                hover_color="#3D5D40",
                text_color=BRANCO,
                font=("Arial", 13),
                command=lambda p=nome: self.mostrar_pagina(p)
            ).pack(fill="x", padx=13, pady=3)

        ctk.CTkLabel(
            self.sidebar,
            text="TCC • PROCESSAMENTO DO CAFÉ",
            font=("Arial", 9),
            text_color="#A8BBA5"
        ).pack(side="bottom", pady=20)

        self.area = ctk.CTkFrame(
            self,
            fg_color=FUNDO,
            corner_radius=0
        )
        self.area.pack(
            side="right",
            fill="both",
            expand=True
        )

        self.topo = ctk.CTkFrame(
            self.area,
            height=75,
            fg_color=BRANCO,
            corner_radius=0
        )
        self.topo.pack(fill="x")
        self.topo.pack_propagate(False)

        self.titulo = ctk.CTkLabel(
            self.topo,
            text="Visão geral",
            font=("Georgia", 24, "bold"),
            text_color=VERDE_ESCURO
        )
        self.titulo.pack(side="left", padx=25)

        self.status_conexao = ctk.CTkLabel(
            self.topo,
            text="● Demonstração",
            text_color=DOURADO,
            font=("Arial", 12, "bold")
        )
        self.status_conexao.pack(side="right", padx=25)

        self.conteudo = ctk.CTkScrollableFrame(
            self.area,
            fg_color=FUNDO,
            corner_radius=0
        )
        self.conteudo.pack(
            fill="both",
            expand=True,
            padx=20,
            pady=20
        )

    # =====================================================
    # TROCA DE PÁGINAS
    # =====================================================

    def mostrar_pagina(self, pagina):

        self.pagina_atual = pagina
        self.titulo.configure(text=pagina)

        for widget in self.conteudo.winfo_children():
            widget.destroy()


        funcoes = {
            "Visão geral": self.pagina_inicio,
            "Sobre o projeto": self.pagina_sobre,
            "Componentes": self.pagina_componentes,
            "Processo do café": self.pagina_processo,
            "Monitoramento": self.pagina_monitoramento,
            "Equipamentos": self.pagina_equipamentos,
            "Histórico": self.pagina_historico,
            "Análises": self.pagina_analises,
            "Configurações": self.pagina_configuracoes
        }

        funcoes[pagina]()

    def cabecalho(self, titulo, descricao):

        ctk.CTkLabel(
            self.conteudo,
            text=titulo,
            font=("Georgia", 25, "bold"),
            text_color=VERDE_ESCURO
        ).pack(anchor="w", pady=(5, 3))

        ctk.CTkLabel(
            self.conteudo,
            text=descricao,
            font=("Arial", 13),
            text_color=CINZA
        ).pack(anchor="w", pady=(0, 20))

    # =====================================================
    # VISÃO GERAL
    # =====================================================

    def pagina_inicio(self):

        self.cabecalho(
            "Bem-vinda à CaféAria ☕",
            "Acompanhamento inteligente do processo de secagem do café."
        )

        faixa = ctk.CTkFrame(
            self.conteudo,
            fg_color=VERDE_ESCURO,
            corner_radius=18,
            height=140
        )
        faixa.pack(fill="x", pady=(0, 20))
        faixa.pack_propagate(False)

        ctk.CTkLabel(
            faixa,
            text="TECNOLOGIA A FAVOR DO CAFÉ",
            font=("Arial", 11, "bold"),
            text_color="#D9C99C"
        ).pack(anchor="w", padx=25, pady=(23, 5))

        ctk.CTkLabel(
            faixa,
            text="Monitoramento e controle da secagem",
            font=("Georgia", 23, "bold"),
            text_color=BRANCO
        ).pack(anchor="w", padx=25)

        cards = ctk.CTkFrame(
            self.conteudo,
            fg_color="transparent"
        )
        cards.pack(fill="x", pady=5)

        self.card_temp = Cartao(
            cards, "Temperatura", "🌡", VERMELHO
        )
        self.card_temp.pack(
            side="left", fill="x", expand=True,
            padx=(0, 8), ipady=5
        )

        self.card_umid = Cartao(
            cards, "Umidade", "💧", VERDE
        )
        self.card_umid.pack(
            side="left", fill="x", expand=True,
            padx=8, ipady=5
        )

        self.card_motor = Cartao(
            cards, "Motor", "⚙", MARROM
        )
        self.card_motor.pack(
            side="left", fill="x", expand=True,
            padx=8, ipady=5
        )

        self.card_lampada = Cartao(
            cards, "Lâmpada", "💡", DOURADO
        )
        self.card_lampada.pack(
            side="left", fill="x", expand=True,
            padx=(8, 0), ipady=5
        )

        self.grafico_inicio = ctk.CTkFrame(
            self.conteudo,
            fg_color=BRANCO,
            corner_radius=18
        )
        self.grafico_inicio.pack(
            fill="both", expand=True, pady=20
        )

        ctk.CTkLabel(
            self.grafico_inicio,
            text="Variação das condições ambientais",
            font=("Arial", 17, "bold"),
            text_color=VERDE_ESCURO
        ).pack(anchor="w", padx=20, pady=15)

        self.fig_inicio = Figure(
            figsize=(8, 3.2),
            dpi=100,
            facecolor=BRANCO
        )

        self.ax_inicio = self.fig_inicio.add_subplot(111)
        self.canvas_inicio = FigureCanvasTkAgg(
            self.fig_inicio,
            master=self.grafico_inicio
        )
        self.canvas_inicio.get_tk_widget().pack(
            fill="both", expand=True, padx=10, pady=10
        )

        self.atualizar_grafico_inicio()

    # =====================================================
    # SOBRE O PROJETO
    # =====================================================

    def pagina_sobre(self):

        self.cabecalho(
            "Conheça o projeto",
            "Uma proposta didática de demonstração do processamento pós-colheita."
        )

        texto = """
O CaféAria é uma interface de monitoramento desenvolvida
para acompanhar uma mini estufa didática de café.

O projeto apresenta visualmente etapas relacionadas ao
processamento pós-colheita, com foco na secagem controlada
dos grãos.

A proposta busca aproximar a sociedade do contexto rural
e demonstrar como a tecnologia pode contribuir para o
acompanhamento das condições de secagem.

A estrutura utiliza sensores e componentes eletrônicos
para acompanhar variáveis ambientais e demonstrar o
funcionamento dos equipamentos.

O sistema também permite registrar leituras para apoiar
a observação e a análise dos testes experimentais.
"""

        quadro = ctk.CTkFrame(
            self.conteudo,
            fg_color=BRANCO,
            corner_radius=18
        )
        quadro.pack(fill="x", pady=10)

        ctk.CTkLabel(
            quadro,
            text="☕",
            font=("Arial", 65)
        ).pack(pady=(20, 0))

        ctk.CTkLabel(
            quadro,
            text="Tecnologia, agricultura e conhecimento",
            font=("Georgia", 21, "bold"),
            text_color=VERDE_ESCURO
        ).pack(pady=10)

        ctk.CTkLabel(
            quadro,
            text=texto,
            font=("Arial", 14),
            text_color="#514D43",
            justify="center"
        ).pack(padx=30, pady=(5, 25))

        self.bloco_info(
            "Objetivo",
            "Demonstrar o acompanhamento de variáveis ambientais "
            "durante o processo de secagem."
        )

        self.bloco_info(
            "Aplicação",
            "Visualização de dados, registro de leituras e "
            "acompanhamento dos componentes."
        )

        self.bloco_info(
            "Desenvolvimento",
            "Protótipo experimental com sensores, acionamentos "
            "e interface de monitoramento."
        )

    # =====================================================
    # BLOCOS DE INFORMAÇÃO
    # =====================================================

    def bloco_info(self, titulo, descricao):

        quadro = ctk.CTkFrame(
            self.conteudo,
            fg_color=BRANCO,
            corner_radius=13
        )
        quadro.pack(fill="x", pady=6)

        ctk.CTkLabel(
            quadro,
            text=titulo,
            font=("Arial", 16, "bold"),
            text_color=VERDE_ESCURO
        ).pack(anchor="w", padx=20, pady=(15, 5))

        ctk.CTkLabel(
            quadro,
            text=descricao,
            font=("Arial", 13),
            text_color=CINZA,
            wraplength=850,
            justify="left"
        ).pack(anchor="w", padx=20, pady=(0, 15))

    # =====================================================
    # COMPONENTES
    # =====================================================

    def pagina_componentes(self):

        self.cabecalho(
            "Componentes da estufa",
            "Conheça os elementos utilizados no protótipo."
        )

        componentes = [
            ("ESP32", "Microcontrolador responsável pelo processamento e comunicação."),
            ("DHT22", "Sensor utilizado para acompanhar temperatura e umidade."),
            ("Motor de passo", "Permite movimentar o mecanismo da estufa."),
            ("EasyDriver", "Driver utilizado para controlar o motor de passo."),
            ("Relé", "Realiza o acionamento elétrico da carga."),
            ("Lâmpada de incubadora", "Fonte de aquecimento utilizada no protótipo."),
            ("Cooler", "Componente utilizado para movimentação de ar."),
            ("MySQL", "Banco de dados utilizado para armazenar as leituras."),
            ("Flask", "Servidor que recebe os dados enviados pelo ESP32."),
            ("Interface CaféAria", "Apresenta os dados e o histórico de monitoramento.")
        ]

        for nome, descricao in componentes:

            quadro = ctk.CTkFrame(
                self.conteudo,
                fg_color=BRANCO,
                corner_radius=14
            )
            quadro.pack(fill="x", pady=6)

            ctk.CTkLabel(
                quadro,
                text=nome,
                font=("Arial", 16, "bold"),
                text_color=VERDE_ESCURO
            ).pack(anchor="w", padx=20, pady=(13, 3))

            ctk.CTkLabel(
                quadro,
                text=descricao,
                font=("Arial", 13),
                text_color=CINZA
            ).pack(anchor="w", padx=20, pady=(0, 13))

    # =====================================================
    # PROCESSAMENTO DO CAFÉ
    # =====================================================

    def pagina_processo(self):

        self.cabecalho(
            "Processamento pós-colheita",
            "Etapas que ajudam a compreender o caminho do café."
        )

        etapas = [
            ("01", "Colheita", "Coleta dos frutos maduros do cafeeiro."),
            ("02", "Recepção", "Recebimento e preparação dos frutos."),
            ("03", "Preparo", "Separação e organização do café para processamento."),
            ("04", "Secagem", "Redução controlada do teor de água dos grãos."),
            ("05", "Monitoramento", "Acompanhamento das variáveis durante o processo."),
            ("06", "Armazenamento", "Conservação do café após atingir condições adequadas.")
        ]

        for numero, nome, descricao in etapas:

            quadro = ctk.CTkFrame(
                self.conteudo,
                fg_color=BRANCO,
                corner_radius=14
            )
            quadro.pack(fill="x", pady=7)

            ctk.CTkLabel(
                quadro,
                text=numero,
                font=("Georgia", 25, "bold"),
                text_color=DOURADO
            ).pack(side="left", padx=20, pady=15)

            coluna = ctk.CTkFrame(
                quadro,
                fg_color="transparent"
            )
            coluna.pack(side="left", fill="x", expand=True)

            ctk.CTkLabel(
                coluna,
                text=nome,
                font=("Arial", 16, "bold"),
                text_color=VERDE_ESCURO
            ).pack(anchor="w", pady=(12, 3))

            ctk.CTkLabel(
                coluna,
                text=descricao,
                font=("Arial", 12),
                text_color=CINZA
            ).pack(anchor="w", pady=(0, 12))

    # =====================================================
    # MONITORAMENTO
    # =====================================================

    def pagina_monitoramento(self):

        self.cabecalho(
            "Monitoramento ambiental",
            "Acompanhamento das condições registradas pela estufa."
        )

        self.monitor_texto = ctk.CTkLabel(
            self.conteudo,
            text="Aguardando leituras...",
            font=("Arial", 15),
            text_color=VERDE_ESCURO
        )
        self.monitor_texto.pack(anchor="w", pady=10)

        self.grafico_monitor = ctk.CTkFrame(
            self.conteudo,
            fg_color=BRANCO,
            corner_radius=15
        )
        self.grafico_monitor.pack(fill="both", expand=True)

        self.fig_monitor = Figure(
            figsize=(8, 5),
            dpi=100,
            facecolor=BRANCO
        )

        self.ax_monitor_temp = self.fig_monitor.add_subplot(211)
        self.ax_monitor_umid = self.fig_monitor.add_subplot(212)

        self.canvas_monitor = FigureCanvasTkAgg(
            self.fig_monitor,
            master=self.grafico_monitor
        )
        self.canvas_monitor.get_tk_widget().pack(
            fill="both", expand=True, padx=10, pady=10
        )

        self.atualizar_grafico_monitor()

    # =====================================================
    # EQUIPAMENTOS
    # =====================================================

    def pagina_equipamentos(self):

        self.cabecalho(
            "Equipamentos",
            "Estados dos equipamentos e controle manual do motor."
        )

        self.equipamento_labels = {}

        for nome in ["Motor", "Cooler", "Lâmpada"]:

            quadro = ctk.CTkFrame(
                self.conteudo,
                fg_color=BRANCO,
                corner_radius=15
            )
            quadro.pack(fill="x", pady=8)

            ctk.CTkLabel(
                quadro,
                text=nome,
                font=("Arial", 17, "bold"),
                text_color=VERDE_ESCURO
            ).pack(side="left", padx=20, pady=20)

            label = ctk.CTkLabel(
                quadro,
                text="Aguardando...",
                font=("Arial", 14, "bold"),
                text_color=CINZA
            )
            label.pack(side="right", padx=20)

            self.equipamento_labels[nome] = label

        # Controle manual do motor pelo Tkinter
        self.status_comando_motor = ctk.CTkLabel(
            self.conteudo,
            text=f"Comando do Tkinter: {comando_motor_tk}",
            font=("Arial", 13, "bold"),
            text_color=VERDE_ESCURO
        )
        self.status_comando_motor.pack(anchor="w", pady=(18, 8))

        botoes_motor = ctk.CTkFrame(
            self.conteudo,
            fg_color="transparent"
        )
        botoes_motor.pack(anchor="w", pady=(0, 10))

        ctk.CTkButton(
            botoes_motor,
            text="LIGAR MOTOR",
            height=46,
            width=180,
            corner_radius=12,
            fg_color=VERDE,
            hover_color="#3F6035",
            font=("Arial", 14, "bold"),
            command=lambda: self.definir_motor_tkinter("LIGADO")
        ).pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            botoes_motor,
            text="DESLIGAR MOTOR",
            height=46,
            width=180,
            corner_radius=12,
            fg_color=VERMELHO,
            hover_color="#963A35",
            font=("Arial", 14, "bold"),
            command=lambda: self.definir_motor_tkinter("DESLIGADO")
        ).pack(side="left")

        ctk.CTkLabel(
            self.conteudo,
            text=(
                "O comando é enviado ao ESP32 pela rede Wi-Fi. "
                "O ESP32 precisa estar conectado à mesma rede e consultar "
                "o servidor deste computador."
            ),
            font=("Arial", 11),
            text_color=CINZA,
            wraplength=750,
            justify="left"
        ).pack(anchor="w", pady=(0, 12))

        self.atualizar_equipamentos()

    def definir_motor_tkinter(self, estado):
        global comando_motor_tk, versao_comando_motor_tk

        if estado not in ("LIGADO", "DESLIGADO"):
            return

        if comando_motor_tk != estado:
            comando_motor_tk = estado
            versao_comando_motor_tk += 1

        if hasattr(self, "status_comando_motor") and self.status_comando_motor.winfo_exists():
            self.status_comando_motor.configure(
                text=f"Último comando do Tkinter: {comando_motor_tk}"
            )

        print(
            f"Comando enviado pelo Tkinter: {comando_motor_tk} "
            f"(versão {versao_comando_motor_tk})"
        )

    # =====================================================
    # HISTÓRICO
    # =====================================================

    def pagina_historico(self):

        self.cabecalho(
            "Histórico de leituras",
            "Registros armazenados no banco estufa_tcc."
        )

        ctk.CTkButton(
            self.conteudo,
            text="Exportar histórico CSV",
            fg_color=VERDE,
            command=self.exportar_csv
        ).pack(anchor="w", pady=(0, 15))

        self.tabela = ctk.CTkTextbox(
            self.conteudo,
            height=450,
            fg_color=BRANCO,
            text_color=VERDE_ESCURO,
            font=("Consolas", 12)
        )
        self.tabela.pack(fill="both", expand=True)

        self.atualizar_historico()

    def atualizar_historico(self):

        if not hasattr(self, "tabela"):
            return

        if not self.tabela.winfo_exists():
            return

        self.tabela.delete("1.0", "end")

        if self.demo:

            dados = self.historico_demo[-100:][::-1]

        else:

            dados = self.banco.historico(100)

        if not dados:
            self.tabela.insert(
                "end",
                "Nenhuma leitura encontrada."
            )
            return

        for item in dados:

            if isinstance(item, dict):

                linha = (
                    f"ID: {item.get('id', '-')}\n"
                    f"Temperatura: {item.get('temperatura', '-')}\n"
                    f"Umidade: {item.get('umidade', '-')}\n"
                    f"Motor: {item.get('motor', '-')}\n"
                    f"Cooler: {item.get('cooler', '-')}\n"
                    f"Lâmpada: {item.get('lampada', '-')}\n"
                    f"Data: {item.get('data_hora', 'Não informada')}\n"
                    + "-" * 45 + "\n"
                )

            else:
                linha = str(item) + "\n"

            self.tabela.insert("end", linha)

    # =====================================================
    # ANÁLISES
    # =====================================================

    def pagina_analises(self):

        self.cabecalho(
            "Análise das leituras",
            "Resumo dos dados disponíveis no monitoramento."
        )

        self.analise_texto = ctk.CTkLabel(
            self.conteudo,
            text="Calculando...",
            font=("Arial", 15),
            text_color=VERDE_ESCURO
        )
        self.analise_texto.pack(anchor="w", pady=15)

        self.atualizar_analises()

    def atualizar_analises(self):

        if not hasattr(self, "analise_texto"):
            return

        if not self.analise_texto.winfo_exists():
            return

        if self.demo:
            dados = self.historico_demo
        else:
            dados = self.banco.historico(100)

        if not dados:
            self.analise_texto.configure(
                text="Ainda não existem dados suficientes."
            )
            return

        temperaturas = [
            float(x["temperatura"])
            for x in dados
        ]

        umidades = [
            float(x["umidade"])
            for x in dados
        ]

        media_temp = sum(temperaturas) / len(temperaturas)
        media_umid = sum(umidades) / len(umidades)

        texto = (
            f"REGISTROS ANALISADOS: {len(dados)}\n\n"
            f"Temperatura média: {media_temp:.2f} °C\n"
            f"Temperatura máxima: {max(temperaturas):.2f} °C\n"
            f"Temperatura mínima: {min(temperaturas):.2f} °C\n\n"
            f"Umidade média: {media_umid:.2f}%\n"
            f"Umidade máxima: {max(umidades):.2f}%\n"
            f"Umidade mínima: {min(umidades):.2f}%\n\n"
            "Observação: os dados do modo demonstração são simulados."
        )

        self.analise_texto.configure(text=texto)

    # =====================================================
    # CONFIGURAÇÕES
    # =====================================================

    def pagina_configuracoes(self):

        self.cabecalho(
            "Configurações",
            "Controle da conexão e do funcionamento da interface."
        )

        ctk.CTkLabel(
            self.conteudo,
            text="Modo de funcionamento",
            font=("Arial", 17, "bold"),
            text_color=VERDE_ESCURO
        ).pack(anchor="w", pady=10)

        self.switch_demo = ctk.CTkSwitch(
            self.conteudo,
            text="Modo demonstração",
            command=self.alternar_demo,
            progress_color=VERDE
        )
        self.switch_demo.pack(anchor="w", pady=10)

        if self.demo:
            self.switch_demo.select()
        else:
            self.switch_demo.deselect()

        ctk.CTkButton(
            self.conteudo,
            text="Testar conexão MySQL",
            fg_color=VERDE,
            command=self.testar_mysql
        ).pack(anchor="w", pady=15)

        ctk.CTkButton(
            self.conteudo,
            text="Atualizar dados agora",
            fg_color=MARROM,
            command=self.atualizar_dados
        ).pack(anchor="w", pady=5)

        self.config_status = ctk.CTkLabel(
            self.conteudo,
            text="",
            text_color=CINZA
        )
        self.config_status.pack(anchor="w", pady=10)

        self.bloco_info(
            "Banco de dados",
            "Banco: estufa_tcc | Tabela: leituras | "
            "Usuário: root | Servidor: localhost"
        )

        self.bloco_info(
            "Servidor Flask",
            "Recebe dados em http://IP_DO_COMPUTADOR:5000/salvar"
        )

    def alternar_demo(self):

        self.demo = self.switch_demo.get() == 1

        if self.demo:
            self.status_conexao.configure(
                text="● Demonstração",
                text_color=DOURADO
            )
        else:
            self.status_conexao.configure(
                text="● Banco de dados",
                text_color=VERDE
            )

        self.atualizar_dados()

    def testar_mysql(self):

        conexao = self.banco.conectar()

        if conexao:

            messagebox.showinfo(
                "MySQL",
                "Conexão realizada com sucesso!"
            )

            conexao.close()

        else:

            messagebox.showerror(
                "MySQL",
                "Não foi possível conectar ao banco."
            )

    # =====================================================
    # DADOS E ATUALIZAÇÃO
    # =====================================================

    def gerar_demo(self):

        self.temperatura += random.uniform(-0.7, 0.7)
        self.umidade += random.uniform(-1.5, 1.5)

        self.temperatura = max(
            18, min(40, self.temperatura)
        )

        self.umidade = max(
            30, min(95, self.umidade)
        )

        # No modo de demonstração, exibe o último comando solicitado
        # pelo botão do Tkinter em vez de sortear um estado para o motor.
        self.motor = comando_motor_tk

        self.cooler = random.choice(
            ["LIGADO", "DESLIGADO"]
        )

        self.lampada = random.choice(
            ["LIGADO", "DESLIGADO"]
        )

        self.historico_demo.append({
            "temperatura": self.temperatura,
            "umidade": self.umidade,
            "motor": self.motor,
            "cooler": self.cooler,
            "lampada": self.lampada,
            "data_hora": datetime.now().strftime(
                "%d/%m/%Y %H:%M:%S"
            )
        })

        self.historico_demo = self.historico_demo[-200:]

    def atualizar_dados(self):

        if self.demo:

            self.gerar_demo()

            dados = {
                "temperatura": self.temperatura,
                "umidade": self.umidade,
                "motor": self.motor,
                "cooler": self.cooler,
                "lampada": self.lampada
            }

        else:

            dados = self.banco.ultima_leitura()

            if dados is None:
                self.status_conexao.configure(
                    text="● Sem conexão com MySQL",
                    text_color=VERMELHO
                )
                self.after(INTERVALO, self.atualizar_dados)
                return

            try:
                self.temperatura = float(
                    dados["temperatura"]
                )

                self.umidade = float(
                    dados["umidade"]
                )

                self.motor = str(dados["motor"])
                self.cooler = str(dados["cooler"])
                self.lampada = str(dados["lampada"])

            except (KeyError, TypeError, ValueError) as erro:
                print("Erro ao interpretar leitura:", erro)
                self.after(INTERVALO, self.atualizar_dados)
                return

            self.status_conexao.configure(
                text="● MySQL conectado",
                text_color=VERDE
            )

        self.atualizar_indicadores()

        if self.pagina_atual == "Visão geral":
            self.atualizar_grafico_inicio()

        if self.pagina_atual == "Monitoramento":
            self.atualizar_grafico_monitor()

        if self.pagina_atual == "Equipamentos":
            self.atualizar_equipamentos()

        if self.pagina_atual == "Histórico":
            self.atualizar_historico()

        if self.pagina_atual == "Análises":
            self.atualizar_analises()

        self.after(INTERVALO, self.atualizar_dados)

    # =====================================================
    # INDICADORES
    # =====================================================

    def atualizar_indicadores(self):

        if self.pagina_atual != "Visão geral":
            return

        if not hasattr(self, "card_temp"):
            return

        if not self.card_temp.winfo_exists():
            return

        self.card_temp.atualizar(
            f"{self.temperatura:.1f} °C",
            "Temperatura atual"
        )

        self.card_umid.atualizar(
            f"{self.umidade:.1f}%",
            "Umidade atual"
        )

        self.card_motor.atualizar(
            self.motor,
            "Estado recebido"
        )

        self.card_lampada.atualizar(
            self.lampada,
            "Estado recebido"
        )

    # =====================================================
    # EQUIPAMENTOS
    # =====================================================

    def atualizar_equipamentos(self):

        if not hasattr(self, "equipamento_labels"):
            return

        estados = {
            "Motor": self.motor,
            "Cooler": self.cooler,
            "Lâmpada": self.lampada
        }

        for nome, estado in estados.items():

            label = self.equipamento_labels.get(nome)

            if label and label.winfo_exists():

                label.configure(
                    text=str(estado),
                    text_color=(
                        VERDE
                        if str(estado).upper() in
                        ["1", "LIGADO", "ON", "TRUE"]
                        else VERMELHO
                    )
                )

    # =====================================================
    # GRÁFICOS
    # =====================================================

    def dados_grafico(self):

        if self.demo:
            dados = self.historico_demo[-30:]
        else:
            dados = self.banco.historico(30)
            dados = dados[::-1]

        temperaturas = [
            float(x["temperatura"])
            for x in dados
        ]

        umidades = [
            float(x["umidade"])
            for x in dados
        ]

        horarios = []

        for indice, item in enumerate(dados, start=1):
            horario = (
                item.get("data_hora")
                or item.get("timestamp")
                or item.get("created_at")
            )

            if isinstance(horario, datetime):
                horario = horario.strftime("%H:%M:%S")
            elif horario:
                horario = str(horario)
                # Se o banco guardar data e hora juntas, mostra só a hora.
                if " " in horario:
                    horario = horario.split(" ")[-1]
                horario = horario[:8]
            else:
                horario = f"Leitura {indice}"

            horarios.append(horario)

        return temperaturas, umidades, horarios

    def configurar_eixo_tempo(self, eixo, horarios):

        if not horarios:
            eixo.set_xlabel("Leituras")
            return

        # Evita que os horários fiquem sobrepostos no gráfico.
        quantidade = len(horarios)
        intervalo = max(1, quantidade // 8)
        posicoes = list(range(0, quantidade, intervalo))

        if quantidade > 1 and posicoes[-1] != quantidade - 1:
            posicoes.append(quantidade - 1)

        eixo.set_xticks(posicoes)
        eixo.set_xticklabels(
            [horarios[i] for i in posicoes],
            rotation=35,
            ha="right",
            fontsize=8
        )
        eixo.set_xlabel("Horário da leitura")

    def atualizar_grafico_inicio(self):

        if not hasattr(self, "ax_inicio"):
            return

        if not self.ax_inicio.get_figure().canvas:
            return

        temperaturas, umidades, horarios = self.dados_grafico()

        self.ax_inicio.clear()

        if temperaturas and umidades:
            leituras = list(range(len(temperaturas)))

            self.ax_inicio.plot(
                leituras,
                temperaturas,
                marker="o",
                markersize=3,
                label="Temperatura (°C)",
                linewidth=2
            )

            self.ax_inicio.plot(
                leituras,
                umidades,
                marker="o",
                markersize=3,
                label="Umidade (%)",
                linewidth=2
            )

            self.configurar_eixo_tempo(self.ax_inicio, horarios)

        self.ax_inicio.set_ylabel("Valor da medição")
        self.ax_inicio.set_title("Temperatura e umidade ao longo do tempo")
        self.ax_inicio.set_facecolor(BRANCO)
        self.ax_inicio.grid(alpha=0.2)
        self.ax_inicio.legend(loc="best")

        self.fig_inicio.tight_layout()
        self.canvas_inicio.draw_idle()

    def atualizar_grafico_monitor(self):

        if not hasattr(self, "canvas_monitor"):
            return

        temperaturas, umidades, horarios = self.dados_grafico()

        self.ax_monitor_temp.clear()
        self.ax_monitor_umid.clear()

        if temperaturas:
            leituras_temp = list(range(len(temperaturas)))
            self.ax_monitor_temp.plot(
                leituras_temp,
                temperaturas,
                marker="o",
                linewidth=2,
                label="Temperatura (°C)"
            )
            self.configurar_eixo_tempo(
                self.ax_monitor_temp,
                horarios
            )

        self.ax_monitor_temp.set_title("Temperatura")
        self.ax_monitor_temp.set_ylabel("Temperatura (°C)")
        self.ax_monitor_temp.grid(alpha=0.2)
        self.ax_monitor_temp.legend(loc="best")

        if umidades:
            leituras_umid = list(range(len(umidades)))
            self.ax_monitor_umid.plot(
                leituras_umid,
                umidades,
                marker="o",
                linewidth=2,
                label="Umidade (%)"
            )
            self.configurar_eixo_tempo(
                self.ax_monitor_umid,
                horarios
            )

        self.ax_monitor_umid.set_title("Umidade do ar")
        self.ax_monitor_umid.set_ylabel("Umidade (%)")
        self.ax_monitor_umid.grid(alpha=0.2)
        self.ax_monitor_umid.legend(loc="best")

        self.fig_monitor.tight_layout()
        self.canvas_monitor.draw_idle()

        if hasattr(self, "monitor_texto"):
            self.monitor_texto.configure(
                text=(
                    f"Temperatura: {self.temperatura:.1f} °C"
                    f"     |     Umidade: {self.umidade:.1f}%"
                )
            )

    # =====================================================
    # EXPORTAÇÃO CSV
    # =====================================================

    def exportar_csv(self):

        if self.demo:
            dados = self.historico_demo
        else:
            dados = self.banco.historico(10000)

        if not dados:
            messagebox.showwarning(
                "Histórico",
                "Não existem dados para exportar."
            )
            return

        caminho = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("Arquivo CSV", "*.csv")],
            initialfile="historico_cafearia.csv"
        )

        if not caminho:
            return

        try:

            campos = [
                "temperatura",
                "umidade",
                "motor",
                "cooler",
                "lampada",
                "data_hora"
            ]

            with open(
                caminho,
                "w",
                newline="",
                encoding="utf-8-sig"
            ) as arquivo:

                escritor = csv.DictWriter(
                    arquivo,
                    fieldnames=campos,
                    extrasaction="ignore",
                    delimiter=";"
                )

                escritor.writeheader()
                escritor.writerows(dados)

            messagebox.showinfo(
                "Exportação",
                "Histórico exportado com sucesso!"
            )

        except Exception as erro:

            messagebox.showerror(
                "Erro",
                str(erro)
            )


# =========================================================
# INICIALIZAÇÃO
# =========================================================

if __name__ == "__main__":

    servidor = Thread(
        target=iniciar_flask,
        daemon=True
    )
    servidor.start()

    janela = CafeAria()
    janela.mainloop()
