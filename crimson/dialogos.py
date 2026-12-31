# Projeto Crimson - Janelas modais: Plataformas Suportadas e Configurações/Sobre
# Copyright (C) 2026 LuanDevCodes
# SPDX-License-Identifier: GPL-3.0-or-later

import gc               # Coleta de lixo forçada para liberar memória imediatamente em máquinas modestas
import re               # Expressões regulares, usadas para validar os links do Arquivamento Sequencial
import webbrowser       # Usado para abrir links na internet (como no caso dos links dos repositórios usados)

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QDialog, QTabWidget, QFrame, QMessageBox,
    QLineEdit, QFileDialog, QPlainTextEdit, QListWidget, QDialogButtonBox
)
from PySide6.QtCore import Qt, QSize, QTimer
from PySide6.QtGui import QCursor, QIcon

from crimson import TITULO_JANELA
from crimson.config import registrar_erro, salvar_configuracoes
from crimson.estado import estado
from crimson.temas import TEMAS, VIDRO_TEMAS, estilo_lista_dropdown, estilo_desativado, icone_github
from crimson.aero import SEM_FUNDO, SEM_FUNDO_CARD, FUNDO_DIALOGO, vestir_vidro
from crimson.idiomas import idiomas_do_menu, NOMES_NATIVOS, DICIONARIO_IDIOMAS, IDIOMAS_DIREITA_ESQUERDA
from crimson.icones import carregar_pixmap_icone, carregar_icone_tematico
from crimson.motor import encerrar_processos_filhos, QUALIDADES_AUDIO, QUALIDADES_VIDEO
from crimson.widgets import ComboBoxModerno, BotaoSwitchTema, CENAS_TEMATICAS, pintar_fundo_cena

# --------------------------------------------------------------------------------------------------------------------
# --- Pop-ups de Mensagem (Pergunta, Informação e Aviso) ---
# --------------------------------------------------------------------------------------------------------------------

def caixa_mensagem(pai, icone, titulo, texto, botoes=QMessageBox.StandardButton.Ok):

    """
    Abre um pop-up e devolve o botão que foi clicado (ex: QMessageBox.StandardButton.Yes)
    Substitui os atalhos 'QMessageBox.question/information/warning', que deixam o 'Yes' e o 'No' sempre em inglês
    """

    caixa = QMessageBox(icone, titulo, texto, botoes, pai)

    # Pop-ups com lista de links misturam dois alfabetos (ex: tailandês e latino), e o Qt calcula a altura com alguns
    # pixels a menos, cortando o topo da primeira linha. A folga em cima e embaixo resolve
    rotulo = caixa.findChild(QLabel, "qt_msgbox_label")
    
    if rotulo and "\n\n" in texto:
        rotulo.setContentsMargins(0, 4, 0, 4)

    # Troca o texto dos botões 'Sim' e 'Não' pelo do idioma atual (o 'OK' é igual em todos os idiomas)
    botao_sim = caixa.button(QMessageBox.StandardButton.Yes)
    if botao_sim:
        botao_sim.setText(DICIONARIO_IDIOMAS["btn_sim"][estado.idioma_atual])

    botao_nao = caixa.button(QMessageBox.StandardButton.No)
    if botao_nao:
        botao_nao.setText(DICIONARIO_IDIOMAS["btn_nao"][estado.idioma_atual])

    caixa.exec()
    resposta = caixa.standardButton(caixa.clickedButton())
    caixa.deleteLater()  # Depois de fechado, apaga o pop-up da memória
    return resposta

# --------------------------------------------------------------------------------------------------------------------
# --- Vidro dos Temas Star Hunter e Komoki (compartilhado pelas janelas de Fila, Plataformas e Configurações) ---
# --------------------------------------------------------------------------------------------------------------------

def painel_vidro():
    
    # Painel de vidro translúcido com borda uniforme do tema atual (o mesmo dos cards da janela principal)
    return VIDRO_TEMAS[estado.tema_atual]["painel"] + " border-radius: 14px;"

def botao_vidro(numero, hover=False):

    # Botão em "bolha de vidro" do tema atual, numero 1 = secundário, numero 2 = principal
    
    # No hover, a borda acende com a cor de destaque do tema
    vidro = VIDRO_TEMAS[estado.tema_atual]
    
    if hover:
        return f"{vidro[f'bolha_{numero}_hover']} border: 1px solid {vidro['destaque']};"
    return f"{vidro[f'bolha_{numero}']} color: {TEMAS[estado.tema_atual]['cor_fonte_botoes']}; border: 1px solid {vidro['borda_bolha']};"

# --- Texto exibido para cada qualidade ---
def texto_qualidade(valor, tipo):

    # Converte o valor interno (ex: "320", "1080", "melhor") no texto mostrado nos dropdowns
    if valor == "livre":
        return DICIONARIO_IDIOMAS["qualidade_livre"][estado.idioma_atual]
    if valor == "melhor":
        return DICIONARIO_IDIOMAS["qualidade_melhor"][estado.idioma_atual]
    if tipo == "audio":
        # O \u200e (invisível) evita que o árabe, o persa e o urdu mostrem "kbps 320"
        marca = "\u200e" if estado.idioma_atual in IDIOMAS_DIREITA_ESQUERDA else ""
        return f"{valor}{marca} kbps"
    return f"{valor}p"

def preencher_combo_qualidade(combo, valores, tipo, valor_atual):

    # Recria os itens do dropdown no idioma atual, guardando o valor interno em cada item (userData)
    # e deixa selecionado o item que corresponde a 'valor_atual'
    combo.blockSignals(True)
    combo.clear()
    for valor in valores:
        combo.addItem(texto_qualidade(valor, tipo), valor)
    indice = combo.findData(valor_atual)
    combo.setCurrentIndex(indice if indice >= 0 else 0)
    combo.blockSignals(False)

# --------------------------------------------------------------------------------------------------------------------
# --- Janela Modal, Arquivamento Sequencial (fila de downloads) ---
# --------------------------------------------------------------------------------------------------------------------

LIMITE_FILA = 50  # Quantidade máxima de links por fila

# Um link válido começa com http:// ou https:// e não tem espaços no meio
RE_LINK_VALIDO = re.compile(r'^https?://\S+$', re.IGNORECASE)

def separar_links(texto):

    # Divide o texto em links usando ';' (quebras de linha também valem, para facilitar colar uma lista)
    # e descarta os pedaços vazios, como o que sobra depois de um ';' no final
    # O ';' só separa quando vem antes de outro link, de outro ';' ou do fim do texto: alguns links
    # têm ';' no meio (ex: "...?a=1;b=2"), e esses não podem ser partidos ao meio
    partes = re.split(r'\n|;(?=\s*(?:https?://|;|$))', texto, flags=re.IGNORECASE)

    # Remove links repetidos, mantendo a ordem em que foram colados
    links = []
    for parte in partes:
        parte = parte.strip()
        if parte and parte not in links:
            links.append(parte)
    return links

