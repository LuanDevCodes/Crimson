# Projeto Crimson - Janela principal do aplicativo e ponte de sinais entre threads e interface
# Copyright (C) 2026 LuanDevCodes
# SPDX-License-Identifier: GPL-3.0-or-later

import os               # Biblioteca para interagir com o sistema operacional (navegar entre pastas, verificar se um arquivo existe, criar pastas e ler variáveis)
import json             # Usado para ler a resposta do PyPI com a versão mais recente do yt-dlp
import hashlib          # Confere se o arquivo baixado é idêntico ao publicado (SHA-256)
import glob             # Para manipulação dos caminhos dos arquivos, além de ajudar na exclusão dos arquivos residuais
import threading        # Biblioteca para criar rotinas em segundo plano (evita que a tela trave)
import time             # Controle de intervalos e throttling para manter a UI leve
import re               # Usado para limpar textos gerados pelo yt-dlp
import urllib.request   # Biblioteca nativa para baixar arquivos da internet
import zipfile          # Biblioteca nativa para extrair arquivos compactados
import shutil           # Usado para limpeza segura de pastas temporárias e localização de binários no sistema

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton,
    QFrame, QMessageBox,
    QFileDialog, QMenu
)
from PySide6.QtCore import Qt, QSize, Signal, QObject, QEvent, QStandardPaths, QTimer
from PySide6.QtGui import QIcon, QCursor, QAction, QFont, QFontMetrics

from crimson import VERSAO_APP, TITULO_JANELA
from crimson.config import SISTEMA, EM_FLATPAK, lib_dir, temp_dir, registrar_erro
from crimson.estado import estado
from crimson.temas import TEMAS, VIDRO_TEMAS, aplicar_paleta_global, estilo_lista_dropdown, estilo_desativado, gradiente_plasma
from crimson.aero import SEM_FUNDO, SEM_FUNDO_CARD, vestir_vidro
from crimson.idiomas import DICIONARIO_IDIOMAS, IDIOMAS_DIREITA_ESQUERDA, idiomas_do_menu
from crimson.icones import caminho_icons, carregar_icone_tematico
from crimson.motor import (
    yt_dlp, DownloadPausado, baixar_midia, preparar_motor, encerrar_processos_filhos, erro_disco_cheio, classificar_erro, espaco_livre,
    limpar_temp_antigo, EstimadorTempo, formatar_tempo, extensao_do_formato, FORMATOS_AUDIO, FORMATOS_VIDEO,
    QUALIDADES_AUDIO, QUALIDADES_VIDEO, HA_OUTRA_INSTANCIA, versao_em_numeros
)
from crimson.widgets import ComboBoxModerno, BarraProgressoModerna, LabelProgresso, WidgetFundoCrimson
from crimson.dialogos import (
    DialogoPlataformas, DialogoConfiguracoes, DialogoSequencial, caixa_mensagem, preencher_combo_qualidade
)

# Expressões regulares pré-compiladas para evitar overhead de compilação em loops de alta frequência
RE_ANSI_ESCAPE = re.compile(r'\x1b\[[0-9;]*[mK]')
RE_ESPACO_VELOCIDADE = re.compile(r'(?<=\d)(?=[a-zA-Z])')

def fechar_sem_escolher(caixa):

    # O Qt trata o 'X' e a tecla Esc como um clique no botão de recusar, que nos avisos de disco cheio e de falha ao mover
    # é o "Finalizar" (e ele apaga o download). Este botão invisível recebe o 'X' e o Esc no lugar dele
    botao_fechar = caixa.addButton(QMessageBox.StandardButton.Close)
    botao_fechar.hide()
    caixa.setEscapeButton(botao_fechar)

# --------------------------------------------------------------------------------------------------------------------
# --- Ponte de Sinais Assíncronos (Thread-Safe UI Updates) ---
# --------------------------------------------------------------------------------------------------------------------

class SinaisDownload(QObject):

    """
    No Qt (PySide6), threads em segundo plano não devem alterar widgets diretamente
    Esses sinais enviam os eventos com segurança para a thread principal da interface
    """

    progresso = Signal(float, str)
    etapa_conversao = Signal()
    etapa_download = Signal()
    terminou = Signal(object, object, object)  # (evento do download, função da janela que mostra o resultado, dados dela)

# --------------------------------------------------------------------------------------------------------------------
# --- Janela Principal do Aplicativo ---
# --------------------------------------------------------------------------------------------------------------------