class DialogoSequencial(QDialog):

    """
    Janela onde o usuário cola vários links separados por ';'
    Ao salvar, os links são validados e confirmados numa lista, e viram a fila em 'estado.fila_urls'
    """

    def __init__(self, parent_window):
        super().__init__(parent_window)
        self.janela_mae = parent_window
        self.setModal(True)
        self.setMinimumSize(520, 420)
        self.construir_ui()
        self.atualizar_textos_e_tema()

    def construir_ui(self):
        layout_principal = QVBoxLayout(self)
        layout_principal.setContentsMargins(22, 20, 22, 18)
        layout_principal.setSpacing(12)

        self.lbl_titulo = QLabel()
        self.lbl_titulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_titulo.setObjectName("tituloModal")
        layout_principal.addWidget(self.lbl_titulo)

        self.lbl_instrucao = QLabel()
        self.lbl_instrucao.setWordWrap(True)
        self.lbl_instrucao.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_instrucao.setObjectName("textoInstrucao")
        layout_principal.addWidget(self.lbl_instrucao)

        # Campo grande para colar os links (já vem preenchido com a fila salva, se houver)
        self.campo_links = QPlainTextEdit()
        self.campo_links.setObjectName("campoLinks")
        self.campo_links.setPlainText(";\n".join(estado.fila_urls))
        self.campo_links.textChanged.connect(self.atualizar_contador)
        layout_principal.addWidget(self.campo_links, stretch=1)

        self.lbl_contador = QLabel()
        self.lbl_contador.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.lbl_contador.setObjectName("textoInstrucao")
        layout_principal.addWidget(self.lbl_contador)

        linha_botoes = QHBoxLayout()
        linha_botoes.setSpacing(12)

        self.botao_limpar_fila = QPushButton()
        self.botao_limpar_fila.setObjectName("botaoSecundario")
        self.botao_limpar_fila.setFixedHeight(40)
        self.botao_limpar_fila.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.botao_limpar_fila.clicked.connect(self.limpar_fila)
        linha_botoes.addWidget(self.botao_limpar_fila, stretch=1)

        self.botao_salvar_fila = QPushButton()
        self.botao_salvar_fila.setObjectName("botaoPrimario")
        self.botao_salvar_fila.setFixedHeight(40)
        self.botao_salvar_fila.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.botao_salvar_fila.clicked.connect(self.salvar_fila)
        linha_botoes.addWidget(self.botao_salvar_fila, stretch=1)

        layout_principal.addLayout(linha_botoes)

    def atualizar_contador(self):
        # Mostra quantos links foram colados até agora, ex: "Links: 3/50"
        quantidade = len(separar_links(self.campo_links.toPlainText()))
        self.lbl_contador.setText(
            DICIONARIO_IDIOMAS["seq_contador"][estado.idioma_atual].format(n=quantidade, limite=LIMITE_FILA)
        )

    def limpar_fila(self):
        # Apaga o texto e a fila salva, voltando a tela inicial ao modo normal (um link por vez)
        self.campo_links.clear()
        estado.fila_urls = []
        estado.fila_proximo = 0
        self.janela_mae.atualizar_modo_sequencial()

    def salvar_fila(self):
        links = separar_links(self.campo_links.toPlainText())

        # Campo vazio, salvar significa desligar a fila
        if not links:
            self.limpar_fila()
            self.accept()
            return

        # Recusa a fila se algum item não for um link válido, mostrando quais são (no máximo 10)
        invalidos = [link for link in links if not RE_LINK_VALIDO.match(link)]
        if invalidos:
            lista = "\n".join(f"• {item[:80]}" for item in invalidos[:10])
            caixa_mensagem(
                self,
                QMessageBox.Icon.Warning,
                DICIONARIO_IDIOMAS["msg_aviso_titulo"][estado.idioma_atual],
                f"{DICIONARIO_IDIOMAS['seq_invalidos'][estado.idioma_atual]}\n\n{lista}"
            )
            return

        if len(links) > LIMITE_FILA:
            caixa_mensagem(
                self,
                QMessageBox.Icon.Warning,
                DICIONARIO_IDIOMAS["msg_aviso_titulo"][estado.idioma_atual],
                DICIONARIO_IDIOMAS["seq_limite"][estado.idioma_atual].format(n=len(links), limite=LIMITE_FILA)
            )
            return

        # Mostra a lista completa para conferência antes de salvar
        if self.confirmar_lista(links):
            estado.fila_urls = links
            estado.fila_proximo = 0  # Fila salva de novo = recomeça do primeiro link
            self.janela_mae.atualizar_modo_sequencial()
            self.accept()

    def confirmar_lista(self, links):

        # Pop-up com o total de arquivos e a lista dos links (com barra de rolagem); devolve True se o usuário confirmar
        janela = QDialog(self)
        janela.setWindowTitle(TITULO_JANELA)
        janela.setMinimumSize(480, 340)
        layout = QVBoxLayout(janela)
        layout.setContentsMargins(18, 16, 18, 14)
        layout.setSpacing(10)

        lbl_total = QLabel(DICIONARIO_IDIOMAS["seq_confirmar_texto"][estado.idioma_atual].format(n=len(links)))
        lbl_total.setWordWrap(True)
        lbl_total.setObjectName("labelSecao")
        layout.addWidget(lbl_total)

        lista = QListWidget()
        lista.setObjectName("listaLinks")
        lista.addItems([f"{numero}. {link}" for numero, link in enumerate(links, start=1)])
        layout.addWidget(lista, stretch=1)

        # Botões Sim/Não no idioma atual
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Yes | QDialogButtonBox.StandardButton.No)
        botoes.button(QDialogButtonBox.StandardButton.Yes).setText(DICIONARIO_IDIOMAS["btn_sim"][estado.idioma_atual])
        botoes.button(QDialogButtonBox.StandardButton.No).setText(DICIONARIO_IDIOMAS["btn_nao"][estado.idioma_atual])

        # Mesmo visual dos botões da janela de fila (o estilo vem da folha de estilo da janela mãe)
        botoes.button(QDialogButtonBox.StandardButton.Yes).setObjectName("botaoPrimario")
        botoes.button(QDialogButtonBox.StandardButton.No).setObjectName("botaoSecundario")
        botoes.accepted.connect(janela.accept)
        botoes.rejected.connect(janela.reject)
        layout.addWidget(botoes)
        vestir_vidro(janela)

        confirmado = janela.exec() == QDialog.DialogCode.Accepted
        janela.deleteLater()  # Depois de fechado, apaga o pop-up da memória
        return confirmado

    def paintEvent(self, event):
        # Nos temas de vidro, o fundo da janela é a cena do tema (parada), e os painéis de vidro ficam por cima
        if estado.tema_atual in CENAS_TEMATICAS:
            pintar_fundo_cena(self)
        super().paintEvent(event)

    def atualizar_textos_e_tema(self):
        cor = TEMAS[estado.tema_atual]
        self.setWindowTitle(TITULO_JANELA)  # Barra com o título fixo do app (o nome da janela já aparece no título interno)
        self.lbl_titulo.setText(DICIONARIO_IDIOMAS["seq_titulo"][estado.idioma_atual])
        self.lbl_instrucao.setText(DICIONARIO_IDIOMAS["seq_instrucao"][estado.idioma_atual].format(limite=LIMITE_FILA))
        self.campo_links.setAccessibleName(DICIONARIO_IDIOMAS["seq_titulo"][estado.idioma_atual])
        self.campo_links.setPlaceholderText("https://...;\nhttps://...")
        self.botao_limpar_fila.setText(DICIONARIO_IDIOMAS["btn_limpar_fila"][estado.idioma_atual])
        self.botao_salvar_fila.setText(DICIONARIO_IDIOMAS["btn_salvar_fila"][estado.idioma_atual])
        self.atualizar_contador()

        # Mesmo fundo e mesmos botões da janela de Configurações (com o brilho 3D nos temas Frutiger Aero e Platinum Disc)
        if estado.tema_atual == "Frutiger Aero":
            # O vidro dos botões é pintado pelo 'aero.py', aqui eles só definem o texto
            estilo_fundo = FUNDO_DIALOGO
            estilo_btn_sec = SEM_FUNDO + f" color: {cor['cor_fonte_botoes']};"
            estilo_btn_sec_hover = SEM_FUNDO
            estilo_btn_prim = SEM_FUNDO + f" color: {cor['cor_fonte_botoes']};"
            estilo_btn_prim_hover = SEM_FUNDO
        elif estado.tema_atual == "Platinum Disc":
            estilo_fundo = "background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #222733, stop:0.5 #1A1E26, stop:1 #14171E);"
            estilo_btn_sec = "background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #647796, stop:0.48 #485975, stop:0.52 #37465F, stop:1 #435470); color: #FFFFFF; border: 1px solid #8FA3BF;"
            estilo_btn_sec_hover = "background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #788EAF, stop:0.48 #586C8C, stop:0.52 #455776, stop:1 #536886); border: 1px solid #B0C4DE;"
            estilo_btn_prim = "background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #7592B8, stop:0.48 #547298, stop:0.52 #405C80, stop:1 #4D6B90); color: #FFFFFF; border: 1px solid #A2B9D7;"
            estilo_btn_prim_hover = "background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #8BA7CE, stop:0.48 #6584AB, stop:0.52 #4F6F94, stop:1 #6080A5); border: 1px solid #C4D7F0;"
        elif estado.tema_atual in VIDRO_TEMAS:
            # A cena é pintada no paintEvent, a cor abaixo só aparece na janelinha de confirmação da lista
            estilo_fundo = f"background-color: {cor['cor_fundo_janela']};"
            estilo_btn_sec = botao_vidro(1)
            estilo_btn_sec_hover = botao_vidro(1, hover=True)
            estilo_btn_prim = botao_vidro(2)
            estilo_btn_prim_hover = botao_vidro(2, hover=True)
        else:
            estilo_fundo = f"background-color: {cor['cor_fundo_janela']};"
            estilo_btn_sec = f"background-color: {cor['cor_botao_audio']}; color: {cor['cor_fonte_botoes']}; border: 1px solid {cor['cor_da_borda_botao_audio']};"
            estilo_btn_sec_hover = f"background-color: {cor['cor_botao_audio_hover']};"
            estilo_btn_prim = f"background-color: {cor['cor_botao_video']}; color: {cor['cor_fonte_botoes']}; border: 1px solid {cor['cor_da_borda_botao_video']};"
            estilo_btn_prim_hover = f"background-color: {cor['cor_botao_video_hover']};"

        # Campo de links, vidro translúcido nos temas de vidro, cor sólida nos outros temas
        fundo_campo = VIDRO_TEMAS[estado.tema_atual]["campo"] if estado.tema_atual in VIDRO_TEMAS else cor["cor_barra_de_pesquisa"]
        dica_campo = ""
        
        if estado.tema_atual == "Frutiger Aero":
            fundo_campo = "rgba(255, 255, 255, 0.80)"
            dica_campo = f"placeholder-text-color: {cor['cor_texto_secundario']};"

        # Folga dos lados do contador, para o texto não encostar na borda da plaquinha de vidro
        folga = 10 if estado.tema_atual == "Frutiger Aero" else 0
        self.lbl_contador.setContentsMargins(folga, 0, folga, 0)

        self.setStyleSheet(f"""
            QDialog {{
                {estilo_fundo}
            }}
            QLabel {{
                background: transparent;
                color: {cor["cor_do_texto"]};
                font-family: 'Segoe UI', 'Ubuntu', 'Arial', sans-serif;
            }}
            QLabel#tituloModal {{
                font-size: 17px;
                font-weight: bold;
            }}
            QLabel#textoInstrucao {{
                color: {cor["cor_texto_secundario"]};
                font-size: 12px;
            }}
            QLabel#labelSecao {{
                font-size: 13px;
                font-weight: 600;
            }}
            QPlainTextEdit#campoLinks, QListWidget#listaLinks {{
                background-color: {fundo_campo};
                color: {cor["cor_texto_caixa_de_pesquisa"]};
                {dica_campo}
                border: 1px solid {cor["cor_borda_card"]};
                border-radius: 10px;
                padding: 8px;
                font-family: 'Segoe UI', 'Ubuntu', 'Arial', sans-serif;
                font-size: 12px;
            }}
            QPushButton#botaoSecundario {{
                {estilo_btn_sec}
                border-radius: 10px;
                padding: 8px 18px;
                font-family: 'Segoe UI', 'Ubuntu', 'Arial', sans-serif;
                font-size: 13px;
                font-weight: bold;
            }}
            QPushButton#botaoSecundario:hover {{
                {estilo_btn_sec_hover}
            }}
            QPushButton#botaoPrimario {{
                {estilo_btn_prim}
                border-radius: 10px;
                padding: 8px 18px;
                font-family: 'Segoe UI', 'Ubuntu', 'Arial', sans-serif;
                font-size: 13px;
                font-weight: bold;
            }}
            QPushButton#botaoPrimario:hover {{
                {estilo_btn_prim_hover}
            }}
        """)
        vestir_vidro(self)

# --------------------------------------------------------------------------------------------------------------------
# --- Janela Modal: Plataformas Suportadas ---
# --------------------------------------------------------------------------------------------------------------------

class DialogoPlataformas(QDialog):

    def __init__(self, parent):
        super().__init__(parent)
        self.setModal(True)
        self.construir_ui()
        self.atualizar_textos_e_tema()

    def construir_ui(self):
        layout_principal = QVBoxLayout(self)
        layout_principal.setContentsMargins(24, 22, 24, 20)
        layout_principal.setSpacing(14)

        self.lbl_titulo = QLabel()
        self.lbl_titulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_titulo.setObjectName("tituloModal")

        # Mantém a janela com pelo menos 470 px (422 + 24 de margem em cada lado), deixando o layout alargá-la
        # quando o texto do botão for maior (uma largura mínima fixa na própria janela cortaria o texto)
        self.lbl_titulo.setMinimumWidth(422)
        layout_principal.addWidget(self.lbl_titulo)

        # Card que direciona para a documentação oficial de sites suportados do yt-dlp sem listar marcas comerciais
        self.card_plataformas = QFrame()
        self.card_plataformas.setObjectName("cardInterno")
        layout_card = QVBoxLayout(self.card_plataformas)
        layout_card.setContentsMargins(20, 20, 20, 20)
        layout_card.setSpacing(12)

        self.botao_lista_oficial = QPushButton()
        self.botao_lista_oficial.setObjectName("botaoListaOficial")
        self.botao_lista_oficial.setMinimumHeight(42)
        self.botao_lista_oficial.setIconSize(QSize(26, 26))
        self.botao_lista_oficial.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.botao_lista_oficial.clicked.connect(
            lambda: webbrowser.open("https://github.com/yt-dlp/yt-dlp/blob/master/supportedsites.md")
        )
        layout_card.addWidget(self.botao_lista_oficial)

        layout_principal.addWidget(self.card_plataformas)

        self.lbl_aviso = QLabel()
        self.lbl_aviso.setWordWrap(True)
        self.lbl_aviso.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_aviso.setObjectName("textoAviso")
        layout_principal.addWidget(self.lbl_aviso)

    def paintEvent(self, event):
        
        # Nos temas de vidro, o fundo da janela é a cena do tema (parada), e os painéis de vidro ficam por cima
        if estado.tema_atual in CENAS_TEMATICAS:
            pintar_fundo_cena(self)
        super().paintEvent(event)

    def atualizar_textos_e_tema(self):
        cor = TEMAS[estado.tema_atual]
        self.setWindowTitle(TITULO_JANELA)  # Barra com o título fixo do app (o nome da janela já aparece no título interno)
        self.lbl_titulo.setText(DICIONARIO_IDIOMAS["plataformas_titulo"][estado.idioma_atual])
        self.botao_lista_oficial.setText(DICIONARIO_IDIOMAS["plataformas_texto"][estado.idioma_atual])
        # No Joint Landscape, a janela é clara mas este botão é escuro, então o ícone precisa ser o branco
        icone_lista = "github_branco.png" if estado.tema_atual == "Joint Landscape" else icone_github(cor)
        self.botao_lista_oficial.setIcon(carregar_icone_tematico(icone_lista, cor_hex=None))
        self.lbl_aviso.setText(DICIONARIO_IDIOMAS["plataformas_aviso"][estado.idioma_atual])

        estilo_aviso = ""  # Por padrão o aviso fica direto sobre o fundo, sem painel
        if estado.tema_atual == "Frutiger Aero":
            # O vidro é pintado pelo 'aero.py', aqui os widgets só definem o texto
            estilo_fundo = FUNDO_DIALOGO
            estilo_card = SEM_FUNDO_CARD
            estilo_btn = SEM_FUNDO + f" color: {cor['cor_do_texto']}; padding: 8px 16px; font-weight: bold;"
            estilo_btn_hover = SEM_FUNDO
        elif estado.tema_atual == "Platinum Disc":
            estilo_fundo = "background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #222733, stop:0.5 #1A1E26, stop:1 #14171E);"
            estilo_card = "background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba(46, 54, 68, 0.90), stop:0.5 rgba(34, 40, 52, 0.84), stop:1 rgba(24, 28, 38, 0.92)); border: 1px solid rgba(162, 185, 215, 0.85); border-radius: 14px;"
            estilo_btn = "background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #647796, stop:0.48 #485975, stop:0.52 #37465F, stop:1 #435470); color: #FFFFFF; border: 1px solid #8FA3BF; border-radius: 10px; padding: 8px 16px; font-weight: bold;"
            estilo_btn_hover = "background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #788EAF, stop:0.48 #586C8C, stop:0.52 #455776, stop:1 #536886); border: 1px solid #B0C4DE;"
        elif estado.tema_atual in VIDRO_TEMAS:
            estilo_fundo = f"background-color: {cor['cor_fundo_janela']};"
            estilo_card = painel_vidro()
            estilo_btn = botao_vidro(1) + " border-radius: 10px; padding: 8px 16px; font-weight: bold;"
            estilo_btn_hover = botao_vidro(1, hover=True)
            
            # Nestes temas, o aviso cai sobre a cidade ou os pinheiros da paisagem, então ganha um painel de vidro próprio para a leitura
            if estado.tema_atual in ("Time Moves Slow", "Forever Morning", "Seamless", "Joint Landscape"):
                estilo_aviso = painel_vidro() + " padding: 6px 12px;"
        else:
            estilo_fundo = f"background-color: {cor['cor_fundo_janela']};"
            estilo_card = f"background-color: {cor['cor_card']}; border: 1px solid {cor['cor_borda_card']}; border-radius: 14px;"
            estilo_btn = f"background-color: {cor['cor_fundo_janela']}; color: {cor['cor_do_texto']}; border: 1px solid {cor['cor_borda_card']}; border-radius: 10px; padding: 8px 16px; font-weight: bold;"
            estilo_btn_hover = f"background-color: {cor['cor_do_hover_dropdown']};"

        self.setStyleSheet(f"""
            QDialog {{
                {estilo_fundo}
            }}
            QLabel {{
                background: transparent;
            }}
            QLabel#tituloModal {{
                color: {cor["cor_do_texto"]};
                font-family: 'Segoe UI', 'Ubuntu', 'Arial', sans-serif;
                font-size: 17px;
                font-weight: bold;
            }}
            QFrame#cardInterno {{
                {estilo_card}
            }}
            QPushButton#botaoListaOficial {{
                {estilo_btn}
                font-family: 'Segoe UI', 'Ubuntu', 'Arial', sans-serif;
                font-size: 13px;
            }}
            QPushButton#botaoListaOficial:hover {{
                {estilo_btn_hover}
            }}
            QLabel#textoAviso {{
                color: {cor["cor_texto_secundario"]};
                font-family: 'Segoe UI', 'Ubuntu', 'Arial', sans-serif;
                font-size: 11px;
                font-style: italic;
                padding-top: 4px;
                {estilo_aviso}
            }}
        """)
        vestir_vidro(self)