class JanelaCrimson(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(TITULO_JANELA)

        # Só a altura mínima é fixa, a largura mínima fica por conta do layout, que a calcula pelos textos do idioma atual
        # (um 'setMinimumSize' com largura fixa vence o layout e corta o texto dos botões em idiomas de escrita longa)
        # A altura mínima (430) já reserva o espaço da linha de qualidade e da barra de progresso durante o download
        self.setMinimumHeight(430)
        self.resize(670, 440)

        # Último tamanho definido pelo próprio app, se a janela estiver diferente disso, foi o usuário quem redimensionou
        self._tamanho_automatico = self.size()

        # Controle de instâncias para evitar múltiplas janelas abertas simultaneamente
        self.dialogo_plataformas = None
        self.dialogo_config = None

        # Conecta os sinais para comunicação segura entre as threads e a interface
        self.sinais = SinaisDownload()
        self.sinais.progresso.connect(self.set_progresso_ui)
        self.sinais.etapa_conversao.connect(self.bloquear_pausa_na_conversao)
        self.sinais.etapa_download.connect(self.liberar_pausa_no_download)
        self.sinais.terminou.connect(self.ao_terminar)

        # Controle de sincronismo de threads de download
        self._thread_download = None
        self._evento_cancelar_atual = None
        self._thread_encerrar = None  # Encerra o FFmpeg em segundo plano ao excluir um download
        self._thread_preparo = None   # Prepara o yt-dlp quando o primeiro link é colado

        # Controle de taxa de atualização gráfica (throttling para poupar CPU em downloads velozes)
        self._ultimo_update_progresso = 0.0

        # Último valor válido de velocidade (o yt-dlp às vezes informa 'Unknown' no meio do download)
        self._ultima_velocidade = "--"

        # Calcula o tempo restante do download
        self._estimador = EstimadorTempo()

        # Indica que o arquivo atual terminou de baixar e está sendo convertido (usado nas playlists)
        self._em_conversao = False

        # Arquivos já baixados que ainda precisam ser movidos para o destino (usado ao retomar após disco cheio)
        # None = o download ainda não terminou | lista vazia = tudo já foi movido
        self._arquivos_pendentes = None

        # Arquivamento Sequencial: posição do link atual na fila e links que falharam
        self._indice_fila = 0
        self._falhas_fila = []

        # Playlist: erros dos vídeos que não puderam ser baixados e o total de vídeos (para o resumo final)
        self._falhas_playlist = []
        self._total_playlist = 0

        # Vídeos entregues em formato ou tamanho diferente do pedido: os do link atual e a soma de todos os links da fila
        self._ressalvas_atuais = []
        self._ressalvas = []

        # Apaga restos de downloads antigos (ex: de uma queda de energia) que ficaram na pasta temporária
        # Com outra janela do Crimson aberta, não mexe: os arquivos podem ser de um download pausado nela
        if not HA_OUTRA_INSTANCIA:
            limpar_temp_antigo()

        self.configurar_icone_janela()
        self.aplicar_direcao_idioma()
        self.construir_ui()

        # No Windows, a animação do fundo só começa depois de as fontes estarem prontas (veja 'preparar_fontes_configuracoes')
        if os.name == "nt":
            self.widget_central.esperando_fontes = True
        self.aplicar_tema()
        self.centralizar_na_tela()

        # Confere de novo se o conteúdo cabe na janela logo depois de ela aparecer
        # (no Windows, a escala da tela e as fontes só são aplicadas por completo nesse momento)
        QTimer.singleShot(0, self, self.ajustar_tamanho_janela)
        self.iniciar_verificacao_atualizacao()

        # Prepara o yt-dlp quando o primeiro link é colado (veja 'preparar_ao_colar' para ter uma ideia melhor)
        self._motor_preparado = False
        self.entrada_url.textChanged.connect(self.preparar_ao_colar)

        # Prepara as fontes das configurações logo depois de a janela abrir (só no Windows, no Linux isso já é rápido)
        if os.name == "nt":
            QTimer.singleShot(400, self, self.preparar_fontes_configuracoes)

        # O Qt daria o foco do teclado ao primeiro botão (a engrenagem), e a barra de espaço abriria as configurações
        # Aqui o foco começa no fundo da janela, sem nenhum botão selecionado
        self.widget_central.setFocus()

    def preparar_fontes_configuracoes(self):

        # No Windows, a primeira vez que o Qt usa uma lista de fontes ('Segoe UI', 'Ubuntu', 'Arial') ou letras de outros
        # alfabetos, ele monta as fontes reserva (usadas quando falta uma letra na primeira), e isso trava a tela por ~170 ms
        # Medir uma palavra com essa lista obriga o Qt a fazer isso agora, e não no primeiro clique na engrenagem
        QFontMetrics(QFont(["Segoe UI", "Ubuntu", "Arial"])).horizontalAdvance("Crimson")
        idiomas_do_menu()  # Também procura as fontes dos alfabetos raros, para o menu de idiomas não esperar por elas depois

        # A animação do fundo ficou parada até aqui para essa travada não aparecer como um tranco, ela começa depois (esse flick estava me deixando doido)
        self.widget_central.esperando_fontes = False
        self.widget_central.sincronizar_tema()

    def configurar_icone_janela(self):
        arquivos_icone = glob.glob(os.path.join(caminho_icons, "*Crimson*.png"))
        if arquivos_icone:
            self.setWindowIcon(QIcon(arquivos_icone[0]))

    def centralizar_na_tela(self):

        # O QGuiApplication.primaryScreen() já identifica o monitor principal de forma nativa no Windows e Linux (X11/Wayland)
        tela = QApplication.primaryScreen()
        if tela:
            geometria_disponivel = tela.availableGeometry()
            pos_x = geometria_disponivel.x() + (geometria_disponivel.width() - self.width()) // 2
            pos_y = geometria_disponivel.y() + (geometria_disponivel.height() - self.height()) // 2
            
            # Em telas muito baixas, a conta daria uma posição acima do topo, e a barra de título ficaria fora da tela
            self.move(max(pos_x, geometria_disponivel.x()), max(pos_y, geometria_disponivel.y()))

    def construir_ui(self):
        self.widget_central = WidgetFundoCrimson(self)
        self.setCentralWidget(self.widget_central)

        layout_raiz = QVBoxLayout(self.widget_central)
        layout_raiz.setContentsMargins(26, 20, 26, 20)
        layout_raiz.setSpacing(14)

        # ------------------------------------------------------------------
        # --- Conteúdo Principal da Interface ---
        self.container_principal = QWidget()
        layout_principal = QVBoxLayout(self.container_principal)
        layout_principal.setContentsMargins(0, 0, 0, 0)
        layout_principal.setSpacing(14)

        # Barra Superior (Configurações | Instrução | Plataformas)
        layout_topo = QHBoxLayout()
        layout_topo.setContentsMargins(0, 0, 0, 0)
        layout_topo.setSpacing(10)  # Distância fixa entre os itens da barra (deixa os dois botões da direita próximos)

        self.botao_config = QPushButton()
        self.botao_config.setObjectName("botaoIconeTopo")
        self.botao_config.setFixedSize(40, 40)
        self.botao_config.setIconSize(QSize(26, 26))
        self.botao_config.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.botao_config.clicked.connect(self.abrir_configuracoes)
        layout_topo.addWidget(self.botao_config)

        self.label_instrucao = QLabel(DICIONARIO_IDIOMAS["instrucao_ready"][estado.idioma_atual])
        self.label_instrucao.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label_instrucao.setObjectName("labelInstrucao")

        # Espaço do mesmo tamanho do botão de fila mais o vão até o "?" (40 + 10), para o título continuar
        # centralizado com 2 botões à direita (o Qt não coloca o espaçamento da barra ao redor deste espaço vazio)
        layout_topo.addSpacing(50)
        layout_topo.addWidget(self.label_instrucao, stretch=1)

        # Botão do Arquivamento Sequencial (fila de links), ao lado do botão de plataformas
        self.botao_sequencial = QPushButton()
        self.botao_sequencial.setObjectName("botaoIconeTopo")
        self.botao_sequencial.setFixedSize(40, 40)
        self.botao_sequencial.setIconSize(QSize(24, 24))
        self.botao_sequencial.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.botao_sequencial.clicked.connect(self.abrir_sequencial)
        layout_topo.addWidget(self.botao_sequencial)

        self.botao_plataformas = QPushButton()
        self.botao_plataformas.setObjectName("botaoIconeTopo")
        self.botao_plataformas.setFixedSize(40, 40)
        self.botao_plataformas.setIconSize(QSize(26, 26))
        self.botao_plataformas.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.botao_plataformas.clicked.connect(self.abrir_plataformas)
        layout_topo.addWidget(self.botao_plataformas)

        layout_principal.addLayout(layout_topo)

        # Campo de Entrada da URL
        self.entrada_url = QLineEdit()
        self.entrada_url.setObjectName("entradaUrl")
        self.entrada_url.setFixedHeight(44)
        self.entrada_url.setMinimumWidth(588)  # Mantém a janela com pelo menos 640 px (588 + 26 de margem em cada lado)
        self.entrada_url.setPlaceholderText(DICIONARIO_IDIOMAS["placeholder_url"][estado.idioma_atual])
        self.entrada_url.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.entrada_url.customContextMenuRequested.connect(self.exibir_menu_contexto)
        layout_principal.addWidget(self.entrada_url)

        # Seção de Cards (Áudio e Vídeo lado a lado)
        self.container_acoes = QWidget()
        layout_cards = QHBoxLayout(self.container_acoes)
        layout_cards.setContentsMargins(0, 2, 0, 2)
        layout_cards.setSpacing(18)

        # Card de Áudio
        self.card_audio = QFrame()
        self.card_audio.setObjectName("cardAcao")
        layout_card_audio = QVBoxLayout(self.card_audio)
        layout_card_audio.setContentsMargins(16, 14, 16, 16)
        layout_card_audio.setSpacing(10)

        self.lbl_card_audio = QLabel(DICIONARIO_IDIOMAS["titulo_card_audio"][estado.idioma_atual])
        self.lbl_card_audio.setObjectName("tituloCard")
        layout_card_audio.addWidget(self.lbl_card_audio)

        linha_audio = QHBoxLayout()
        linha_audio.setSpacing(10)

        self.dropdown_audio = ComboBoxModerno()
        self.dropdown_audio.setObjectName("dropdownAudio")
        self.dropdown_audio.addItems(FORMATOS_AUDIO)
        self.dropdown_audio.setMaxVisibleItems(5)  # Mostra 5 e rola o resto, para a lista não sair da janela
        self.dropdown_audio.setFixedHeight(38)
        self.dropdown_audio.setFixedWidth(106)
        self.dropdown_audio.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        linha_audio.addWidget(self.dropdown_audio)

        self.botao_baixar_audio = QPushButton(DICIONARIO_IDIOMAS["cor_botao_audio"][estado.idioma_atual])
        self.botao_baixar_audio.setObjectName("botaoAudio")
        self.botao_baixar_audio.setFixedHeight(38)
        self.botao_baixar_audio.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.botao_baixar_audio.clicked.connect(lambda: self.iniciar_download('audio'))
        linha_audio.addWidget(self.botao_baixar_audio, stretch=1)

        layout_card_audio.addLayout(linha_audio)

        # Linha de qualidade do áudio (reaproveita o visual do dropdown de formato pelo mesmo objectName)
        linha_qual_audio = QHBoxLayout()
        linha_qual_audio.setSpacing(10)
        self.lbl_qualidade_audio = QLabel()
        self.lbl_qualidade_audio.setObjectName("labelQualidade")
        linha_qual_audio.addWidget(self.lbl_qualidade_audio)
        self.dropdown_qualidade_audio = ComboBoxModerno()
        self.dropdown_qualidade_audio.setObjectName("dropdownAudio")
        self.dropdown_qualidade_audio.setFixedHeight(34)
        self.dropdown_qualidade_audio.setMaxVisibleItems(4)  # Lista curta, com barra de rolagem, para não sair da janela
        self.dropdown_qualidade_audio.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        linha_qual_audio.addWidget(self.dropdown_qualidade_audio, stretch=1)
        layout_card_audio.addLayout(linha_qual_audio)

        layout_cards.addWidget(self.card_audio, stretch=1)

        # Card de Vídeo
        self.card_video = QFrame()
        self.card_video.setObjectName("cardAcao")
        layout_card_video = QVBoxLayout(self.card_video)
        layout_card_video.setContentsMargins(16, 14, 16, 16)
        layout_card_video.setSpacing(10)

        self.lbl_card_video = QLabel(DICIONARIO_IDIOMAS["titulo_card_video"][estado.idioma_atual])
        self.lbl_card_video.setObjectName("tituloCard")
        layout_card_video.addWidget(self.lbl_card_video)

        linha_video = QHBoxLayout()
        linha_video.setSpacing(10)

        self.dropdown_video = ComboBoxModerno()
        self.dropdown_video.setObjectName("dropdownVideo")
        self.dropdown_video.addItems(FORMATOS_VIDEO)
        self.dropdown_video.currentTextChanged.connect(self.atualizar_dropdowns_qualidade)  # O GIF bloqueia a qualidade
        self.dropdown_video.setFixedHeight(38)
        self.dropdown_video.setFixedWidth(106)
        self.dropdown_video.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        linha_video.addWidget(self.dropdown_video)

        self.botao_baixar_video = QPushButton(DICIONARIO_IDIOMAS["cor_botao_video"][estado.idioma_atual])
        self.botao_baixar_video.setObjectName("botaoVideo")
        self.botao_baixar_video.setFixedHeight(38)
        self.botao_baixar_video.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.botao_baixar_video.clicked.connect(lambda: self.iniciar_download('video'))
        linha_video.addWidget(self.botao_baixar_video, stretch=1)

        layout_card_video.addLayout(linha_video)

        # Linha de qualidade do vídeo (altura máxima da imagem)
        linha_qual_video = QHBoxLayout()
        linha_qual_video.setSpacing(10)
        self.lbl_qualidade_video = QLabel()
        self.lbl_qualidade_video.setObjectName("labelQualidade")
        linha_qual_video.addWidget(self.lbl_qualidade_video)
        self.dropdown_qualidade_video = ComboBoxModerno()
        self.dropdown_qualidade_video.setObjectName("dropdownVideo")
        self.dropdown_qualidade_video.setFixedHeight(34)
        self.dropdown_qualidade_video.setMaxVisibleItems(4)  # 7 opções não cabem abaixo do card: mostra 4 e rola o resto
        self.dropdown_qualidade_video.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        linha_qual_video.addWidget(self.dropdown_qualidade_video, stretch=1)
        layout_card_video.addLayout(linha_qual_video)

        layout_cards.addWidget(self.card_video, stretch=1)

        # Preenche os dropdowns de qualidade conforme o que foi definido nas configurações
        self.atualizar_dropdowns_qualidade()

        layout_principal.addWidget(self.container_acoes)

        # Barra de Progresso e Status do Download
        self.container_progresso = QWidget()
        layout_progresso = QVBoxLayout(self.container_progresso)
        layout_progresso.setContentsMargins(0, 2, 0, 0)
        layout_progresso.setSpacing(6)

        self.barra_progresso = BarraProgressoModerna()
        self.barra_progresso.setObjectName("barraProgresso")
        self.barra_progresso.setRange(0, 100)
        self.barra_progresso.setValue(0)
        self.barra_progresso.setFixedHeight(18)
        self.barra_progresso.setTextVisible(False)
        layout_progresso.addWidget(self.barra_progresso)

        self.label_progresso = LabelProgresso("")
        self.label_progresso.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label_progresso.setObjectName("labelProgresso")
        layout_progresso.addWidget(self.label_progresso)

        self.container_progresso.hide()
        layout_principal.addWidget(self.container_progresso)

        layout_principal.addStretch(1)

        # Controles de Execução (Pausar, Continuar, Excluir)
        self.frame_controles = QFrame()
        self.frame_controles.setObjectName("cardControles")
        layout_controles = QHBoxLayout(self.frame_controles)
        layout_controles.setContentsMargins(18, 6, 18, 6)
        layout_controles.setSpacing(24)

        self.botao_pausar = QPushButton()
        self.botao_pausar.setObjectName("botaoControle")
        self.botao_pausar.setFixedSize(44, 44)
        self.botao_pausar.setIconSize(QSize(28, 28))
        self.botao_pausar.setEnabled(False)
        self.botao_pausar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.botao_pausar.clicked.connect(self.acionar_pausa)
        layout_controles.addWidget(self.botao_pausar)

        self.botao_continuar = QPushButton()
        self.botao_continuar.setObjectName("botaoControle")
        self.botao_continuar.setFixedSize(44, 44)
        self.botao_continuar.setIconSize(QSize(28, 28))
        self.botao_continuar.setEnabled(False)
        self.botao_continuar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.botao_continuar.clicked.connect(self.acionar_retomar)
        layout_controles.addWidget(self.botao_continuar)

        self.botao_excluir = QPushButton()
        self.botao_excluir.setObjectName("botaoControle")
        self.botao_excluir.setFixedSize(44, 44)
        self.botao_excluir.setIconSize(QSize(28, 28))
        self.botao_excluir.setEnabled(False)
        self.botao_excluir.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.botao_excluir.clicked.connect(self.acionar_excluir)
        layout_controles.addWidget(self.botao_excluir)

        layout_principal.addWidget(self.frame_controles, alignment=Qt.AlignmentFlag.AlignCenter)

        layout_raiz.addWidget(self.container_principal)
        self.atualizar_nomes_acessiveis()

    # ------------------------------------------------------------------
    # --- Menu de Contexto (Botão Direito na Barra de URL) ---
    def exibir_menu_contexto(self, posicao):
        if self.entrada_url.isReadOnly():
            return

        menu = QMenu(self)
        menu.setWindowFlags(menu.windowFlags() | Qt.WindowType.FramelessWindowHint | Qt.WindowType.NoDropShadowWindowHint)
        menu.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        acao_colar = QAction(DICIONARIO_IDIOMAS["menu_colar"][estado.idioma_atual], menu)
        acao_colar.triggered.connect(self.entrada_url.paste)
        menu.addAction(acao_colar)

        acao_apagar = QAction(DICIONARIO_IDIOMAS["menu_apagar"][estado.idioma_atual], menu)
        acao_apagar.triggered.connect(self.apagar_texto_url)
        menu.addAction(acao_apagar)

        menu.exec(self.entrada_url.mapToGlobal(posicao))
        menu.deleteLater()  # Depois de fechado, apaga o menu da memória (senão cada clique deixaria um guardado)

    def preparar_ao_colar(self):

        # Entre colar o link e clicar em "baixar" sobra um tempinho, o Crimson aproveita para deixar o yt-dlp pronto em segundo plano
        # (fazer isso logo ao abrir o app deixaria os primeiros cliques mais lentos, o que me incomodava profundamente)
        if not self._motor_preparado:
            self._motor_preparado = True  # Só na primeira vez
            self._thread_preparo = threading.Thread(target=preparar_motor, daemon=True)
            self._thread_preparo.start()

    def apagar_texto_url(self):
        if self.entrada_url.hasSelectedText():
            self.entrada_url.del_()
        else:
            self.entrada_url.clear()

    # ------------------------------------------------------------------
    # --- Atualização de Ícones de Controle (Ativo / Inativo) ---
    def atualizar_icones_controles(self):
        cor_icone = TEMAS[estado.tema_atual]["cor_do_texto"]

        op_pausa = 1.0 if self.botao_pausar.isEnabled() else 0.28
        op_cont = 1.0 if self.botao_continuar.isEnabled() else 0.28
        op_excl = 1.0 if self.botao_excluir.isEnabled() else 0.28

        self.botao_pausar.setIcon(carregar_icone_tematico("pausa.png", cor_hex=cor_icone, opacidade=op_pausa))
        self.botao_continuar.setIcon(carregar_icone_tematico("continuar.png", cor_hex=cor_icone, opacidade=op_cont))
        self.botao_excluir.setIcon(carregar_icone_tematico("excluir.png", cor_hex=cor_icone, opacidade=op_excl))

        self.botao_config.setIcon(carregar_icone_tematico("configuracoes.png", cor_hex=cor_icone, opacidade=0.95))
        self.botao_plataformas.setIcon(carregar_icone_tematico("duvidas.png", cor_hex=cor_icone, opacidade=0.95))
        self.botao_sequencial.setIcon(carregar_icone_tematico("text.png", cor_hex=cor_icone, opacidade=0.95))

    # ------------------------------------------------------------------
    # --- Internacionalização e Temas ---
    def aplicar_direcao_idioma(self):
        # Árabe, persa e urdu são escritos da direita para a esquerda: nesses idiomas a tela inteira é espelhada
        # (o QApplication repassa a direção para todas as janelas abertas, inclusive as de configurações)
        if estado.idioma_atual in IDIOMAS_DIREITA_ESQUERDA:
            QApplication.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        else:
            QApplication.setLayoutDirection(Qt.LayoutDirection.LeftToRight)

    def atualizar_idioma_ui(self):
        self.aplicar_direcao_idioma()
        self.label_instrucao.setText(DICIONARIO_IDIOMAS["instrucao_ready"][estado.idioma_atual])
        self.entrada_url.setPlaceholderText(DICIONARIO_IDIOMAS["placeholder_url"][estado.idioma_atual])
        self.lbl_card_audio.setText(DICIONARIO_IDIOMAS["titulo_card_audio"][estado.idioma_atual])
        self.lbl_card_video.setText(DICIONARIO_IDIOMAS["titulo_card_video"][estado.idioma_atual])

        self.botao_baixar_audio.setText(DICIONARIO_IDIOMAS["cor_botao_audio"][estado.idioma_atual])
        self.botao_baixar_video.setText(DICIONARIO_IDIOMAS["cor_botao_video"][estado.idioma_atual])

        # Com um download em andamento, o botão que o iniciou continua mostrando "Preparando...", já no idioma novo
        if estado.estado_download != "parado":
            botao_ativo = self.botao_baixar_audio if estado.tipo_atual == 'audio' else self.botao_baixar_video
            botao_ativo.setText(DICIONARIO_IDIOMAS["btn_baixar_inativo"][estado.idioma_atual])

        self.atualizar_dropdowns_qualidade()
        self.atualizar_nomes_acessiveis()
        if estado.fila_urls:
            self.atualizar_modo_sequencial()  # Reescreve o aviso da barra de URL no idioma novo

        if self.dialogo_plataformas and self.dialogo_plataformas.isVisible():
            self.dialogo_plataformas.atualizar_textos_e_tema()

    def atualizar_nomes_acessiveis(self):

        # Os botões só com ícone não têm texto, então este nome é o que os leitores de tela falam ao chegar neles
        # A engrenagem usa os nomes das três abas que ela abre (ex: "Sistema, Avançado, Sobre")
        abas = [DICIONARIO_IDIOMAS[chave][estado.idioma_atual] for chave in ("aba_sistema", "aba_avancado", "aba_sobre")]
        self.botao_config.setAccessibleName(", ".join(abas))
        self.botao_sequencial.setAccessibleName(DICIONARIO_IDIOMAS["seq_titulo"][estado.idioma_atual])
        self.botao_sequencial.setToolTip(DICIONARIO_IDIOMAS["seq_titulo"][estado.idioma_atual])
        self.entrada_url.setAccessibleName(DICIONARIO_IDIOMAS["instrucao_ready"][estado.idioma_atual])
        self.botao_plataformas.setAccessibleName(DICIONARIO_IDIOMAS["plataformas_titulo"][estado.idioma_atual])
        self.botao_pausar.setAccessibleName(DICIONARIO_IDIOMAS["btn_pausar"][estado.idioma_atual])
        self.botao_continuar.setAccessibleName(DICIONARIO_IDIOMAS["btn_continuar"][estado.idioma_atual])
        self.botao_excluir.setAccessibleName(DICIONARIO_IDIOMAS["msg_excluir_titulo"][estado.idioma_atual])

    def atualizar_dropdowns_qualidade(self):

        """
        Preenche os dropdowns de qualidade da tela inicial no idioma atual
        -> Configuração "livre": o usuário escolhe aqui a cada download (mantendo a escolha que já estava feita)
        -> Qualidade fixada nas configurações: o dropdown mostra esse valor, mas fica travado
        """

        self.lbl_qualidade_audio.setText(DICIONARIO_IDIOMAS["lbl_qualidade"][estado.idioma_atual])
        self.lbl_qualidade_video.setText(DICIONARIO_IDIOMAS["lbl_qualidade"][estado.idioma_atual])

        for combo, valores, tipo, valor_config in (
            (self.dropdown_qualidade_audio, QUALIDADES_AUDIO, "audio", estado.qualidade_audio),
            (self.dropdown_qualidade_video, QUALIDADES_VIDEO, "video", estado.qualidade_video),
        ):
            fixada = valor_config != "livre"
            valor = valor_config if fixada else (combo.currentData() or "melhor")
            preencher_combo_qualidade(combo, valores, tipo, valor)

            # Só fica clicável quando a qualidade é livre e não há download em andamento
            # O GIF tem tamanho fixo (veja 'CriarGifPP' no motor.py), então com ele a qualidade do vídeo também trava
            gif = tipo == "video" and self.dropdown_video.currentText() == "gif"
            combo.setEnabled(not fixada and not gif and estado.estado_download == "parado")

    def aplicar_tema(self):
        cor = TEMAS[estado.tema_atual]
        aplicar_paleta_global(cor)  # Garante que pop-ups e diálogos sigam o tema (e não o tema do sistema)
        self.widget_central.sincronizar_tema()
        self.atualizar_icones_controles()
        self.dropdown_audio.update()
        self.dropdown_video.update()
        self.barra_progresso.update()

        if estado.tema_atual == "Frutiger Aero":
            # Aqui os widgets só definem texto e espaçamento: o fundo fica transparente, pois o vidro é pintado pelo 'aero.py'
            estilo_card = SEM_FUNDO_CARD
            estilo_card_ctrl = SEM_FUNDO_CARD
            estilo_btn_topo = SEM_FUNDO
            estilo_btn_topo_hover = SEM_FUNDO
            estilo_url = f"""
                {SEM_FUNDO}
                color: {cor["cor_texto_caixa_de_pesquisa"]};
                placeholder-text-color: {cor["cor_texto_secundario"]};
                padding: 0px 16px;
                font-size: 14px;
                font-weight: 500;
                selection-background-color: {cor["cor_botao_audio"]};
                selection-color: {cor["cor_fonte_botoes"]};
            """
            estilo_url_focus = SEM_FUNDO
            estilo_dropdown_audio = f"""
                {SEM_FUNDO}
                color: {cor["cor_fonte_botoes"]};
                padding: 4px 24px 4px 10px;
                font-size: 12px;
                font-weight: bold;
            """
            estilo_dropdown_audio_hover = SEM_FUNDO
            estilo_dropdown_video = estilo_dropdown_audio
            estilo_dropdown_video_hover = SEM_FUNDO
            estilo_btn_video = f"""
                {SEM_FUNDO}
                color: {cor["cor_fonte_botoes"]};
                padding: 6px 14px;
                font-size: 13px;
                font-weight: bold;
            """
            estilo_btn_video_hover = SEM_FUNDO
            estilo_btn_audio = estilo_btn_video
            estilo_btn_audio_hover = SEM_FUNDO
            estilo_menu = """
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba(240, 250, 255, 0.96), stop:0.5 rgba(220, 244, 255, 0.92), stop:1 rgba(200, 238, 255, 0.96));
                border: 1.5px solid rgba(135, 200, 245, 0.90);
                border-radius: 10px;
                padding: 5px;
            """
            estilo_menu_item = """
                color: #062A4A;
                padding: 7px 22px;
                border-radius: 6px;
                font-size: 13px;
                font-weight: 500;
            """
            estilo_menu_hover = """
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #DDF0FD, stop:0.48 #99D1F8, stop:0.52 #55B2F3, stop:1 #74C0F5);
                color: #062A4A;
            """
        elif estado.tema_atual == "Platinum Disc":
            # Estilo metálico em platina escovada, bordas em cromo e reflexos de alto contraste
            estilo_card = """
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba(46, 54, 68, 0.90), stop:0.5 rgba(34, 40, 52, 0.84), stop:1 rgba(24, 28, 38, 0.92));
                border: 1px solid rgba(162, 185, 215, 0.85);
                border-radius: 14px;
            """
            estilo_card_ctrl = """
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba(46, 54, 68, 0.90), stop:0.5 rgba(34, 40, 52, 0.84), stop:1 rgba(24, 28, 38, 0.92));
                border: 1px solid rgba(162, 185, 215, 0.85);
                border-radius: 14px;
            """
            estilo_btn_topo = """
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #424B5A, stop:0.48 #2E3542, stop:0.52 #222832, stop:1 #2D3442);
                border: 1px solid #7D8FAD;
                border-radius: 12px;
            """
            estilo_btn_topo_hover = """
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #566377, stop:0.48 #3D4759, stop:0.52 #303947, stop:1 #3F4B5E);
                border: 1px solid #A3B8D6;
            """
            estilo_url = """
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba(22, 26, 33, 0.92), stop:0.5 rgba(28, 33, 42, 0.90), stop:1 rgba(34, 40, 52, 0.94));
                color: #F8FAFC;
                border: 1.5px solid #64748B;
                border-radius: 11px;
                padding: 0px 16px;
                font-size: 14px;
                font-weight: 500;
                selection-background-color: #6382A8;
                selection-color: #FFFFFF;
            """
            estilo_url_focus = "border: 1.5px solid #94A3B8;"
            estilo_dropdown_audio = """
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #647796, stop:0.48 #485975, stop:0.52 #37465F, stop:1 #435470);
                color: #FFFFFF;
                border: 1px solid #8FA3BF;
                border-radius: 9px;
                padding: 4px 24px 4px 10px;
                font-size: 12px;
                font-weight: bold;
            """
            estilo_dropdown_audio_hover = """
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #788EAF, stop:0.48 #586C8C, stop:0.52 #455776, stop:1 #536886);
                border: 1px solid #B0C4DE;
            """
            estilo_dropdown_video = """
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #7592B8, stop:0.48 #547298, stop:0.52 #405C80, stop:1 #4D6B90);
                color: #FFFFFF;
                border: 1px solid #A2B9D7;
                border-radius: 9px;
                padding: 4px 24px 4px 10px;
                font-size: 12px;
                font-weight: bold;
            """
            estilo_dropdown_video_hover = """
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #8BA7CE, stop:0.48 #6584AB, stop:0.52 #4F6F94, stop:1 #6080A5);
                border: 1px solid #C4D7F0;
            """
            estilo_btn_video = """
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #7592B8, stop:0.48 #547298, stop:0.52 #405C80, stop:1 #4D6B90);
                color: #FFFFFF;
                border: 1px solid #A2B9D7;
                border-radius: 9px;
                padding: 6px 14px;
                font-size: 13px;
                font-weight: bold;
            """
            estilo_btn_video_hover = """
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #8BA7CE, stop:0.48 #6584AB, stop:0.52 #4F6F94, stop:1 #6080A5);
                border: 1px solid #C4D7F0;
            """
            estilo_btn_audio = """
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #647796, stop:0.48 #485975, stop:0.52 #37465F, stop:1 #435470);
                color: #FFFFFF;
                border: 1px solid #8FA3BF;
                border-radius: 9px;
                padding: 6px 14px;
                font-size: 13px;
                font-weight: bold;
            """
            estilo_btn_audio_hover = """
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #788EAF, stop:0.48 #586C8C, stop:0.52 #455776, stop:1 #536886);
                border: 1px solid #B0C4DE;
            """
            estilo_barra = """
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #1A1E26, stop:0.5 #282E3A, stop:1 #1A1E26);
                border: 1.5px solid #64748B;
                border-radius: 9px;
            """
            estilo_barra_chunk = """
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #E2E8F0, stop:0.2 #94A3B8, stop:0.5 #64748B, stop:0.52 #475569, stop:1 #708CAE);
                border-radius: 7px;
            """
            estilo_menu = """
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba(46, 54, 68, 0.96), stop:0.5 rgba(34, 40, 52, 0.92), stop:1 rgba(24, 28, 38, 0.96));
                border: 1.5px solid rgba(162, 185, 215, 0.85);
                border-radius: 10px;
                padding: 5px;
            """
            estilo_menu_item = """
                color: #F0F4F8;
                padding: 7px 22px;
                border-radius: 6px;
                font-size: 13px;
                font-weight: 500;
            """
            estilo_menu_hover = """
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #566377, stop:0.48 #3D4759, stop:0.52 #303947, stop:1 #3F4B5E);
                color: #FFFFFF;
                border: 1px solid rgba(162, 185, 215, 0.70);
            """
        elif estado.tema_atual in VIDRO_TEMAS:
            
            # Temas de vidro (Star Hunter e Komoki), painéis translúcidos com borda uniforme, a cena aparece por trás
            # As cores de cada tema ficam em VIDRO_TEMAS (temas.py)
            vidro = VIDRO_TEMAS[estado.tema_atual]
            vidro_card = f"""
                {vidro["painel"]}
                border-radius: 14px;
            """
            estilo_card = vidro_card
            estilo_card_ctrl = vidro_card
            estilo_btn_topo = f"""
                {vidro["botao_topo"]}
                border-radius: 12px;
            """
            estilo_btn_topo_hover = f"""
                {vidro["botao_topo_hover"]}
                border: 1px solid {vidro["destaque"]};
            """
            estilo_url = f"""
                background: {vidro["campo"]};
                color: {cor["cor_texto_caixa_de_pesquisa"]};
                border: 1.5px solid {vidro["campo_borda"]};
                border-radius: 11px;
                padding: 0px 16px;
                font-size: 14px;
                font-weight: 500;
                selection-background-color: {vidro["selecao"]};
                selection-color: {cor["cor_fonte_botoes"]};
            """
            estilo_url_focus = f"border: 1.5px solid {vidro['destaque']};"

            # Botões em "bolha de vidro" com duas cores (áudio e vídeo), a borda acende com a cor de destaque no hover
            bolha_audio = vidro["bolha_1"]
            bolha_audio_hover = vidro["bolha_1_hover"]
            bolha_video = vidro["bolha_2"]
            bolha_video_hover = vidro["bolha_2_hover"]
            borda_bolha = f"border: 1px solid {vidro['borda_bolha']};"
            borda_bolha_hover = f"border: 1px solid {vidro['destaque']};"

            estilo_dropdown_audio = f"""
                {bolha_audio}
                color: {cor["cor_fonte_botoes"]};
                {borda_bolha}
                border-radius: 9px;
                padding: 4px 24px 4px 10px;
                font-size: 12px;
                font-weight: bold;
            """
            estilo_dropdown_audio_hover = bolha_audio_hover + borda_bolha_hover
            estilo_dropdown_video = f"""
                {bolha_video}
                color: {cor["cor_fonte_botoes"]};
                {borda_bolha}
                border-radius: 9px;
                padding: 4px 24px 4px 10px;
                font-size: 12px;
                font-weight: bold;
            """
            estilo_dropdown_video_hover = bolha_video_hover + borda_bolha_hover
            estilo_btn_audio = f"""
                {bolha_audio}
                color: {cor["cor_fonte_botoes"]};
                {borda_bolha}
                border-radius: 9px;
                padding: 6px 14px;
                font-size: 13px;
                font-weight: bold;
            """
            estilo_btn_audio_hover = bolha_audio_hover + borda_bolha_hover
            estilo_btn_video = f"""
                {bolha_video}
                color: {cor["cor_fonte_botoes"]};
                {borda_bolha}
                border-radius: 9px;
                padding: 6px 14px;
                font-size: 13px;
                font-weight: bold;
            """
            estilo_btn_video_hover = bolha_video_hover + borda_bolha_hover
            estilo_barra = f"""
                background: {vidro["campo"]};
                border: 1.2px solid {vidro["campo_borda"]};
                border-radius: 9px;
            """
            estilo_barra_chunk = f"""
                background: {gradiente_plasma(vidro["plasma"])};
                border-radius: 7px;
            """
            # O menu é uma janelinha separada: fica quase opaco, pois por trás dele está a área de trabalho, não a cena
            estilo_menu = f"""
                {vidro["menu"]}
                border-radius: 10px;
                padding: 5px;
            """
            estilo_menu_item = f"""
                color: {cor["cor_do_texto"]};
                padding: 7px 22px;
                border-radius: 6px;
                font-size: 13px;
                font-weight: 500;
            """
            estilo_menu_hover = f"""
                background: {vidro["menu_hover"]};
                color: {cor["cor_fonte_botoes"]};
            """
        else:
            hover_bg_menu = cor["cor_botao_audio"] if estado.tema_atual in ("Dark", "Matcha") else cor["cor_botao_video"]
            estilo_menu = f"background-color: {cor['cor_card']}; border: 1.5px solid {cor['cor_borda_card']}; border-radius: 10px; padding: 5px;"
            estilo_menu_item = f"color: {cor['cor_do_texto']}; padding: 7px 22px; border-radius: 6px; font-size: 13px; font-weight: 500;"
            estilo_menu_hover = f"background-color: {hover_bg_menu}; color: {cor['cor_fonte_botoes']};"
            estilo_card = f"background-color: {cor['cor_card']}; border: 1px solid {cor['cor_borda_card']}; border-radius: 14px;"
            estilo_card_ctrl = f"background-color: {cor['cor_card']}; border: 1px solid {cor['cor_borda_card']}; border-radius: 14px;"
            estilo_btn_topo = f"background-color: {cor['cor_card']}; border: 1px solid {cor['cor_borda_card']}; border-radius: 10px;"
            estilo_btn_topo_hover = f"background-color: {cor['cor_do_hover_dropdown']};"
            estilo_url = f"background-color: {cor['cor_barra_de_pesquisa']}; color: {cor['cor_texto_caixa_de_pesquisa']}; border: 1.5px solid {cor['cor_borda_card']}; border-radius: 11px; padding: 0px 16px; font-size: 14px; selection-background-color: {cor['cor_botao_video']}; selection-color: {cor['cor_fonte_botoes']};"
            estilo_url_focus = f"border: 1.5px solid {cor['cor_botao_video']};"
            estilo_dropdown_audio = f"background-color: {cor['cor_botao_audio']}; color: {cor['cor_fonte_botoes']}; border: 1px solid {cor['cor_da_borda_botao_audio']}; border-radius: 9px; padding: 4px 24px 4px 10px; font-size: 12px; font-weight: bold;"
            estilo_dropdown_audio_hover = f"background-color: {cor['cor_botao_audio_hover']};"
            estilo_dropdown_video = f"background-color: {cor['cor_botao_video']}; color: {cor['cor_fonte_botoes']}; border: 1px solid {cor['cor_da_borda_botao_video']}; border-radius: 9px; padding: 4px 24px 4px 10px; font-size: 12px; font-weight: bold;"
            estilo_dropdown_video_hover = f"background-color: {cor['cor_botao_video_hover']};"
            estilo_btn_video = f"""
                background-color: {cor['cor_botao_video']};
                color: {cor['cor_fonte_botoes']};
                border: 1px solid {cor['cor_da_borda_botao_video']};
                border-radius: 9px;
                padding: 6px 14px;
                font-size: 13px;
                font-weight: bold;
            """
            estilo_btn_video_hover = f"background-color: {cor['cor_botao_video_hover']};"
            estilo_btn_audio = f"""
                background-color: {cor['cor_botao_audio']};
                color: {cor['cor_fonte_botoes']};
                border: 1px solid {cor['cor_da_borda_botao_audio']};
                border-radius: 9px;
                padding: 6px 14px;
                font-size: 13px;
                font-weight: bold;
            """
            estilo_btn_audio_hover = f"background-color: {cor['cor_botao_audio_hover']};"
            estilo_barra = f"background-color: {cor['cor_progresso_fundo']}; border: 1px solid {cor['cor_borda_card']}; border-radius: 9px;"
            estilo_barra_chunk = f"background-color: {cor['cor_progresso_barra']}; border-radius: 7px;"

        folha_estilo = f"""
            QMainWindow {{
                background-color: {cor["cor_fundo_janela"]};
                font-family: 'Segoe UI', 'Ubuntu', 'Arial', sans-serif;
            }}
            WidgetFundoCrimson {{
                background: transparent;
            }}
            QLabel {{
                background: transparent;
            }}
            QLabel#labelInstrucao {{
                color: {cor["cor_do_texto"]};
                font-size: 16px;
                font-weight: bold;
            }}
            QPushButton#botaoIconeTopo {{
                {estilo_btn_topo}
            }}
            QPushButton#botaoIconeTopo:hover {{
                {estilo_btn_topo_hover}
            }}
            QLineEdit#entradaUrl {{
                {estilo_url}
            }}
            QLineEdit#entradaUrl:focus {{
                {estilo_url_focus}
            }}
            QFrame#cardAcao {{
                {estilo_card}
            }}
            QLabel#tituloCard {{
                color: {cor["cor_texto_secundario"]};
                font-size: 11px;
                font-weight: bold;
                letter-spacing: 1px;
            }}
            QLabel#labelQualidade {{
                color: {cor["cor_texto_secundario"]};
                font-size: 12px;
                font-weight: bold;
            }}
            QComboBox#dropdownAudio {{
                {estilo_dropdown_audio}
            }}
            QComboBox#dropdownAudio:hover {{
                {estilo_dropdown_audio_hover}
            }}
            QComboBox#dropdownVideo {{
                {estilo_dropdown_video}
            }}
            QComboBox#dropdownVideo:hover {{
                {estilo_dropdown_video_hover}
            }}
            QComboBox::drop-down {{
                border: none;
                width: 24px;
            }}
            QComboBox::down-arrow {{
                image: none;
            }}
            {estilo_lista_dropdown(cor)}
            QPushButton#botaoAudio {{
                {estilo_btn_audio}
            }}
            QPushButton#botaoAudio:hover:enabled {{
                {estilo_btn_audio_hover}
            }}
            QPushButton#botaoVideo {{
                {estilo_btn_video}
            }}
            QPushButton#botaoVideo:hover:enabled {{
                {estilo_btn_video_hover}
            }}
            QPushButton#botaoAudio:disabled, QPushButton#botaoVideo:disabled,
            QComboBox#dropdownAudio:disabled, QComboBox#dropdownVideo:disabled,
            QPushButton#botaoIconeTopo:disabled {{
                {estilo_desativado(cor)}
            }}
            QProgressBar#barraProgresso {{
                background: transparent;
                border: none;
            }}
            QProgressBar#barraProgresso::chunk {{
                background: transparent;
                border: none;
            }}
            QLabel#labelProgresso {{
                color: {cor["cor_do_texto"]};
                font-size: 12px;
                font-weight: 500;
            }}
            QFrame#cardControles {{
                {estilo_card_ctrl}
            }}
            QPushButton#botaoControle {{
                background-color: transparent;
                border: none;
                border-radius: 10px;
            }}
            QPushButton#botaoControle:hover:enabled {{
                background-color: {cor["cor_do_hover_dropdown"]};
            }}
            QMenu {{
                {estilo_menu}
            }}
            QMenu::item {{
                {estilo_menu_item}
            }}
            QMenu::item:selected {{
                {estilo_menu_hover}
            }}
        """
        # Só aplica o estilo se ele mudou: o Qt refaz o visual de todos os widgets a cada aplicação, mesmo com o texto igual
        if folha_estilo != self.styleSheet():
            self.setStyleSheet(folha_estilo)
        # Espaço extra em volta das estatísticas do download nos temas com plaquinha, para ela não ficar cortada
        if estado.tema_atual in ("Frutiger Aero", "Joint Landscape"):
            self.label_progresso.setContentsMargins(0, 2, 0, 4)
        else:
            self.label_progresso.setContentsMargins(0, 0, 0, 0)
        vestir_vidro(self)  # Liga o vidro no Frutiger Aero e desliga nos outros temas

        self.ajustar_tamanho_janela()

        if self.dialogo_plataformas and self.dialogo_plataformas.isVisible():
            self.dialogo_plataformas.atualizar_textos_e_tema()
        if self.dialogo_config and self.dialogo_config.isVisible():
            self.dialogo_config.atualizar_textos_e_tema()

    # ------------------------------------------------------------------

    def ajustar_tamanho_janela(self):

        """
        Confere, ao trocar idioma ou tema, se a janela tem espaço (largura e altura) para exibir os textos sem cortes
        -> Se o usuário redimensionou a janela e o conteúdo cabe nela, nada é alterado
        -> Se o conteúdo não cabe, ou se a janela ainda está no tamanho que o próprio app definiu,
          ela vai para o tamanho padrão do idioma atual (670 x 440, ou maior se os textos precisarem)
        """

        # Janela maximizada ou em tela cheia já tem todo o espaço disponível
        if self.isMaximized() or self.isFullScreen():
            return

        # Guarda o tamanho de agora, pois o Qt pode alargar a janela sozinho durante o cálculo abaixo
        tamanho_antes = self.size()

        # O Qt só recalcula os layouts mais tarde (um nível por vez), então forço o cálculo agora, de dentro para fora
        for widget in (self.card_audio, self.card_video, self.container_acoes, self.container_principal, self.widget_central):
            widget.layout().activate()
        self.layout().activate()

        # Espaço mínimo que o conteúdo do idioma atual precisa
        largura_necessaria = self.minimumWidth()
        altura_necessaria = max(self.minimumHeight(), self.widget_central.minimumSizeHint().height())

        conteudo_cabe = tamanho_antes.width() >= largura_necessaria and tamanho_antes.height() >= altura_necessaria
        usuario_redimensionou = tamanho_antes != self._tamanho_automatico

        if conteudo_cabe and usuario_redimensionou:
            return

        # Tamanho padrão do idioma, o padrão do app, alargado só o necessário para os botões não ficarem espremidos
        self.resize(max(670, largura_necessaria), max(440, altura_necessaria))
        self._tamanho_automatico = self.size()

    # ------------------------------------------------------------------
    # --- Abertura das Janelas Modais ---
    def abrir_plataformas(self):
        if self.dialogo_plataformas and self.dialogo_plataformas.isVisible():
            self.dialogo_plataformas.raise_()
            self.dialogo_plataformas.activateWindow()
            return

        self.dialogo_plataformas = DialogoPlataformas(self)
        # Ao fechar, o diálogo é apagado da memória (senão cada abertura deixaria uma cópia escondida ocupando RAM)
        # e a referência é esquecida, para o app nunca tentar usar um diálogo que já foi apagado
        self.dialogo_plataformas.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.dialogo_plataformas.destroyed.connect(lambda _=None, d=self.dialogo_plataformas: self.esquecer_dialogo('dialogo_plataformas', d))
        self.dialogo_plataformas.show()

    def abrir_configuracoes(self):
        if self.dialogo_config and self.dialogo_config.isVisible():
            self.dialogo_config.raise_()
            self.dialogo_config.activateWindow()
            return

        self.dialogo_config = DialogoConfiguracoes(self)
        # Mesmo cuidado do diálogo de plataformas: apagado ao fechar e referência esquecida
        self.dialogo_config.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.dialogo_config.destroyed.connect(lambda _=None, d=self.dialogo_config: self.esquecer_dialogo('dialogo_config', d))
        self.dialogo_config.show()

    def esquecer_dialogo(self, nome, dialogo):
        # Só esquece a referência se ela ainda for deste diálogo (um novo pode ter sido aberto antes do antigo ser apagado)
        if getattr(self, nome) is dialogo:
            setattr(self, nome, None)

    def changeEvent(self, event):
        super().changeEvent(event)
        # Pausa ou retoma animações automaticamente ao minimizar/restaurar a janela para poupar CPU
        if event.type() == QEvent.Type.WindowStateChange:
            if hasattr(self, "widget_central"):
                self.widget_central.sincronizar_tema()

    def closeEvent(self, event):
        # Proteção ao fechar a janela durante um download ativo para evitar processos órfãos
        if estado.estado_download in ("rodando", "pausado"):
            resposta = caixa_mensagem(
                self,
                QMessageBox.Icon.Question,
                DICIONARIO_IDIOMAS["msg_excluir_titulo"][estado.idioma_atual],
                DICIONARIO_IDIOMAS["msg_excluir_texto"][estado.idioma_atual],
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if resposta != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
            self.hide()  # Some da tela na hora, o encerramento abaixo pode demorar um pouco
            self.cancelar_download()
        self.hide()

        # Espera o download parar e ser apagado (no máximo 2 s, com a janela já escondida)
        # Vale também para um download excluído logo antes de fechar, que ainda estava terminando
        if self._thread_encerrar:
            self._thread_encerrar.join(timeout=2)
            self._remover_arquivos_residuais()  # Se a thread ficou presa (ex: site que não responde), apaga assim mesmo
        super().closeEvent(event)

    # ------------------------------------------------------------------
    # --- Atualização do Motor (verificada ao abrir, em segundo plano) ---
    def iniciar_verificacao_atualizacao(self):

        # No Flatpak, as atualizações são gerenciadas pela própria loja (Flathub)
        if EM_FLATPAK:
            return

        # A janela não espera a resposta da internet, pois uma versão nova só entra em uso na próxima abertura
        threading.Thread(target=self.thread_atualizacao_inicial, daemon=True).start()

    def thread_atualizacao_inicial(self):

        """
        Atualiza o motor yt-dlp em segundo plano:
        1. Pergunta ao PyPI (o repositório oficial de pacotes do Python) qual é a última versão do yt-dlp, no máximo 1 vez por dia
        2. Se a versão em uso já for igual ou mais nova, não baixa nada
        3. Se houver versão nova, baixa para a pasta 'yt-dlp-novo' (a janela continua livre para uso)
        A versão nova só entra em uso na próxima vez que o Crimson abrir (ver o início do motor.py),
        assim nunca misturo arquivos novos com o motor que já está carregado na memória
        """

        # Com outra janela do Crimson aberta, só ela cuida da atualização: duas janelas baixando ao mesmo tempo
        # usariam os mesmos arquivos temporários e uma apagaria os da outra
        if HA_OUTRA_INSTANCIA:
            print("[*] Outra janela do Crimson está aberta, a atualização do motor fica por conta dela")
            return

        # Só consulta 1 vez a cada 24 horas: a data de modificação deste arquivo marca a última consulta
        # (se ela estiver no futuro, o relógio do PC voltou no tempo, então consulta mesmo assim)
        arquivo_consulta = os.path.join(lib_dir, "ultima-consulta.txt")
        
        if os.path.exists(arquivo_consulta) and 0 <= time.time() - os.path.getmtime(arquivo_consulta) < 24 * 60 * 60:
            return

        caminho_zip = os.path.join(lib_dir, "yt-dlp-update.zip")
        pasta_staging = os.path.join(lib_dir, "yt-dlp-staging")
        cabecalho = {'User-Agent': f'Mozilla/5.0 (compatible; Crimson-Downloader/{VERSAO_APP})'}
        try:
            print("[*] Verificando atualizações de segurança (Motor yt-dlp)")

            # Última versão oficial publicada no PyPI (ex: "2026.7.23")
            limite_bytes = 50 * 1024 * 1024  # Limite de segurança de 50 MB
            req_versao = urllib.request.Request("https://pypi.org/pypi/yt-dlp/json", headers=cabecalho)
            
            with urllib.request.urlopen(req_versao, timeout=5) as resposta:
                dados = json.loads(resposta.read(limite_bytes))
            versao_nova = dados["info"]["version"]

            # Marca a consulta só depois da resposta: quem abriu o Crimson sem internet tenta de novo na próxima abertura
            with open(arquivo_consulta, 'w', encoding='utf-8') as f:
                f.write(time.strftime("%Y-%m-%d %H:%M:%S"))

            #Compara número por número (ex: (2026, 7, 23) com a versão em uso)
            if versao_em_numeros(yt_dlp.version.__version__) >= versao_em_numeros(versao_nova):
                print("[*] Motor yt-dlp já está atualizado")
                return

            # Há versão nova: baixa o '.whl' dela (é um arquivo ZIP com outro nome)
            pacote = next(arquivo for arquivo in dados["urls"] if arquivo["filename"].endswith(".whl"))
            req = urllib.request.Request(pacote["url"], headers=cabecalho)
            sha256 = hashlib.sha256()
            total_lido = 0
            with urllib.request.urlopen(req, timeout=5) as response, open(caminho_zip, 'wb') as out_file:
                while True:
                    chunk = response.read(65536)
                    if not chunk:
                        break
                    total_lido += len(chunk)
                    if total_lido > limite_bytes:
                        raise ValueError("Arquivo de atualização excedeu o limite máximo de segurança.")
                    sha256.update(chunk)
                    out_file.write(chunk)

            # O SHA-256 é a "impressão digital" do arquivo, se um único byte mudou no caminho, ela sai diferente
            if sha256.hexdigest() != pacote["digests"]["sha256"]:
                raise ValueError("O arquivo de atualização não é idêntico ao publicado (SHA-256 diferente).")

            # Proteção contra Path Traversal antes de substituir o motor
            shutil.rmtree(pasta_staging, ignore_errors=True)
            os.makedirs(pasta_staging, exist_ok=True)
            staging_abs = os.path.abspath(pasta_staging)

            with zipfile.ZipFile(caminho_zip, 'r') as zip_ref:
                for membro in zip_ref.namelist():
                    destino_membro = os.path.abspath(os.path.join(pasta_staging, membro))
                    if not destino_membro.startswith(staging_abs + os.sep) and destino_membro != staging_abs:
                        raise ValueError(f"Caminho inseguro detectado no arquivo ZIP: {membro}")
                zip_ref.extractall(pasta_staging)

            if not os.path.isfile(os.path.join(pasta_staging, "yt_dlp", "__init__.py")):
                raise FileNotFoundError("Estrutura do motor yt-dlp inválida após extração.")

            # Guarda em 'yt-dlp-novo': o motor.py troca pelo atual na próxima abertura do Crimson
            path_novo = os.path.join(lib_dir, "yt-dlp-novo")
            shutil.rmtree(path_novo, ignore_errors=True)
            os.replace(pasta_staging, path_novo)

            print(f"[*] Motor yt-dlp {versao_nova} baixado, será usado na próxima abertura do Crimson")
        except Exception as e:
            registrar_erro("thread_atualizacao_inicial", e)
            print(f"[*] Não foi possível atualizar o motor online: {e}")
        finally:
            # Limpeza garantida de arquivos temporários mesmo em caso de falha de rede
            if os.path.exists(caminho_zip):
                try:
                    os.remove(caminho_zip)
                except Exception:
                    pass
            if os.path.exists(pasta_staging):
                shutil.rmtree(pasta_staging, ignore_errors=True)

    # ------------------------------------------------------------------
    # --- Lógica de Download, Progresso e Controles ---
    def atualizar_progresso(self, d, evento_cancelar):

        # Se todos os bytes já chegaram, deixa o yt-dlp dar o nome final ao arquivo e interrompe no aviso seguinte
        # (com o '.part' completo, o Continuar pediria ao site um pedaço que não existe e falharia com o erro 416)
        total_exato = d.get('total_bytes')
        completo = d['status'] == 'downloading' and total_exato and (d.get('downloaded_bytes') or 0) >= total_exato

        if evento_cancelar.is_set() and not completo:
            raise DownloadPausado("Download interrompido pelo usuário.")

        if d['status'] == 'downloading':
            agora = time.time()
            percentual_str = d.get('_percent_str', '0%').strip()

            # Throttling de alta performance: limita atualizações da interface para ~16 FPS (60ms),
            # aliviando drasticamente a thread gráfica em conexões rápidas e PCs lentos
            if agora - self._ultimo_update_progresso < 0.06 and percentual_str != '100%':
                return
            self._ultimo_update_progresso = agora

            try:
                # Cálculo numérico direto por bytes com fallback para string percentual
                baixados = d.get('downloaded_bytes')
                total = d.get('total_bytes') or d.get('total_bytes_estimate')
                if isinstance(baixados, (int, float)) and isinstance(total, (int, float)) and total > 0:
                    percentual_float = min(100.0, max(0.0, (baixados / total) * 100.0))
                else:
                    percentual_limpo = RE_ANSI_ESCAPE.sub('', percentual_str).replace('%', '').strip()
                    percentual_float = float(percentual_limpo)

                # Tempo restante calculado pelo próprio Crimson (veja 'EstimadorTempo' no motor.py), sem tamanho total não há como saber
                segundos = None
                
                if isinstance(baixados, (int, float)) and isinstance(total, (int, float)):
                    segundos = self._estimador.atualizar(d.get('filename'), baixados, total)
                eta = formatar_tempo(segundos)
                velocidade = RE_ANSI_ESCAPE.sub('', d.get('_speed_str', 'N/A')).strip()
                velocidade = RE_ESPACO_VELOCIDADE.sub(' ', velocidade)

                # O yt-dlp escreve 'Unknown' enquanto ainda não consegue calcular a velocidade (comum ao iniciar,
                # ao retomar e em vídeos baixados em fragmentos), nesses momentos mantém o último valor válido na tela
                if 'Unknown' in velocidade or velocidade in ('N/A', ''):
                    velocidade = self._ultima_velocidade
                else:
                    self._ultima_velocidade = velocidade

                # Playlist, o próximo vídeo começou depois da conversão do anterior, então o botão de pausa volta a funcionar
                if self._em_conversao:
                    self._em_conversao = False
                    self.sinais.etapa_download.emit()

                prefixo = self.prefixo_progresso(d.get('info_dict') or {})

                # O \u200e (invisível) evita que o árabe, o persa e o urdu mostrem a unidade antes do número ("MiB/s 3.25")
                texto = (
                    f"{prefixo}{DICIONARIO_IDIOMAS['progresso_baixando'][estado.idioma_atual]}: {percentual_float:.1f}%   |   "
                    f"{DICIONARIO_IDIOMAS['progresso_vel'][estado.idioma_atual]}: \u200e{velocidade}   |   "
                    f"{DICIONARIO_IDIOMAS['progresso_tempo'][estado.idioma_atual]}: {eta}"
                )
                self.sinais.progresso.emit(percentual_float, texto)
            except Exception:
                pass
        elif d['status'] == 'finished':
            self._em_conversao = True
            self.sinais.etapa_conversao.emit()
            self.sinais.progresso.emit(100.0, DICIONARIO_IDIOMAS["progresso_convertendo"][estado.idioma_atual] + "...")
        elif d['status'] == 'convertendo':
            # Andamento da conversão (ver AcompanhaConversao no motor.py): a barra volta e enche de novo junto com ela
            # Sem este aviso (ex: o site não informou a duração), a tela continua com o texto acima, sem porcentagem
            if self._em_conversao:
                texto = f"{DICIONARIO_IDIOMAS['progresso_convertendo'][estado.idioma_atual]}: {d['porcentagem']}%"
                self.sinais.progresso.emit(d['porcentagem'], texto)
        elif d['status'] == 'aguardando':
            # Pausa entre um vídeo e outro (ver PausaEntreVideos no motor.py): a conversão do anterior já terminou,
            # então o botão de pausa volta a funcionar e a barra mostra que o próximo download está começando
            if self._em_conversao:
                self._em_conversao = False
                self.sinais.etapa_download.emit()
                texto = self.prefixo_progresso(d.get('info_dict') or {}) + DICIONARIO_IDIOMAS["progresso_init"][estado.idioma_atual]
                self.sinais.progresso.emit(0.0, texto)

    def prefixo_progresso(self, info):

        # Playlist, mostra qual vídeo está sendo baixado, ex: "[3/12]"
        indice = info.get('playlist_index')
        total_itens = info.get('n_entries') or info.get('playlist_count')
        prefixo = f"[{indice}/{total_itens}]   " if estado.playlist_atual and indice and total_itens else ""

        # Fila do Arquivamento Sequencia, mostra a posição do link atual, ex: "[2/5]"
        if estado.fila_urls:
            prefixo = f"[{self._indice_fila + 1}/{len(estado.fila_urls)}]   "
        return prefixo

    def bloquear_pausa_na_conversao(self):
        # Desativa o botão de pausa durante a mesclagem final do FFmpeg para evitar travamento de estado
        self.botao_pausar.setEnabled(False)
        self.atualizar_icones_controles()

    def liberar_pausa_no_download(self):
        # Reativa o botão de pausa quando um novo arquivo começa a baixar (ex: próximo vídeo da playlist)
        if estado.estado_download == "rodando":
            self.botao_pausar.setEnabled(True)
            self.atualizar_icones_controles()

    def set_progresso_ui(self, valor, texto):
        self.barra_progresso.setValue(int(valor))
        self.label_progresso.setText(texto)

    def iniciar_download(self, tipo):

        # Com uma fila do Arquivamento Sequencial salva, começa pelo próximo link dela (já validados ao salvar)
        # Numa fila nova é o primeiro; numa fila cancelada no meio, os links que já terminaram são pulados
        modo_fila = bool(estado.fila_urls)
        if modo_fila and estado.fila_proximo >= len(estado.fila_urls):
            estado.fila_proximo = 0
        url = estado.fila_urls[estado.fila_proximo] if modo_fila else self.entrada_url.text().strip()
        if not url or not url.lower().startswith(("http://", "https://")):
            QMessageBox.warning(
                self,
                DICIONARIO_IDIOMAS["msg_aviso_titulo"][estado.idioma_atual],
                DICIONARIO_IDIOMAS["msg_aviso_url"][estado.idioma_atual]
            )
            return

        # currentData() devolve o valor interno da qualidade (ex: "320" ou "1080"), e não o texto exibido
        if tipo == 'audio':
            formato = self.dropdown_audio.currentText()
            qualidade = self.dropdown_qualidade_audio.currentData()
            botao_ativo = self.botao_baixar_audio
            nome_sugerido = f"audio.{extensao_do_formato(formato)}"
        else:
            formato = self.dropdown_video.currentText()
            qualidade = self.dropdown_qualidade_video.currentData()
            botao_ativo = self.botao_baixar_video
            nome_sugerido = f"video.{formato}"

        # Filtro neutro para todos os idiomas e localização nativa da pasta Downloads
        extensao = extensao_do_formato(formato)
        filtro_arquivo = f"{formato.upper()} (*.{extensao})"
        pasta_downloads = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DownloadLocation)
        if not pasta_downloads or not os.path.exists(pasta_downloads):
            pasta_downloads = os.path.join(os.path.expanduser('~'), 'Downloads')
        if not os.path.exists(pasta_downloads):
            pasta_downloads = os.path.expanduser('~')

        # Onde salvar:
        # -> Pasta padrão definida (e ainda existente): vai direto para ela, com o título do vídeo como nome
        # -> Playlist ou fila sem pasta padrão: pede uma pasta (são vários arquivos, então "Salvar como" não serve)
        # -> Nenhum dos dois: janela "Salvar como" de sempre, para um arquivo só
        pasta_destino = ""
        caminho_completo = ""

        # Pasta padrão que sumiu (apagada ou num pendrive desconectado): avisa antes de pedir outro lugar
        if estado.pasta_padrao and not os.path.isdir(estado.pasta_padrao):
            caixa_mensagem(
                self,
                QMessageBox.Icon.Warning,
                DICIONARIO_IDIOMAS["msg_aviso_titulo"][estado.idioma_atual],
                DICIONARIO_IDIOMAS["msg_pasta_padrao_sumiu"][estado.idioma_atual]
            )

        if estado.pasta_padrao and os.path.isdir(estado.pasta_padrao):
            pasta_destino = estado.pasta_padrao
        elif estado.baixar_playlist or modo_fila:
            pasta_destino = QFileDialog.getExistingDirectory(
                self,
                DICIONARIO_IDIOMAS["msg_escolher_pasta"][estado.idioma_atual],
                pasta_downloads
            )
            if not pasta_destino:
                return
        else:
            caminho_completo, _ = QFileDialog.getSaveFileName(
                self,
                DICIONARIO_IDIOMAS["msg_salvar_como"][estado.idioma_atual],
                os.path.join(pasta_downloads, nome_sugerido),
                filtro_arquivo
            )

            if not caminho_completo:
                return

            if not caminho_completo.lower().endswith(f".{extensao}"):
                caminho_completo += f".{extensao}"

                # A janela perguntou sobre o nome sem a extensão, então o usuário não confirmou a troca deste arquivo
                if os.path.exists(caminho_completo):
                    pasta, nome = os.path.split(caminho_completo)
                    caminho_completo = self.caminho_disponivel(pasta, os.path.splitext(nome)[0], f".{extensao}")

        # Se o arquivo já existia, o próprio diálogo já pediu a confirmação de substituição ao usuário,
        # e o arquivo antigo será substituído quando o download terminar (ver mover_para_destino)

        estado.tipo_atual = tipo
        estado.formato_atual = formato
        estado.qualidade_atual = qualidade or "melhor"
        estado.caminho_salvamento_atual = caminho_completo
        estado.pasta_destino_atual = pasta_destino

        # Na fila, cada link baixa só o vídeo individual (para a numeração (01), (02)... não se misturar com playlists)
        estado.playlist_atual = estado.baixar_playlist and not modo_fila
        self._indice_fila = estado.fila_proximo if modo_fila else 0

        # A lista de falhas só recomeça numa fila nova; ao retomar, as falhas anteriores continuam no resumo
        if self._indice_fila == 0:
            self._falhas_fila = []
            self._ressalvas = []

        self.botao_baixar_audio.setEnabled(False)
        self.botao_baixar_video.setEnabled(False)
        self.botao_sequencial.setEnabled(False)  # A fila não pode ser trocada no meio dos downloads

        # Trava também a escolha de formato: enquanto houver um download em andamento (ou pausado), o usuário
        # não pode trocar o formato, senão a tela deixaria de refletir o que está realmente sendo baixado
        self.dropdown_audio.setEnabled(False)
        self.dropdown_video.setEnabled(False)
        self.dropdown_qualidade_audio.setEnabled(False)
        self.dropdown_qualidade_video.setEnabled(False)

        botao_ativo.setText(DICIONARIO_IDIOMAS["btn_baixar_inativo"][estado.idioma_atual])

        self.entrada_url.setReadOnly(True)
        self.container_progresso.show()

        self.iniciar_item(url)

    def iniciar_item(self, url):

        # Prepara e dispara o download de um link (o único no modo normal, ou o item atual da fila)
        estado.url_atual = url
        # Nome único na pasta temporária (a hora vai em milissegundos: no Flatpak, duas janelas podem ter o mesmo PID)
        estado.nome_temporario_atual = f"crimson_{os.getpid()}_{int(time.time() * 1000)}_{self._indice_fila}"
        estado.estado_download = "rodando"
        self._ultima_velocidade = "--"
        self._estimador.recomecar()
        self._em_conversao = False
        self._arquivos_pendentes = None
        self._prontos = []    # Vídeos da playlist que já terminaram (continua valendo depois de uma pausa)
        self._ressalvas_atuais = []

        self.botao_pausar.setEnabled(True)
        self.botao_continuar.setEnabled(False)
        self.botao_excluir.setEnabled(False)
        self.atualizar_icones_controles()

        self.set_progresso_ui(0, DICIONARIO_IDIOMAS["progresso_init"][estado.idioma_atual])

        evento_cancelar = threading.Event()
        self._evento_cancelar_atual = evento_cancelar
        thread_antiga = self._thread_download
        nova_thread = threading.Thread(
            target=self.thread_download,
            args=(evento_cancelar, thread_antiga, self._thread_encerrar),
            daemon=True
        )
        self._thread_download = nova_thread
        nova_thread.start()

    def thread_download(self, evento_cancelar, thread_anterior, thread_encerrar):

        # Nome deste download na pasta temporária, guardado agora porque o estado pode mudar enquanto a thread roda
        nome_temporario = estado.nome_temporario_atual
        movendo = False  # Vira True quando o download já terminou e os arquivos estão indo para a pasta de destino
        try:
            # Aguarda a thread anterior terminar por completo antes de mexer no mesmo arquivo '.part'
            # (sem limite de tempo: esta espera acontece aqui em segundo plano, então a janela não trava,
            # e evita que duas threads baixem o mesmo arquivo ao mesmo tempo)
            if thread_anterior is not None and thread_anterior.is_alive():
                thread_anterior.join()

            # Se um download acabou de ser excluído, espera o encerramento do FFmpeg dele terminar,
            # senão o FFmpeg deste download novo poderia ser encerrado junto
            if thread_encerrar is not None:
                thread_encerrar.join()

            # Clicou em "baixar" logo depois de colar: deixa a preparação do yt-dlp terminar (menos de meio segundo)
            # Os dois trabalhando ao mesmo tempo demorariam mais
            if self._thread_preparo is not None:
                self._thread_preparo.join()

            if evento_cancelar.is_set():
                return

            # Se o download já tinha terminado e só faltou mover os arquivos (ex: disco cheio no destino),
            # ao continuar não baixa de novo: vai direto para a mudança dos arquivos que sobraram
            if self._arquivos_pendentes is None:
                falhas = []
                ressalvas = []
                arquivos = baixar_midia(
                    estado.url_atual,
                    estado.tipo_atual,
                    estado.formato_atual,
                    hook_progresso=lambda d: self.atualizar_progresso(d, evento_cancelar),
                    nome_temporario=nome_temporario,
                    qualidade=estado.qualidade_atual,
                    baixar_playlist=estado.playlist_atual,
                    falhas=falhas,
                    # Na fila, a partir do segundo link há uma pausa aleatória antes de baixar (espaça os pedidos)
                    pausar_antes=bool(estado.fila_urls) and self._indice_fila > 0,
                    ressalvas=ressalvas,
                    prontos=self._prontos
                )
                # Se este download foi excluído e outro já começou, não mexe nos dados do novo
                if nome_temporario != estado.nome_temporario_atual:
                    return
                self._arquivos_pendentes = arquivos
                self._ressalvas_atuais = ressalvas
                # Playlist: guarda quantos vídeos falharam e o total, para o resumo no final
                self._falhas_playlist = falhas
                self._total_playlist = len(self._arquivos_pendentes) + len(falhas)

            # Move um arquivo por vez e só o tira da lista depois de movido com sucesso
            # 'pendentes' guarda a lista deste download (se um novo download começar, ele cria outra lista)
            movendo = True
            pendentes = self._arquivos_pendentes
            #
            #  Durante a cópia o botão de pausa fica desativado, como na conversão
            if not evento_cancelar.is_set():
                self.sinais.etapa_conversao.emit()
            while pendentes:
                # Pausou ou cancelou: para aqui, e os arquivos que faltam continuam na lista
                # (ao clicar em Continuar, a próxima thread move só o que sobrou, sem baixar de novo)
                if evento_cancelar.is_set():
                    return
                arquivo_final, titulo = pendentes[0]
                self.mover_para_destino(arquivo_final, self.definir_destino(arquivo_final, titulo), evento_cancelar)
                pendentes.pop(0)

            self._remover_arquivos_residuais(nome_temporario)
            self.sinais.terminou.emit(evento_cancelar, self.finalizar_com_sucesso, (estado.tipo_atual, estado.formato_atual))
        except DownloadPausado:
            pass
        except Exception as e:

            # Disco cheio: em vez de falhar, pausa o download (mantendo os arquivos parciais) e avisa o usuário
            if erro_disco_cheio(e):
                self.sinais.terminou.emit(evento_cancelar, self.avisar_disco_cheio, ())
                return

            # Erro ao mover o arquivo pronto (ex: arquivo de destino aberto em outro programa, pendrive removido):
            # o download já terminou, então em vez de apagar tudo, pausa e deixa o usuário tentar de novo
            if movendo:
                registrar_erro("mover_para_destino", e)
                # Só o motivo do erro vai para o aviso, sem os caminhos dos arquivos (um título com "premium",
                # por exemplo, enganaria a escolha da explicação)
                motivo = e.strerror if isinstance(e, OSError) and e.strerror else str(e)
                self.sinais.terminou.emit(evento_cancelar, self.avisar_pausa_forcada, (motivo,))
                return

            # A internet caiu no meio do download: pausa e guarda o que já baixou, em vez de apagar tudo
            # (na fila, o link é anotado como falha e ela segue para o próximo, como sempre)
            registrar_erro("thread_download", e)
            comecou = glob.glob(glob.escape(os.path.join(temp_dir, nome_temporario)) + "*")    # Sem o ponto, vale também para a subpasta da playlist
            
            # (o erro 416 fica de fora: o arquivo parcial já está completo, e o Continuar falharia para sempre)
            if comecou and not estado.fila_urls and classificar_erro(e) == "erro_conexao" and "HTTP Error 416" not in str(e):
                self.sinais.terminou.emit(evento_cancelar, self.avisar_pausa_forcada, (str(e),))
            else:
                self.sinais.terminou.emit(evento_cancelar, self.finalizar_com_erro, (str(e),))

    def ao_terminar(self, evento_cancelar, mostrar_resultado, dados):

        # Recebe o resultado de toda thread de download. Pausar, excluir e fechar "ligam" o evento do download:
        # se ele já está ligado, o usuário clicou antes de este aviso chegar, então o aviso é ignorado
        # (depois de uma pausa nada se perde: ao clicar em Continuar, a nova thread chega ao mesmo resultado)
        if not evento_cancelar.is_set():
            mostrar_resultado(*dados)

    def definir_destino(self, arquivo_final, titulo):

        # Sem pasta de destino, vale o caminho escolhido na janela "Salvar como"
        if not estado.pasta_destino_atual:
            escolhido = estado.caminho_salvamento_atual
            nome, extensao_pedida = os.path.splitext(escolhido)
            extensao_real = os.path.splitext(arquivo_final)[1]

            # Vídeo entregue em outro formato (ex: pediu webm e veio mp4): o arquivo leva a extensão verdadeira
            # No Flatpak o app só pode gravar exatamente no caminho escolhido, então lá o nome não muda
            if extensao_real.lower() != extensao_pedida.lower() and not EM_FLATPAK:
                return self.caminho_disponivel(os.path.dirname(escolhido), os.path.basename(nome), extensao_real)
            return escolhido

        # Com pasta de destino, o nome vem do título (sem caracteres proibidos em nomes de arquivo)
        # e a extensão vem do arquivo real que o yt-dlp gerou
        nome_limpo = yt_dlp.utils.sanitize_filename(titulo) or "Crimson"

        # O Linux e o Windows aceitam nomes de no máximo 255 bytes. Corto o título em 150 bytes
        # (letras como 'ã' ou '語' ocupam mais de 1 byte), sobrando espaço para "(01) ", " (2)" e a extensão
        # O 'ignore' descarta um caractere que tenha ficado cortado pela metade
        nome_limpo = nome_limpo.encode('utf-8', 'ignore')[:150].decode('utf-8', 'ignore').strip()

        # Um ponto no começo deixaria o arquivo oculto no Linux
        nome_limpo = nome_limpo.lstrip(". ") or "Crimson"

        # No Windows, nomes como "CON", "AUX" e "NUL" pertencem ao sistema e não podem ser usados em arquivos
        if SISTEMA == 'Windows' and re.match(r'(con|prn|aux|nul|com\d|lpt\d)(\.|$)', nome_limpo, re.IGNORECASE):
            nome_limpo = f"_{nome_limpo}"
        extensao = os.path.splitext(arquivo_final)[1]

        # Na fila, o nome ganha a posição do link, ex: "(01) Título", para os arquivos ficarem na ordem colada
        if estado.fila_urls:
            nome_limpo = f"({self._indice_fila + 1:02d}) {nome_limpo}"
        return self.caminho_disponivel(estado.pasta_destino_atual, nome_limpo, extensao)

    def caminho_disponivel(self, pasta, nome, extensao):

        # Se "nome.ext" já existir na pasta, tenta "nome (2).ext", "nome (3).ext"... para não apagar nada do usuário
        destino = os.path.join(pasta, nome + extensao)
        contador = 2
        while os.path.exists(destino):
            destino = os.path.join(pasta, f"{nome} ({contador}){extensao}")
            contador += 1
        return destino

    def mover_para_destino(self, arquivo_final, destino, evento_cancelar):

        # Leva o arquivo pronto da pasta temporária para o destino final (escolhido pelo usuário ou montado pelo título)
        try:
            # Troca instantânea quando os dois locais estão no mesmo disco (e substitui o arquivo, se ele já existir)
            os.replace(arquivo_final, destino)
            return
        except OSError:
            pass    # Discos diferentes ou pasta do sandbox: copia, como está abaixo

        # A cópia usa um nome provisório na pasta de destino e só recebe o nome final quando está completa
        # Assim, se algo der errado no meio, não sobra um arquivo cortado e o arquivo antigo do usuário continua inteiro
        provisorio = self.caminho_disponivel(os.path.dirname(destino), os.path.basename(arquivo_final), ".part")

        # No Flatpak, o "Salvar como" só libera exatamente o arquivo escolhido, então lá a cópia vai direto para ele
        if EM_FLATPAK and not estado.pasta_destino_atual:
            provisorio = destino
        try:
            with open(arquivo_final, 'rb') as origem, open(provisorio, 'wb') as copia:
                while bloco := origem.read(4 * 1024 * 1024):    # 4 MB por vez, para poder parar no meio
                    if evento_cancelar.is_set():
                        raise DownloadPausado("Cópia interrompida pelo usuário.")
                    copia.write(bloco)

            # A cópia pode demorar: se outra janela do Crimson criou um arquivo com este nome nesse meio tempo, escolhe outro
            if estado.pasta_destino_atual:
                nome, extensao = os.path.splitext(os.path.basename(destino))
                destino = self.caminho_disponivel(estado.pasta_destino_atual, nome, extensao)
            os.replace(provisorio, destino)
        except Exception as erro_copia:
            # Sem permissão para abrir o próprio destino, nada foi gravado: o arquivo antigo do usuário fica como estava
            intacto = provisorio == destino and isinstance(erro_copia, PermissionError)
            if os.path.exists(provisorio) and not intacto:
                os.remove(provisorio)
            raise

        try:
            os.remove(arquivo_final)
        except OSError:
            pass    # A limpeza no fim do download tenta de novo

    def finalizar_com_sucesso(self, tipo, formato):

        # Soma as ressalvas deste link às dos anteriores (fora da fila, a lista começa sempre vazia)
        self._ressalvas += self._ressalvas_atuais
        self._ressalvas_atuais = []

        # Na fila: passa direto para o próximo link, sem pop-up (o resumo aparece só no final)
        if estado.fila_urls:
            self.proximo_item_fila()
            return

        if self._falhas_playlist:
            # Playlist em que alguns vídeos não puderam ser baixados (indisponíveis, privados...): avisa quantos
            caixa_mensagem(
                self,
                QMessageBox.Icon.Warning,
                DICIONARIO_IDIOMAS["msg_aviso_titulo"][estado.idioma_atual],
                DICIONARIO_IDIOMAS["msg_playlist_falhas"][estado.idioma_atual].format(
                    falhas=len(self._falhas_playlist), total=self._total_playlist
                ) + self.texto_ressalvas(self._total_playlist)
            )
        elif self._ressalvas:
            # Tudo foi baixado, mas algum vídeo saiu em formato ou tamanho diferente do pedido
            caixa_mensagem(
                self,
                QMessageBox.Icon.Warning,
                DICIONARIO_IDIOMAS["msg_ressalva_titulo"][estado.idioma_atual],
                DICIONARIO_IDIOMAS["msg_sucesso_texto"][estado.idioma_atual] + self.texto_ressalvas(self._total_playlist)
            )
        else:
            QMessageBox.information(
                self,
                DICIONARIO_IDIOMAS["msg_sucesso_titulo"][estado.idioma_atual],
                DICIONARIO_IDIOMAS["msg_sucesso_texto"][estado.idioma_atual]
            )
        self._falhas_playlist = []
        self.restaurar_botoes()
        self.entrada_url.clear()

    def texto_ressalvas(self, total):

        # Explica o que saiu diferente do pedido, para juntar no fim da mensagem de conclusão (vazio se deu tudo certo)
        # -> Um vídeo só: diz qual formato ou tamanho foi entregue
        # -> Playlist ou fila: diz apenas quantos vídeos, para o aviso ser um só
        if not self._ressalvas:
            return ""
        if total > 1:
            texto = DICIONARIO_IDIOMAS["msg_ressalva_varios"][estado.idioma_atual]
            return "\n\n" + texto.format(quantos=len(self._ressalvas), total=total)

        partes = []
        for tipo in ("formato", "tamanho"):
            if tipo in self._ressalvas[0]:
                pedido, entregue = self._ressalvas[0][tipo]
                partes.append(DICIONARIO_IDIOMAS[f"msg_ressalva_{tipo}"][estado.idioma_atual].format(pedido=pedido, entregue=entregue))
        return "\n\n" + "\n\n".join(partes)

    # ------------------------------------------------------------------
    # --- Arquivamento Sequencial (Fila de Downloads) ---
    def abrir_sequencial(self):
        dialogo = DialogoSequencial(self)
        dialogo.exec()
        dialogo.deleteLater()  # Depois de fechado, apaga o diálogo da memória

    def atualizar_modo_sequencial(self):

        # Com fila salva, a barra de URL fica travada mostrando o aviso do modo sequencial; sem fila, volta ao normal
        if estado.fila_urls:
            self.entrada_url.setReadOnly(True)
            self.entrada_url.setText(DICIONARIO_IDIOMAS["seq_texto_entrada"][estado.idioma_atual])
            self.entrada_url.setToolTip(f"{len(estado.fila_urls)} links")
        elif estado.estado_download == "parado":
            # Sem download rodando, a barra só fica travada no modo sequencial, então o texto dela é o aviso: apaga
            if self.entrada_url.isReadOnly():
                self.entrada_url.clear()
            self.entrada_url.setToolTip("")
            self.entrada_url.setReadOnly(False)

    def proximo_item_fila(self):
        # Avança para o próximo link da fila, ou mostra o resumo se ela acabou
        self._indice_fila += 1
        estado.fila_proximo = self._indice_fila  # Se a fila for cancelada depois daqui, recomeça deste link
        if self._indice_fila < len(estado.fila_urls):
            self.iniciar_item(estado.fila_urls[self._indice_fila])
        else:
            self.concluir_fila()

    def concluir_fila(self):

        # Fim da fila: mostra o resumo (com os links que falharam, se houver) e volta ao modo normal
        total = len(estado.fila_urls)
        titulo = DICIONARIO_IDIOMAS["msg_sucesso_titulo"][estado.idioma_atual]
        texto = DICIONARIO_IDIOMAS["msg_sucesso_texto"][estado.idioma_atual]
        icone = QMessageBox.Icon.Information
        if self._ressalvas:
            icone = QMessageBox.Icon.Warning
            titulo = DICIONARIO_IDIOMAS["msg_ressalva_titulo"][estado.idioma_atual]
        if self._falhas_fila:
            # Com falhas, o título vira "Aviso" (e não "Sucesso", que seria estranho se todos falhassem)
            icone = QMessageBox.Icon.Warning
            titulo = DICIONARIO_IDIOMAS["msg_aviso_titulo"][estado.idioma_atual]
            lista = "\n".join(f"• {link[:80]}" for link in self._falhas_fila[:10])
            texto = DICIONARIO_IDIOMAS["seq_resumo_falhas"][estado.idioma_atual].format(falhas=len(self._falhas_fila), total=total)
            texto += f"\n\n{lista}"
        texto += self.texto_ressalvas(total)

        estado.fila_urls = []
        estado.fila_proximo = 0
        caixa_mensagem(self, icone, titulo, texto)
        self.restaurar_botoes()
        self.entrada_url.clear()

    def finalizar_com_erro(self, mensagem_erro):

        # Na fila: guarda o link que falhou, limpa o que sobrou dele e segue para o próximo
        if estado.fila_urls:
            registrar_erro("fila_sequencial", mensagem_erro)
            self._falhas_fila.append(estado.url_atual)
            self._remover_arquivos_residuais()
            self.proximo_item_fila()
            return

        # O erro técnico completo vai só para o registro de erros; na tela aparece apenas uma explicação amigável
        registrar_erro("finalizar_com_erro_ui", mensagem_erro)
        self._remover_arquivos_residuais()  # Apaga os pedaços do download que falhou
        erro_limpo = RE_ANSI_ESCAPE.sub('', str(mensagem_erro)).strip()
        chave_erro = classificar_erro(erro_limpo)  # Descobre o tipo do erro (link inválido, conteúdo privado, sem internet...)

        msg_box = QMessageBox(self)
        msg_box.setIcon(QMessageBox.Icon.Critical)
        msg_box.setWindowTitle(DICIONARIO_IDIOMAS["msg_erro_titulo"][estado.idioma_atual])
        msg_box.setTextFormat(Qt.TextFormat.PlainText)
        msg_box.setText(f"{DICIONARIO_IDIOMAS['msg_erro_generico'][estado.idioma_atual]}{DICIONARIO_IDIOMAS[chave_erro][estado.idioma_atual]}")
        msg_box.exec()
        msg_box.deleteLater()  # Depois de fechado, apaga o pop-up da memória
        self.restaurar_botoes()

    def restaurar_botoes(self):
        estado.estado_download = "parado"

        self.botao_baixar_audio.setEnabled(True)
        self.botao_baixar_video.setEnabled(True)

        # Libera de novo a escolha de formato, pois o contexto está livre para um novo download
        self.dropdown_audio.setEnabled(True)
        self.dropdown_video.setEnabled(True)
        self.atualizar_dropdowns_qualidade()  # Libera a qualidade (se ela não estiver fixada nas configurações)

        self.botao_baixar_audio.setText(DICIONARIO_IDIOMAS["cor_botao_audio"][estado.idioma_atual])
        self.botao_baixar_video.setText(DICIONARIO_IDIOMAS["cor_botao_video"][estado.idioma_atual])

        self.container_progresso.hide()
        self.entrada_url.setToolTip("")  # Apaga a dica "3 links" da fila que terminou
        self.entrada_url.setReadOnly(False)
        self.botao_sequencial.setEnabled(True)

        # Fila ainda salva (ex: depois de cancelar): a barra de URL volta a mostrar o aviso do modo sequencial
        if estado.fila_urls:
            self.atualizar_modo_sequencial()

        self.botao_pausar.setEnabled(False)
        self.botao_continuar.setEnabled(False)
        self.botao_excluir.setEnabled(False)
        self.atualizar_icones_controles()

        # Configurações abertas quando o download terminou: libera as opções que estavam bloqueadas
        if self.dialogo_config and self.dialogo_config.isVisible():
            self.dialogo_config.atualizar_textos_e_tema()

    def acionar_pausa(self):
        estado.estado_download = "pausado"
        if self._evento_cancelar_atual:
            self._evento_cancelar_atual.set()

        self.botao_pausar.setEnabled(False)
        self.botao_continuar.setEnabled(True)
        self.botao_excluir.setEnabled(True)
        self.atualizar_icones_controles()

    def acionar_retomar(self):
        estado.estado_download = "rodando"
        self._estimador.recomecar()  # O tempo parado não pode entrar na média da velocidade

        self.botao_pausar.setEnabled(True)
        self.botao_continuar.setEnabled(False)
        self.botao_excluir.setEnabled(False)
        self.atualizar_icones_controles()

        evento_cancelar = threading.Event()
        self._evento_cancelar_atual = evento_cancelar
        thread_antiga = self._thread_download
        nova_thread = threading.Thread(
            target=self.thread_download,
            args=(evento_cancelar, thread_antiga, self._thread_encerrar),
            daemon=True
        )
        self._thread_download = nova_thread
        nova_thread.start()

    def _remover_arquivos_residuais(self, nome_temporario=None):

        # Sem nome informado, limpa o download atual
        nome = nome_temporario or estado.nome_temporario_atual
        try:
            if not nome:
                return
            # Apaga da pasta temporária tudo que pertence a este download (.part, .ytdl, faixas separadas...)
            base_nome = os.path.join(temp_dir, nome)
            arquivos_residuais = glob.glob(glob.escape(base_nome) + ".*")
            for arq in arquivos_residuais:
                try:
                    os.remove(arq)
                except Exception:
                    pass

            # Downloads de playlist usam uma subpasta com o mesmo nome, que é apagada inteira
            if os.path.isdir(base_nome):
                shutil.rmtree(base_nome, ignore_errors=True)
        except Exception as erro_res:
            registrar_erro("remover_arquivos_residuais", erro_res)

    def acionar_excluir(self):

        resposta = caixa_mensagem(
            self,
            QMessageBox.Icon.Question,
            DICIONARIO_IDIOMAS["msg_excluir_titulo"][estado.idioma_atual],
            DICIONARIO_IDIOMAS["msg_excluir_texto"][estado.idioma_atual],
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if resposta == QMessageBox.StandardButton.Yes:
            self.cancelar_download()

    def cancelar_download(self):

        # Interrompe o download, apaga os arquivos temporários e devolve a tela ao estado inicial
        # (usado pelo botão de excluir e pelo "Finalizar" do aviso de disco cheio)
        estado.estado_download = "cancelado"
        if self._evento_cancelar_atual:
            self._evento_cancelar_atual.set()

        # Em segundo plano, porque a thread do download pode demorar um pouco para parar e a tela travaria esperando
        self._thread_encerrar = threading.Thread(
            target=self.encerrar_e_limpar,
            args=(self._thread_download, estado.nome_temporario_atual),
            daemon=True
        )
        self._thread_encerrar.start()
        self.restaurar_botoes()

        # A fila não é apagada ao cancelar, para o usuário poder recomeçar sem colar os links de novo
        if not estado.fila_urls:
            self.entrada_url.clear()

    def encerrar_e_limpar(self, thread_download, nome_temporario):

        # Encerra o FFmpeg até a thread do download parar (ele pode ter acabado de nascer) e só então apaga os temporários
        while thread_download and thread_download.is_alive():
            encerrar_processos_filhos()
            thread_download.join(timeout=0.3)
        self._remover_arquivos_residuais(nome_temporario)

    # ------------------------------------------------------------------
    # --- Aviso de Disco Cheio ---
    def pastas_do_download(self):
        # Pastas onde o download escreve, a temporária e a de destino
        destino = estado.pasta_destino_atual or os.path.dirname(estado.caminho_salvamento_atual)
        return temp_dir, destino

    def avisar_disco_cheio(self):

        """
        Chamado quando o disco enche durante o download (ou ao mover o arquivo pronto)
        O download já está pausado; a tela mostra os botões de pausa e o usuário escolhe:
        -> Continuar: só retoma se algum espaço tiver sido liberado, senão o aviso aparece de novo
        -> Finalizar: cancela o download e apaga os arquivos temporários
        """

        estado.estado_download = "pausado"
        self.botao_pausar.setEnabled(False)
        self.botao_continuar.setEnabled(True)
        self.botao_excluir.setEnabled(True)
        self.atualizar_icones_controles()
        self.set_progresso_ui(self.barra_progresso.value(), DICIONARIO_IDIOMAS["msg_disco_cheio_titulo"][estado.idioma_atual])

        # Espaço livre no momento do erro, para saber depois se o usuário liberou alguma coisa
        livre_no_erro = espaco_livre(*self.pastas_do_download())

        while True:
            caixa = QMessageBox(self)
            caixa.setIcon(QMessageBox.Icon.Warning)
            caixa.setWindowTitle(DICIONARIO_IDIOMAS["msg_disco_cheio_titulo"][estado.idioma_atual])
            caixa.setText(DICIONARIO_IDIOMAS["msg_disco_cheio_texto"][estado.idioma_atual])
            botao_finalizar = caixa.addButton(DICIONARIO_IDIOMAS["btn_finalizar"][estado.idioma_atual], QMessageBox.ButtonRole.RejectRole)
            botao_continuar = caixa.addButton(DICIONARIO_IDIOMAS["btn_continuar"][estado.idioma_atual], QMessageBox.ButtonRole.AcceptRole)
            caixa.setDefaultButton(botao_continuar)
            fechar_sem_escolher(caixa)
            caixa.exec()
            clicado = caixa.clickedButton()
            caixa.deleteLater()  # Depois de fechado, apaga o pop-up da memória (o laço pode abrir vários)

            if clicado == botao_finalizar:
                self.cancelar_download()
                return
            if clicado != botao_continuar:
                return  # Fechou o aviso pelo 'X': o download fica pausado e os botões da tela continuam valendo

            # Só retoma se algum espaço foi liberado desde o erro (se ainda não for suficiente, o aviso volta sozinho)
            if espaco_livre(*self.pastas_do_download()) > livre_no_erro:
                self.acionar_retomar()
                return

    # ------------------------------------------------------------------
    # --- Aviso de Falha ao Mover o Arquivo Pronto ou de Internet Caída ---
    def avisar_pausa_forcada(self, mensagem_erro):

        """
        Chamado em dois casos em que vale a pena tentar de novo, em vez de perder o que já foi baixado:
        -> o download terminou, mas o arquivo não pôde ir para a pasta de destino
           (ex: arquivo com o mesmo nome aberto em um player, pendrive removido, pasta sem permissão)
        -> a internet caiu no meio do download
        O download fica pausado, e o usuário escolhe:
        -> Continuar: tenta mover de novo sem baixar outra vez, ou continua o download de onde parou
        -> Finalizar: cancela e apaga os arquivos temporários
        """

        estado.estado_download = "pausado"
        self.botao_pausar.setEnabled(False)
        self.botao_continuar.setEnabled(True)
        self.botao_excluir.setEnabled(True)
        self.atualizar_icones_controles()

        # Explicação amigável do motivo, se ele não for reconhecido, usa a de falta de permissão na pasta,
        # que é a mais próxima de "não foi possível salvar o arquivo"
        chave_erro = classificar_erro(RE_ANSI_ESCAPE.sub('', mensagem_erro).strip())
        if chave_erro == "erro_desconhecido":
            chave_erro = "erro_permissao"

        caixa = QMessageBox(self)
        caixa.setIcon(QMessageBox.Icon.Warning)
        caixa.setWindowTitle(DICIONARIO_IDIOMAS["msg_erro_titulo"][estado.idioma_atual])
        caixa.setTextFormat(Qt.TextFormat.PlainText)
        caixa.setText(f"{DICIONARIO_IDIOMAS['msg_erro_generico'][estado.idioma_atual]}{DICIONARIO_IDIOMAS[chave_erro][estado.idioma_atual]}")
        botao_finalizar = caixa.addButton(DICIONARIO_IDIOMAS["btn_finalizar"][estado.idioma_atual], QMessageBox.ButtonRole.RejectRole)
        botao_continuar = caixa.addButton(DICIONARIO_IDIOMAS["btn_continuar"][estado.idioma_atual], QMessageBox.ButtonRole.AcceptRole)
        caixa.setDefaultButton(botao_continuar)
        fechar_sem_escolher(caixa)
        caixa.exec()
        clicado = caixa.clickedButton()
        caixa.deleteLater()  # Depois de fechado, apaga o pop-up da memória

        if clicado == botao_finalizar:
            self.cancelar_download()
        elif clicado == botao_continuar:
            self.acionar_retomar()
        # Fechou pelo 'X': o download fica pausado e os botões Continuar/Excluir da tela continuam valendo