# --------------------------------------------------------------------------------------------------------------------
# --- Janela Modal: Configurações e Sobre ---
# --------------------------------------------------------------------------------------------------------------------

class DialogoConfiguracoes(QDialog):
    def __init__(self, parent_window):
        super().__init__(parent_window)
        self.janela_mae = parent_window
        self.setModal(True)
        self._ja_exibida = False  # Vira True na primeira vez que a janela aparece (ver showEvent)
        self.construir_ui()
        self.atualizar_textos_e_tema()
        self.ajustar_tamanho()

    def area_livre_tela(self):
        # Espaço livre da tela onde a janela está (sem a barra de tarefas), descontando uma folga para a barra de título
        tela = (self.screen() or self.janela_mae.screen()).availableGeometry()
        return QSize(tela.width() - 20, tela.height() - 60)

    def ajustar_tamanho(self):

        # A janela abre com 450 x 500, mas idiomas de textos longos (ex: malaiala) precisam de mais espaço
        # Aqui ela cresce só o necessário para o conteúdo caber (nunca diminui, para respeitar quem esticou a janela),
        # mas nunca passa do espaço livre da tela, para não abrir com uma parte para fora dela
        # O ensurePolished aplica o estilo (fontes, espaçamentos) antes de medir, para a medida sair certa
        self.ensurePolished()
        # Depois de trocar o idioma, os textos novos mudam o tamanho das abas: cada layout é recalculado
        # (de dentro para fora) antes de medir a janela
        for filho in reversed(self.abas.findChildren(QWidget)):
            if filho.layout():
                filho.layout().activate()
        self.layout().activate()
        limite = self.area_livre_tela()
        self.setMinimumSize(QSize(450, 500).boundedTo(limite))
        self.resize(self.size().expandedTo(self.minimumSizeHint()).boundedTo(limite))

    def showEvent(self, event):
        super().showEvent(event)

        # Só na primeira vez que a janela aparece (minimizar e restaurar não mexe no tamanho escolhido pelo usuário)
        # No Windows, a escala da tela e as fontes só são aplicadas por completo quando a janela aparece,
        # então a medida feita no __init__ pode sair pequena, aqui meço de novo logo depois de ela ser exibida
        # (o 0 faz o Qt rodar o ajuste assim que terminar de mostrar a janela)
        if not self._ja_exibida:
            self._ja_exibida = True
            # O 'self' no meio cancela o ajuste se a janela for fechada (e apagada) antes dele rodar
            QTimer.singleShot(0, self, self.ajustar_e_centralizar)

    def ajustar_e_centralizar(self):

        # Se a janela cresceu depois de aparecer, ela cresceu só para a direita e para baixo:
        # aqui ela volta para o centro da janela principal, sem sair da área livre da tela
        tamanho_antes = self.size()
        self.ajustar_tamanho()
        if self.size() == tamanho_antes:
            return
        tela = (self.screen() or self.janela_mae.screen()).availableGeometry()
        area = self.frameGeometry()
        area.moveCenter(self.janela_mae.frameGeometry().center())
        area.moveLeft(max(tela.left(), min(area.left(), tela.right() - area.width())))
        area.moveTop(max(tela.top(), min(area.top(), tela.bottom() - area.height())))
        self.move(area.topLeft())

    def construir_ui(self):
        layout_principal = QVBoxLayout(self)
        layout_principal.setContentsMargins(18, 18, 18, 18)
        layout_principal.setSpacing(10)

        self.abas = QTabWidget()
        self.abas.setUsesScrollButtons(False)  # Sem as setinhas: a janela alarga o necessário para as 3 abas caberem
        self.abas.tabBar().setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        layout_principal.addWidget(self.abas)

        # --- Sistema ---
        self.aba_sistema = QWidget()
        self.aba_sistema.setObjectName("abaSistema")
        layout_sistema = QVBoxLayout(self.aba_sistema)
        layout_sistema.setContentsMargins(16, 20, 16, 16)
        layout_sistema.setSpacing(16)

        # Card de Preferências
        self.card_prefs = QFrame()
        self.card_prefs.setObjectName("cardInterno")
        self.card_prefs.setProperty("semVidro", True)  # No Frutiger Aero, este quadro não aparece (veja 'aero.py')
        layout_prefs = QVBoxLayout(self.card_prefs)
        layout_prefs.setContentsMargins(20, 20, 20, 22)
        layout_prefs.setSpacing(10)

        self.label_idioma = QLabel()
        self.label_idioma.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label_idioma.setObjectName("labelSecao")
        layout_prefs.addWidget(self.label_idioma)

        # Cada item mostra o nome nativo do idioma (ex: 'Deutsch') e guarda o nome interno (ex: 'German') no userData
        self.dropdown_idioma = ComboBoxModerno()

        # Sem estas duas linhas, o Qt mede o nome de todos os idiomas ao abrir a janela e, para isso, carrega as fontes
        # de todos os alfabetos de uma vez (era o que deixava o primeiro clique na engrenagem lento)
        # A primeira avisa que todas as linhas têm a mesma altura, e a segunda, que a largura não depende dos textos
        self.dropdown_idioma.view().setUniformItemSizes(True)
        self.dropdown_idioma.setSizeAdjustPolicy(ComboBoxModerno.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        for idioma in idiomas_do_menu():  # Sem os idiomas que este computador não consegue exibir
            self.dropdown_idioma.addItem(NOMES_NATIVOS[idioma], idioma)
        self.dropdown_idioma.setCurrentIndex(max(self.dropdown_idioma.findData(estado.idioma_atual), 0))
        self.dropdown_idioma.setFixedWidth(190)
        self.dropdown_idioma.setFixedHeight(38)
        self.dropdown_idioma.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        layout_prefs.addWidget(self.dropdown_idioma, alignment=Qt.AlignmentFlag.AlignCenter)

        layout_prefs.addSpacing(8)

        self.label_tema = QLabel()
        self.label_tema.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label_tema.setObjectName("labelSecao")
        layout_prefs.addWidget(self.label_tema)

        self.dropdown_tema = ComboBoxModerno()

        # Organiza a lista de temas pelo tamanho do nome (quantidade de caracteres) de forma crescente
        self.dropdown_tema.addItems(sorted(list(TEMAS.keys()), key=len))
        self.dropdown_tema.setCurrentText(estado.tema_atual)
        self.dropdown_tema.setFixedWidth(190)
        self.dropdown_tema.setFixedHeight(38)
        self.dropdown_tema.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        layout_prefs.addWidget(self.dropdown_tema, alignment=Qt.AlignmentFlag.AlignCenter)

        layout_sistema.addWidget(self.card_prefs)
        layout_sistema.addStretch(1)

        # Card do Switch de Desativar Animações posicionado entre as preferências e a limpeza
        self.card_animacoes = QFrame()
        self.card_animacoes.setObjectName("cardInterno")
        self.card_animacoes.setMinimumWidth(250)
        self.card_animacoes.setFixedHeight(44)
        layout_anim = QHBoxLayout(self.card_animacoes)
        layout_anim.setContentsMargins(16, 6, 14, 6)
        layout_anim.setSpacing(14)

        self.label_animacoes = QLabel()
        self.label_animacoes.setObjectName("labelSecao")
        layout_anim.addWidget(self.label_animacoes)
        layout_anim.addStretch(1)

        self.switch_animacoes = BotaoSwitchTema()
        self.switch_animacoes.setChecked(estado.desativar_animacoes)
        layout_anim.addWidget(self.switch_animacoes)

        layout_sistema.addWidget(self.card_animacoes, alignment=Qt.AlignmentFlag.AlignCenter)
        layout_sistema.addStretch(1)

        # Botão Salvar e Aplicar
        self.botao_salvar = QPushButton()
        self.botao_salvar.setObjectName("botaoPrimario")
        self.botao_salvar.setFixedHeight(42)
        self.botao_salvar.setMinimumWidth(190)
        self.botao_salvar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.botao_salvar.clicked.connect(self.confirmar_e_salvar)
        layout_sistema.addWidget(self.botao_salvar, alignment=Qt.AlignmentFlag.AlignCenter)

        # --- Avançado ---
        self.aba_avancado = QWidget()
        self.aba_avancado.setObjectName("abaAvancado")
        layout_avancado = QVBoxLayout(self.aba_avancado)
        layout_avancado.setContentsMargins(16, 20, 16, 16)
        layout_avancado.setSpacing(14)

        # Card de Qualidade, uma linha para o áudio e outra para o vídeo (texto à esquerda, dropdown à direita)
        self.card_qualidade = QFrame()
        self.card_qualidade.setObjectName("cardInterno")
        layout_qualidade = QVBoxLayout(self.card_qualidade)
        layout_qualidade.setContentsMargins(18, 14, 18, 14)
        layout_qualidade.setSpacing(10)

        linha_qual_audio = QHBoxLayout()
        self.label_qualidade_audio = QLabel()
        self.label_qualidade_audio.setObjectName("labelSecao")
        linha_qual_audio.addWidget(self.label_qualidade_audio)
        linha_qual_audio.addStretch(1)
        self.dropdown_qualidade_audio = ComboBoxModerno()
        self.dropdown_qualidade_audio.setFixedWidth(250)
        self.dropdown_qualidade_audio.setFixedHeight(38)
        self.dropdown_qualidade_audio.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        linha_qual_audio.addWidget(self.dropdown_qualidade_audio)
        layout_qualidade.addLayout(linha_qual_audio)

        linha_qual_video = QHBoxLayout()
        self.label_qualidade_video = QLabel()
        self.label_qualidade_video.setObjectName("labelSecao")
        linha_qual_video.addWidget(self.label_qualidade_video)
        linha_qual_video.addStretch(1)
        self.dropdown_qualidade_video = ComboBoxModerno()
        self.dropdown_qualidade_video.setFixedWidth(250)
        self.dropdown_qualidade_video.setFixedHeight(38)
        self.dropdown_qualidade_video.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        linha_qual_video.addWidget(self.dropdown_qualidade_video)
        layout_qualidade.addLayout(linha_qual_video)

        layout_avancado.addWidget(self.card_qualidade)

        # Card do Switch de Baixar Playlists (mesmo visual do switch de animações)
        self.card_playlist = QFrame()
        self.card_playlist.setObjectName("cardInterno")
        self.card_playlist.setMinimumWidth(250)
        self.card_playlist.setFixedHeight(44)
        layout_playlist = QHBoxLayout(self.card_playlist)
        layout_playlist.setContentsMargins(16, 6, 14, 6)
        layout_playlist.setSpacing(14)

        self.label_playlist = QLabel()
        self.label_playlist.setObjectName("labelSecao")
        layout_playlist.addWidget(self.label_playlist)
        layout_playlist.addStretch(1)

        self.switch_playlist = BotaoSwitchTema()
        self.switch_playlist.setChecked(estado.baixar_playlist)
        layout_playlist.addWidget(self.switch_playlist)

        layout_avancado.addWidget(self.card_playlist, alignment=Qt.AlignmentFlag.AlignCenter)

        # Card da Pasta Padrão botão de escolher a pasta, botão de limpar e o caminho para conferência
        # A pasta escolhida fica guardada aqui e só vale de verdade ao clicar em "Salvar e Aplicar"
        self.pasta_escolhida = estado.pasta_padrao

        self.card_pasta = QFrame()
        self.card_pasta.setObjectName("cardInterno")
        layout_pasta = QVBoxLayout(self.card_pasta)
        layout_pasta.setContentsMargins(18, 14, 18, 14)
        layout_pasta.setSpacing(10)

        linha_botoes_pasta = QHBoxLayout()
        linha_botoes_pasta.setSpacing(8)
        self.botao_pasta = QPushButton()
        self.botao_pasta.setObjectName("botaoSecundario")
        self.botao_pasta.setFixedHeight(40)
        self.botao_pasta.setIconSize(QSize(22, 22))
        self.botao_pasta.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.botao_pasta.clicked.connect(self.selecionar_pasta_padrao)
        linha_botoes_pasta.addWidget(self.botao_pasta, stretch=1)

        self.botao_limpar_pasta = QPushButton()
        self.botao_limpar_pasta.setObjectName("botaoSecundario")
        self.botao_limpar_pasta.setFixedSize(40, 40)
        self.botao_limpar_pasta.setStyleSheet("padding: 0px;")  # Botão só de ícone, sem o espaço interno dos botões com texto
        self.botao_limpar_pasta.setIconSize(QSize(20, 20))
        self.botao_limpar_pasta.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.botao_limpar_pasta.clicked.connect(self.limpar_pasta_padrao)
        linha_botoes_pasta.addWidget(self.botao_limpar_pasta)
        layout_pasta.addLayout(linha_botoes_pasta)

        # Campo só de leitura, mostra o caminho, mas não deixa digitar
        self.campo_pasta = QLineEdit()
        self.campo_pasta.setObjectName("campoPasta")
        self.campo_pasta.setReadOnly(True)
        self.campo_pasta.setFixedHeight(32)
        layout_pasta.addWidget(self.campo_pasta)

        layout_avancado.addWidget(self.card_pasta)
        layout_avancado.addStretch(1)

        # Botão de Limpeza de Processos (veio da aba Sistema)
        self.botao_limpar = QPushButton()
        self.botao_limpar.setObjectName("botaoSecundario")
        self.botao_limpar.setFixedHeight(42)
        self.botao_limpar.setMinimumWidth(250)
        self.botao_limpar.setIconSize(QSize(22, 22))
        self.botao_limpar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.botao_limpar.clicked.connect(self.limpar_processos)
        layout_avancado.addWidget(self.botao_limpar, alignment=Qt.AlignmentFlag.AlignCenter)

        # Segundo botão Salvar e Aplicar, faz a mesma coisa que o da aba Sistema (salva as duas abas juntas)
        self.botao_salvar_avancado = QPushButton()
        self.botao_salvar_avancado.setObjectName("botaoPrimario")
        self.botao_salvar_avancado.setFixedHeight(42)
        self.botao_salvar_avancado.setMinimumWidth(190)
        self.botao_salvar_avancado.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.botao_salvar_avancado.clicked.connect(self.confirmar_e_salvar)
        layout_avancado.addWidget(self.botao_salvar_avancado, alignment=Qt.AlignmentFlag.AlignCenter)

        # --- Sobre ---
        self.aba_sobre = QWidget()
        self.aba_sobre.setObjectName("abaSobre")
        layout_sobre = QVBoxLayout(self.aba_sobre)
        layout_sobre.setContentsMargins(16, 18, 16, 10)
        layout_sobre.setSpacing(10)

        self.label_versao = QLabel()
        self.label_versao.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label_versao.setObjectName("labelVersao")
        layout_sobre.addWidget(self.label_versao)

        self.label_disclaimer = QLabel()
        self.label_disclaimer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label_disclaimer.setWordWrap(True)
        self.label_disclaimer.setObjectName("labelDisclaimer")
        layout_sobre.addWidget(self.label_disclaimer)

        self.icone_comunidade = QLabel()
        self.icone_comunidade.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout_sobre.addWidget(self.icone_comunidade)

        self.label_creditos = QLabel()
        self.label_creditos.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label_creditos.setWordWrap(True)
        self.label_creditos.setObjectName("labelCreditos")
        layout_sobre.addWidget(self.label_creditos)

        # Card com links dos repositórios
        self.card_repos = QFrame()
        self.card_repos.setObjectName("cardInterno")
        layout_repos = QVBoxLayout(self.card_repos)
        layout_repos.setContentsMargins(16, 12, 16, 12)
        layout_repos.setSpacing(6)

        self.link_crimson = QPushButton()
        self.link_crimson.setObjectName("botaoLinkRepo")
        self.link_crimson.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.link_crimson.setIconSize(QSize(28, 28))
        self.link_crimson.clicked.connect(lambda: webbrowser.open("https://github.com/LuanDevCodes/Crimson"))
        layout_repos.addWidget(self.link_crimson)

        self.link_ytdlp = QPushButton()
        self.link_ytdlp.setObjectName("botaoLinkRepo")
        self.link_ytdlp.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.link_ytdlp.setIconSize(QSize(28, 28))
        self.link_ytdlp.clicked.connect(lambda: webbrowser.open("https://github.com/yt-dlp/yt-dlp"))
        layout_repos.addWidget(self.link_ytdlp)

        self.link_ffmpeg = QPushButton()
        self.link_ffmpeg.setObjectName("botaoLinkRepo")
        self.link_ffmpeg.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.link_ffmpeg.setIconSize(QSize(28, 28))
        self.link_ffmpeg.clicked.connect(lambda: webbrowser.open("https://github.com/BtbN/FFmpeg-Builds"))
        layout_repos.addWidget(self.link_ffmpeg)

        # Licença do Crimson e avisos das bibliotecas e ícones de terceiros (a GPL pede que o usuário saiba onde vê-los)
        self.link_licenca = QPushButton()
        self.link_licenca.setObjectName("botaoLinkRepo")
        self.link_licenca.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.link_licenca.setIconSize(QSize(28, 28))
        self.link_licenca.clicked.connect(
            lambda: webbrowser.open("https://github.com/LuanDevCodes/Crimson/blob/main/THIRD_PARTY_NOTICES.md")
        )
        layout_repos.addWidget(self.link_licenca)

        layout_sobre.addWidget(self.card_repos)
        layout_sobre.addStretch(1)

        self.marca_dagua = QLabel()
        self.marca_dagua.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.marca_dagua.setObjectName("marcaDagua")
        layout_sobre.addWidget(self.marca_dagua)

        self.abas.addTab(self.aba_sistema, "")
        self.abas.addTab(self.aba_avancado, "")
        self.abas.addTab(self.aba_sobre, "")

    def selecionar_pasta_padrao(self):

        # Abre a janela do sistema para escolher uma pasta (no Flatpak ela passa pelo portal)
        # O "pai" é a janela principal, e não esta: assim o seletor não herda o estilo das configurações
        # (dropdowns e botões coloridos) e fica igual ao "Salvar como" da tela inicial
        pasta = QFileDialog.getExistingDirectory(
            self.janela_mae,
            DICIONARIO_IDIOMAS["btn_pasta_padrao"][estado.idioma_atual],
            self.pasta_escolhida or ""
        )
        if pasta:
            self.pasta_escolhida = pasta
            self.atualizar_campo_pasta()

    def limpar_pasta_padrao(self):

        # Pede confirmação antes de apagar, para evitar um clique sem querer
        if not self.pasta_escolhida:
            return
        resposta = caixa_mensagem(
            self,
            QMessageBox.Icon.Question,
            DICIONARIO_IDIOMAS["msg_limpar_pasta_titulo"][estado.idioma_atual],
            DICIONARIO_IDIOMAS["msg_limpar_pasta_texto"][estado.idioma_atual],
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if resposta == QMessageBox.StandardButton.Yes:
            self.pasta_escolhida = ""
            self.atualizar_campo_pasta()

    def atualizar_campo_pasta(self):

        # Mostra o caminho escolhido, ou um aviso apagado (placeholder) quando não há pasta padrão
        self.campo_pasta.setText(self.pasta_escolhida)
        self.campo_pasta.setPlaceholderText(DICIONARIO_IDIOMAS["txt_sem_pasta"][estado.idioma_atual])
        self.campo_pasta.setCursorPosition(0)
        self.campo_pasta.setToolTip(self.pasta_escolhida)
        self.botao_limpar_pasta.setEnabled(bool(self.pasta_escolhida) and estado.estado_download == "parado")

    def limpar_processos(self):
        resposta = caixa_mensagem(
            self,
            QMessageBox.Icon.Question,
            DICIONARIO_IDIOMAS["msg_confirm_limpeza_titulo"][estado.idioma_atual],
            DICIONARIO_IDIOMAS["msg_confirm_limpeza_texto"][estado.idioma_atual],
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if resposta == QMessageBox.StandardButton.Yes:
            try:
                encerrar_processos_filhos()
                gc.collect()

                QMessageBox.information(
                    self,
                    DICIONARIO_IDIOMAS["msg_sucesso_limpeza_titulo"][estado.idioma_atual],
                    DICIONARIO_IDIOMAS["msg_sucesso_limpeza_texto"][estado.idioma_atual]
                )
            except Exception as erro_limpeza:
                registrar_erro("limpar_processos", erro_limpeza)

    def confirmar_e_salvar(self):
        novo_idioma = self.dropdown_idioma.currentData()  # Nome interno (ex: 'German'), e não o texto exibido ('Deutsch')
        novo_tema = self.dropdown_tema.currentText()
        novo_desativar_anim = self.switch_animacoes.isChecked()

        # Valores da aba Avançado (currentData devolve o valor interno, ex: "1080", e não o texto "1080p")
        nova_qualidade_audio = self.dropdown_qualidade_audio.currentData()
        nova_qualidade_video = self.dropdown_qualidade_video.currentData()
        novo_baixar_playlist = self.switch_playlist.isChecked()

        titulo_msg = DICIONARIO_IDIOMAS["msg_confirm_salvar_titulo"].get(estado.idioma_atual, "Confirm")
        texto_msg = DICIONARIO_IDIOMAS["msg_confirm_salvar_texto"].get(estado.idioma_atual, "Are you sure you want to save?")

        resposta = caixa_mensagem(
            self,
            QMessageBox.Icon.Question,
            titulo_msg,
            texto_msg,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if resposta == QMessageBox.StandardButton.Yes:
            if novo_tema != estado.tema_atual:
                self.janela_mae.widget_central.soltar_temas_anteriores()
                self._cenas = {}    # Cenas desta janela (veja 'pintar_fundo_cena')
            estado.idioma_atual = novo_idioma
            estado.tema_atual = novo_tema
            estado.desativar_animacoes = novo_desativar_anim
            estado.qualidade_audio = nova_qualidade_audio
            estado.qualidade_video = nova_qualidade_video
            estado.baixar_playlist = novo_baixar_playlist
            estado.pasta_padrao = self.pasta_escolhida

            salvou = salvar_configuracoes(
                estado.idioma_atual, estado.tema_atual, estado.desativar_animacoes,
                baixar_playlist=estado.baixar_playlist,
                qualidade_audio=estado.qualidade_audio,
                qualidade_video=estado.qualidade_video,
                pasta_padrao=estado.pasta_padrao
            )

            # Atualiza a janela principal e a janela de configurações em tempo real
            self.janela_mae.atualizar_idioma_ui()
            self.janela_mae.aplicar_tema()
            self.atualizar_textos_e_tema()
            self.ajustar_tamanho()  # O novo idioma ou tema pode precisar de mais espaço

            # Só diz "salvo com sucesso" se o arquivo foi gravado de verdade (ex: disco cheio ou sem permissão)
            if salvou:
                texto_sucesso = DICIONARIO_IDIOMAS["msg_sucesso_salvar_texto"].get(estado.idioma_atual, "Settings saved successfully")
                QMessageBox.information(self, DICIONARIO_IDIOMAS["msg_sucesso_titulo"][estado.idioma_atual], texto_sucesso)
            else:
                caixa_mensagem(
                    self,
                    QMessageBox.Icon.Warning,
                    DICIONARIO_IDIOMAS["msg_aviso_titulo"][estado.idioma_atual],
                    DICIONARIO_IDIOMAS["msg_erro_salvar_config"][estado.idioma_atual]
                )

    def paintEvent(self, event):
        
        # Nos temas de vidro, o fundo da janela é a cena do tema (parada), e os painéis de vidro ficam por cima
        if estado.tema_atual in CENAS_TEMATICAS:
            pintar_fundo_cena(self)
        super().paintEvent(event)

    def atualizar_textos_e_tema(self):
        cor = TEMAS[estado.tema_atual]

        self.setWindowTitle(TITULO_JANELA)  # Barra com o título fixo do app (os nomes das abas já aparecem nos botões)
        self.abas.setTabText(0, DICIONARIO_IDIOMAS["aba_sistema"][estado.idioma_atual])
        self.abas.setTabText(1, DICIONARIO_IDIOMAS["aba_avancado"][estado.idioma_atual])
        self.abas.setTabText(2, DICIONARIO_IDIOMAS["aba_sobre"][estado.idioma_atual])

        # --- Textos da aba Avançado ---
        self.label_qualidade_audio.setText(DICIONARIO_IDIOMAS["lbl_qualidade_audio"][estado.idioma_atual])
        self.label_qualidade_video.setText(DICIONARIO_IDIOMAS["lbl_qualidade_video"][estado.idioma_atual])

        # Recria os itens no idioma novo, mantendo a opção que já estava selecionada
        # (na primeira vez o dropdown está vazio, então usa o valor salvo no estado)
        audio_selecionado = self.dropdown_qualidade_audio.currentData() or estado.qualidade_audio
        video_selecionado = self.dropdown_qualidade_video.currentData() or estado.qualidade_video
        preencher_combo_qualidade(self.dropdown_qualidade_audio, ["livre"] + QUALIDADES_AUDIO, "audio", audio_selecionado)
        preencher_combo_qualidade(self.dropdown_qualidade_video, ["livre"] + QUALIDADES_VIDEO, "video", video_selecionado)

        self.label_playlist.setText(DICIONARIO_IDIOMAS["lbl_baixar_playlist"][estado.idioma_atual])
        self.switch_playlist.setAccessibleName(DICIONARIO_IDIOMAS["lbl_baixar_playlist"][estado.idioma_atual])  # Lido pelos leitores de tela
        self.switch_playlist.update()
        self.botao_pasta.setText("  " + DICIONARIO_IDIOMAS["btn_pasta_padrao"][estado.idioma_atual])
        self.botao_limpar_pasta.setToolTip(DICIONARIO_IDIOMAS["msg_limpar_pasta_titulo"][estado.idioma_atual])
        self.campo_pasta.setAccessibleName(DICIONARIO_IDIOMAS["btn_pasta_padrao"][estado.idioma_atual])
        self.botao_limpar_pasta.setAccessibleName(DICIONARIO_IDIOMAS["msg_limpar_pasta_titulo"][estado.idioma_atual])
        self.botao_salvar_avancado.setText(DICIONARIO_IDIOMAS["btn_salvar_config"][estado.idioma_atual])

        # Durante um download (rodando ou pausado) as opções que mudam o download ficam bloqueadas,
        # senão o que está na tela deixaria de bater com o que está sendo baixado
        livre_para_mudar = estado.estado_download == "parado"
        self.dropdown_qualidade_audio.setEnabled(livre_para_mudar)
        self.dropdown_qualidade_video.setEnabled(livre_para_mudar)
        self.switch_playlist.setEnabled(livre_para_mudar)
        self.botao_pasta.setEnabled(livre_para_mudar)
        self.botao_limpar.setEnabled(livre_para_mudar)  # O finalizador encerraria o FFmpeg do download em andamento
        self.atualizar_campo_pasta()

        self.label_idioma.setText(DICIONARIO_IDIOMAS["lbl_idioma"][estado.idioma_atual])
        self.label_tema.setText(DICIONARIO_IDIOMAS["lbl_tema"][estado.idioma_atual])
        self.label_animacoes.setText(DICIONARIO_IDIOMAS["lbl_desativar_animacoes"][estado.idioma_atual])
        self.switch_animacoes.setAccessibleName(DICIONARIO_IDIOMAS["lbl_desativar_animacoes"][estado.idioma_atual])
        self.switch_animacoes.update()
        self.botao_limpar.setText("  " + DICIONARIO_IDIOMAS["btn_limpar_processos"][estado.idioma_atual])
        self.botao_salvar.setText(DICIONARIO_IDIOMAS["btn_salvar_config"][estado.idioma_atual])

        self.label_versao.setText(DICIONARIO_IDIOMAS["lbl_versao"][estado.idioma_atual])
        self.label_disclaimer.setText(DICIONARIO_IDIOMAS["txt_disclaimer"][estado.idioma_atual])
        self.label_creditos.setText(DICIONARIO_IDIOMAS["lbl_creditos"][estado.idioma_atual])
        self.link_crimson.setText(DICIONARIO_IDIOMAS["link_crimson"][estado.idioma_atual])
        self.link_ytdlp.setText(DICIONARIO_IDIOMAS["link_ytdlp"][estado.idioma_atual])
        self.link_ffmpeg.setText(DICIONARIO_IDIOMAS["link_ffmpeg"][estado.idioma_atual])
        self.link_licenca.setText(DICIONARIO_IDIOMAS["link_licenca"][estado.idioma_atual])
        self.marca_dagua.setText(DICIONARIO_IDIOMAS["marca_dagua"][estado.idioma_atual])

        # Ícones recoloridos de acordo com o tema
        self.botao_limpar.setIcon(carregar_icone_tematico("limpar.png", cor_hex=cor["cor_fonte_botoes"]))
        self.botao_pasta.setIcon(carregar_icone_tematico("folder.png", cor_hex=cor["cor_fonte_botoes"]))
        self.botao_limpar_pasta.setIcon(carregar_icone_tematico("reload.png", cor_hex=cor["cor_fonte_botoes"]))

        # No Joint Landscape, os botões bloqueados ficam cor de papel, então o ícone claro sumiria: bloqueado, ele fica escuro
        if estado.tema_atual == "Joint Landscape":
            for botao, arquivo in ((self.botao_limpar, "limpar.png"), (self.botao_pasta, "folder.png"), (self.botao_limpar_pasta, "reload.png")):
                icone = QIcon(botao.icon())
                icone.addPixmap(carregar_pixmap_icone(arquivo, (96, 96), cor["cor_texto_secundario"], 0.6), QIcon.Mode.Disabled)
                botao.setIcon(icone)

        pix_comm = carregar_pixmap_icone("comunidade.png", tamanho=(72, 72), cor_hex=cor["cor_do_texto"])
        if not pix_comm.isNull():
            self.icone_comunidade.setPixmap(pix_comm)

        # O ícone do GitHub é estático e preserva sua arte e transparência originais sem recoloração dinâmica
        icone_git = carregar_icone_tematico(icone_github(cor), cor_hex=None)
        self.link_crimson.setIcon(icone_git)
        self.link_ytdlp.setIcon(icone_git)
        self.link_ffmpeg.setIcon(icone_git)
        self.link_licenca.setIcon(icone_git)

        self.dropdown_idioma.update()
        self.dropdown_tema.update()

        if estado.tema_atual == "Frutiger Aero":
            # O vidro é pintado pelo 'aero.py', aqui os widgets só definem o texto e o espaçamento
            estilo_fundo = FUNDO_DIALOGO
            estilo_card = SEM_FUNDO_CARD
            estilo_tab = SEM_FUNDO + f" color: {cor['cor_do_texto']};"
            estilo_tab_hover = SEM_FUNDO + " color: #0B63C4;"
            estilo_tab_selected = SEM_FUNDO + f" color: {cor['cor_fonte_botoes']};"
            estilo_combo = SEM_FUNDO + f" color: {cor['cor_fonte_botoes']}; padding: 4px 30px 4px 14px;"
            estilo_combo_hover = SEM_FUNDO
            estilo_btn_sec = SEM_FUNDO + f" color: {cor['cor_fonte_botoes']}; padding: 8px 18px;"
            estilo_btn_sec_hover = SEM_FUNDO
            estilo_btn_prim = SEM_FUNDO + f" color: {cor['cor_fonte_botoes']}; padding: 8px 22px;"
            estilo_btn_prim_hover = SEM_FUNDO
        elif estado.tema_atual == "Platinum Disc":
            estilo_fundo = "background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #222733, stop:0.5 #1A1E26, stop:1 #14171E);"
            estilo_card = "background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba(46, 54, 68, 0.90), stop:0.5 rgba(34, 40, 52, 0.84), stop:1 rgba(24, 28, 38, 0.92)); border: 1px solid rgba(162, 185, 215, 0.85); border-radius: 14px;"
            estilo_tab = "background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #3D4759, stop:0.48 #2B3342, stop:0.52 #202633, stop:1 #283140); color: #CBD5E1; border: 1px solid #64748B; border-radius: 9px;"
            estilo_tab_hover = "background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #505E75, stop:0.48 #3A4557, stop:0.52 #2B3545, stop:1 #354254); color: #FFFFFF; border: 1px solid #8FA3BF;"
            estilo_tab_selected = "background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #7592B8, stop:0.48 #547298, stop:0.52 #405C80, stop:1 #4D6B90); color: #FFFFFF; border: 1px solid #A2B9D7; border-radius: 9px;"
            estilo_combo = "background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #647796, stop:0.48 #485975, stop:0.52 #37465F, stop:1 #435470); color: #FFFFFF; border: 1px solid #8FA3BF; border-radius: 9px; padding: 4px 30px 4px 14px;"
            estilo_combo_hover = "background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #788EAF, stop:0.48 #586C8C, stop:0.52 #455776, stop:1 #536886); border: 1px solid #B0C4DE;"
            estilo_btn_sec = "background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #647796, stop:0.48 #485975, stop:0.52 #37465F, stop:1 #435470); color: #FFFFFF; border: 1px solid #8FA3BF; border-radius: 10px; padding: 8px 18px;"
            estilo_btn_sec_hover = "background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #788EAF, stop:0.48 #586C8C, stop:0.52 #455776, stop:1 #536886); border: 1px solid #B0C4DE;"
            estilo_btn_prim = "background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #7592B8, stop:0.48 #547298, stop:0.52 #405C80, stop:1 #4D6B90); color: #FFFFFF; border: 1px solid #A2B9D7; border-radius: 10px; padding: 8px 22px;"
            estilo_btn_prim_hover = "background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #8BA7CE, stop:0.48 #6584AB, stop:0.52 #4F6F94, stop:1 #6080A5); border: 1px solid #C4D7F0;"
        elif estado.tema_atual in VIDRO_TEMAS:
            vidro = VIDRO_TEMAS[estado.tema_atual]
            estilo_fundo = f"background-color: {cor['cor_fundo_janela']};"
            estilo_card = painel_vidro()
            
            # vidro discreto, a aba aberta fica mais clara e com a borda na cor de destaque, como um painel aceso
            estilo_tab = f"background: {vidro['aba']}; color: {cor['cor_texto_secundario']}; border: 1px solid {vidro['aba_borda']}; border-radius: 9px;"
            estilo_tab_hover = f"background: {vidro['aba_hover']}; color: {cor['cor_do_texto']}; border: 1px solid {vidro['borda_bolha']};"
            estilo_tab_selected = vidro["bolha_2"] + f" color: {cor['cor_fonte_botoes']}; border: 1px solid {vidro['destaque']}; border-radius: 9px;"
            estilo_combo = botao_vidro(1) + " border-radius: 9px; padding: 4px 30px 4px 14px;"
            estilo_combo_hover = botao_vidro(1, hover=True)
            estilo_btn_sec = botao_vidro(1) + " border-radius: 10px; padding: 8px 18px;"
            estilo_btn_sec_hover = botao_vidro(1, hover=True)
            estilo_btn_prim = botao_vidro(2) + " border-radius: 10px; padding: 8px 22px;"
            estilo_btn_prim_hover = botao_vidro(2, hover=True)
        else:
            estilo_fundo = f"background-color: {cor['cor_fundo_janela']};"
            estilo_card = f"background-color: {cor['cor_card']}; border: 1px solid {cor['cor_borda_card']}; border-radius: 14px;"
            estilo_tab =f"background-color: {cor['cor_card']}; color: {cor['cor_texto_secundario']}; border: 1px solid {cor['cor_borda_card']}; border-radius: 9px;"
            estilo_tab_hover = f"background-color: {cor['cor_do_hover_dropdown']}; color: {cor['cor_do_texto']};"
            estilo_tab_selected = f"background-color: {cor['cor_botao_video']}; color: {cor['cor_fonte_botoes']}; border: 1px solid {cor['cor_da_borda_botao_video']}; border-radius: 9px;"
            estilo_combo = f"background-color: {cor['cor_botao_audio']}; color: {cor['cor_fonte_botoes']}; border: 1px solid {cor['cor_da_borda_botao_audio']}; border-radius: 8px; padding: 4px 30px 4px 14px;"
            estilo_combo_hover = f"background-color: {cor['cor_botao_audio_hover']};"
            estilo_btn_sec = f"background-color: {cor['cor_botao_audio']}; color: {cor['cor_fonte_botoes']}; border: 1px solid {cor['cor_da_borda_botao_audio']}; border-radius: 10px; padding: 8px 18px;"
            estilo_btn_sec_hover = f"background-color: {cor['cor_botao_audio_hover']};"
            estilo_btn_prim = f"background-color: {cor['cor_botao_video']}; color: {cor['cor_fonte_botoes']}; border: 1px solid {cor['cor_da_borda_botao_video']}; border-radius: 10px; padding: 8px 22px;"
            estilo_btn_prim_hover = f"background-color: {cor['cor_botao_video_hover']};"

        # Campo da pasta padrão: de vidro no Frutiger Aero, cor sólida nos outros temas
        fundo_campo = "transparent" if estado.tema_atual == "Frutiger Aero" else cor["cor_barra_de_pesquisa"]
        borda_campo = "transparent" if estado.tema_atual == "Frutiger Aero" else cor["cor_borda_card"]
        dica_campo = f"placeholder-text-color: {cor['cor_texto_secundario']};" if estado.tema_atual == "Frutiger Aero" else ""

        folha_estilo = f"""
            QDialog {{
                {estilo_fundo}
            }}
            QTabWidget, QTabWidget::pane, QTabBar, QWidget#abaSistema, QWidget#abaAvancado, QWidget#abaSobre {{
                background: transparent;
                border: none;
            }}
            QLabel {{
                background: transparent;
            }}
            QTabWidget::pane {{
                border: none;
                background: transparent;
            }}
            QTabWidget::tab-bar {{
                alignment: center;
            }}
            QTabBar::tab {{
                {estilo_tab}
                padding: 8px 28px;
                margin: 0px 4px;
                font-family: 'Segoe UI', 'Ubuntu', 'Arial', sans-serif;
                font-size: 13px;
                font-weight: bold;
            }}
            QTabBar::tab:selected {{
                {estilo_tab_selected}
            }}
            QTabBar::tab:hover:!selected {{
                {estilo_tab_hover}
            }}
            QFrame#cardInterno {{
                {estilo_card}
            }}
            QLabel#labelSecao {{
                color: {cor["cor_do_texto"]};
                font-family: 'Segoe UI', 'Ubuntu', 'Arial', sans-serif;
                font-size: 13px;
                font-weight: 600;
            }}
            QLabel#labelVersao {{
                color: {cor["cor_do_texto"]};
                font-family: 'Segoe UI', 'Ubuntu', 'Arial', sans-serif;
                font-size: 15px;
                font-weight: bold;
            }}
            QLabel#labelDisclaimer {{
                color: {cor["cor_texto_secundario"]};
                font-family: 'Segoe UI', 'Ubuntu', 'Arial', sans-serif;
                font-size: 12px;
            }}
            QLabel#labelCreditos {{
                color: {cor["cor_do_texto"]};
                font-family: 'Segoe UI', 'Ubuntu', 'Arial', sans-serif;
                font-size: 12px;
                font-style: italic;
            }}
            QLabel#marcaDagua {{
                color: {cor["cor_do_texto_magua"]};
                font-family: 'Segoe UI', 'Ubuntu', 'Arial', sans-serif;
                font-size: 11px;
                font-style: italic;
            }}
            QComboBox {{
                {estilo_combo}
                font-family: 'Segoe UI', 'Ubuntu', 'Arial', sans-serif;
                font-size: 13px;
                font-weight: bold;
            }}
            QComboBox:hover {{
                {estilo_combo_hover}
            }}
            QComboBox::drop-down {{
                border: none;
                width: 26px;
            }}
            QComboBox::down-arrow {{
                image: none;
            }}
            {estilo_lista_dropdown(cor)}
            QPushButton#botaoSecundario {{
                {estilo_btn_sec}
                font-family: 'Segoe UI', 'Ubuntu', 'Arial', sans-serif;
                font-size: 13px;
                font-weight: bold;
            }}
            QPushButton#botaoSecundario:hover {{
                {estilo_btn_sec_hover}
            }}
            QPushButton#botaoPrimario {{
                {estilo_btn_prim}
                font-family: 'Segoe UI', 'Ubuntu', 'Arial', sans-serif;
                font-size: 13px;
                font-weight: bold;
            }}
            QPushButton#botaoPrimario:hover {{
                {estilo_btn_prim_hover}
            }}
            QPushButton#botaoLinkRepo {{
                background-color: transparent;
                color: {cor["cor_do_texto"]};
                border: none;
                border-radius: 8px;
                padding: 8px 12px;
                text-align: left;
                font-family: 'Segoe UI', 'Ubuntu', 'Arial', sans-serif;
                font-size: 13px;
                font-weight: 600;
            }}
            QPushButton#botaoLinkRepo:hover {{
                background-color: {cor["cor_do_hover_dropdown"]};
            }}
            QLineEdit#campoPasta {{
                background-color: {fundo_campo};
                color: {cor["cor_texto_caixa_de_pesquisa"]};
                {dica_campo}
                border: 1px solid {borda_campo};
                border-radius: 8px;
                padding: 2px 10px;
                font-family: 'Segoe UI', 'Ubuntu', 'Arial', sans-serif;
                font-size: 12px;
            }}
            QComboBox:disabled, QPushButton#botaoSecundario:disabled, QPushButton#botaoPrimario:disabled {{
                {estilo_desativado(cor)}
            }}
        """
        # Só aplica se mudou (ao salvar, a janela principal já chama esta função, e o segundo passe seria trabalho repetido)
        if folha_estilo != self.styleSheet():
            self.setStyleSheet(folha_estilo)
        vestir_vidro(self)