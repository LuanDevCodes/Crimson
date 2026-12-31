# Projeto Crimson - Widgets visuais personalizados (dropdown, barra de progresso, interruptor e fundo animado)
# Copyright (C) 2026 LuanDevCodes
# SPDX-License-Identifier: GPL-3.0-or-later

import random       # Usado para gerar posições e tamanhos aleatórios nas cenas animadas
import math         # Usado nas oscilações suaves (seno) das cenas animadas
import os           # Monta o caminho das fotos usadas nas cenas

from PySide6.QtWidgets import QWidget, QComboBox, QLabel, QProgressBar, QPushButton, QStyledItemDelegate
from PySide6.QtCore import Qt, QPointF, QTimer, QRectF
from PySide6.QtGui import (
    QColor, QCursor, QPainter, QPen, QPainterPath, QLinearGradient, QRadialGradient, QConicalGradient, QBrush,
    QImage, QPixmap
)

from crimson.estado import estado
from crimson.icones import caminho_icons
from crimson.temas import TEMAS, VIDRO_TEMAS, cores_desativado
from crimson.aero import _IMAGENS as IMAGENS_AERO, CenaAero, pintar_barra_progresso, pintar_fundo_texto, pintar_interruptor

class ComboBoxModerno(QComboBox):

    """
    QComboBox customizado que desenha uma seta (chevron 'v') vetorial com anti-aliasing
    perfeito tanto no Windows quanto no Linux
    """

    def __init__(self, parent=None):
        super().__init__(parent)

        # Limita a quantidade de itens visíveis para acionar a barra de rolagem estilizada
        self.setMaxVisibleItems(7)
        self.view().setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.view().setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        # O delegate padrão do QComboBox ignora as regras '::item' do stylesheet (hover, altura, cantos)
        # Com o QStyledItemDelegate, a lista passa a obedecer o visual definido em estilo_lista_dropdown()
        self.setItemDelegate(QStyledItemDelegate(self))
        self.view().viewport().setAutoFillBackground(False)

        # A lista aberta mora dentro de uma "janelinha" popup separada (container)
        # Por padrão ela é quadrada e pintada com a cor de fundo da janela, criando aquela moldura "quebrada"
        # ao redor da lista arredondada, deixo o container sem borda e transparente para só a lista aparecer
        container = self.view().window()
        container.setObjectName("popupDropdown")
        container.setWindowFlags(
            Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint | Qt.WindowType.NoDropShadowWindowHint
        )
        container.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        cor_seta = QColor(TEMAS[estado.tema_atual]["cor_fonte_botoes"])

        # Dropdown desativado, a seta fica no mesmo cinza do texto desativado
        if not self.isEnabled():
            cor_seta = QColor(cores_desativado(TEMAS[estado.tema_atual])[1])
        pen = QPen(cor_seta, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)

        # A seta fica do lado oposto ao texto: à direita normalmente, e à esquerda nos idiomas da direita para a esquerda
        cx = 18 if self.isRightToLeft() else self.width() - 18
        cy = self.height() / 2.0

        caminho = QPainterPath()
        caminho.moveTo(QPointF(cx - 4.5, cy - 2.0))
        caminho.lineTo(QPointF(cx, cy + 2.5))
        caminho.lineTo(QPointF(cx + 4.5, cy - 2.0))
        painter.drawPath(caminho)
        painter.end()

class BarraProgressoModerna(QProgressBar):

    """
    QProgressBar customizado com renderização em cápsula e anti-aliasing
    Utiliza clipping por QPainterPath para garantir que o preenchimento (chunk)
    nunca apresente cantos retos/quadrados ao atingir as bordas da barra, seja
    no carregamento inicial (indeterminado) ou no progresso de downloads (0 a 100%)
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setTextVisible(False)
        self._pos_indeterminada = 0.0
        self._direcao = 1.0
        self._timer_indeterminado = QTimer(self)
        self._timer_indeterminado.timeout.connect(self._avancar_animacao)

    def _deve_animar(self):
        janela = self.window()
        minimizada = bool(janela and janela.isMinimized())
        return (self.minimum() == 0 and self.maximum() == 0) and (not estado.desativar_animacoes) and (not minimizada)

    def sincronizar_animacao(self):
        if self._deve_animar() and self.isVisible():
            if not self._timer_indeterminado.isActive():
                self._timer_indeterminado.start(25)  # 40 FPS suave
        else:
            if self._timer_indeterminado.isActive():
                self._timer_indeterminado.stop()
            if estado.desativar_animacoes:
                self._pos_indeterminada = 0.5
        self.update()

    def _avancar_animacao(self):
        if self._deve_animar():
            self._pos_indeterminada += 0.018 * self._direcao
            if self._pos_indeterminada >= 1.0:
                self._pos_indeterminada = 1.0
                self._direcao = -1.0
            elif self._pos_indeterminada <= 0.0:
                self._pos_indeterminada = 0.0
                self._direcao = 1.0
            self.update()
        else:
            if self._timer_indeterminado.isActive():
                self._timer_indeterminado.stop()

    def setRange(self, minimo, maximo):
        super().setRange(minimo, maximo)
        self.sincronizar_animacao()

    def showEvent(self, event):
        super().showEvent(event)
        self.sincronizar_animacao()

    def hideEvent(self, event):
        super().hideEvent(event)
        if self._timer_indeterminado.isActive():
            self._timer_indeterminado.stop()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = float(self.width())
        h = float(self.height())
        raio = h / 2.0

        # Nos idiomas da direita para a esquerda, a barra é desenhada espelhada (ela enche da direita para a esquerda)
        if self.isRightToLeft():
            painter.translate(w, 0)
            painter.scale(-1, 1)

        # Caminho exato da cápsula do trilho com recuo para a borda
        ret_trilho = QRectF(1.0, 1.0, w - 2.0, h - 2.0)
        caminho_capsula = QPainterPath()
        caminho_capsula.addRoundedRect(ret_trilho, raio - 1.0, raio - 1.0)

        cor = TEMAS[estado.tema_atual]

        # Posição e largura da parte preenchida
        largura_util = w - 4.0
        if self.minimum() == 0 and self.maximum() == 0:
            largura_chunk = max(90.0, largura_util * 0.32)
            deslocamento = (largura_util - largura_chunk) * self._pos_indeterminada
            ret_chunk = QRectF(2.0 + deslocamento, 2.0, largura_chunk, h - 4.0)
        else:
            val = max(self.minimum(), min(self.maximum(), self.value()))
            faixa = self.maximum() - self.minimum()
            fracao = (val - self.minimum()) / faixa if faixa > 0 else 0.0
            largura_chunk = largura_util * fracao
            ret_chunk = QRectF(2.0, 2.0, largura_chunk, h - 4.0)

        # O Frutiger Aero tem uma barra de vidro própria (veja 'aero.py')
        if estado.tema_atual == "Frutiger Aero":
            pintar_barra_progresso(painter, w, h, ret_chunk.x(), ret_chunk.width())
            painter.end()
            return

        # Fundo e borda do trilho conforme o tema
        if estado.tema_atual in VIDRO_TEMAS:
            # Temas de vidro com trilho translúcido, deixando a cena aparecer por trás
            topo, base, borda = VIDRO_TEMAS[estado.tema_atual]["trilho"]
            grad_trilho = QLinearGradient(0, 0, 0, h)
            grad_trilho.setColorAt(0.0, QColor(*topo))
            grad_trilho.setColorAt(1.0, QColor(*base))
            brush_trilho = QBrush(grad_trilho)
            pen_borda = QPen(QColor(*borda), 1.2)
        elif estado.tema_atual == "Platinum Disc":
            grad_trilho = QLinearGradient(0, 0, 0, h)
            grad_trilho.setColorAt(0.0, QColor("#1A1E26"))
            grad_trilho.setColorAt(0.5, QColor("#282E3A"))
            grad_trilho.setColorAt(1.0, QColor("#1A1E26"))
            brush_trilho = QBrush(grad_trilho)
            pen_borda = QPen(QColor("#64748B"), 1.2)
        else:
            brush_trilho = QBrush(QColor(cor["cor_progresso_fundo"]))
            pen_borda = QPen(QColor(cor["cor_borda_card"]), 1.0)

        painter.fillPath(caminho_capsula, brush_trilho)

        # Clipping geométrico, garante que o chunk nunca ultrapasse a curvatura da cápsula
        painter.save()
        painter.setClipPath(caminho_capsula)

        if ret_chunk.width() > 0:
            if estado.tema_atual in VIDRO_TEMAS:
                # Preenchimento em "plasma" com o gradiente ocupa a barra inteira, então a cor muda conforme o progresso
                cores_plasma = VIDRO_TEMAS[estado.tema_atual]["plasma"]
                grad_chunk = QLinearGradient(0, 0, w, 0)
                grad_chunk.setColorAt(0.0, QColor(cores_plasma[0]))
                grad_chunk.setColorAt(0.5, QColor(cores_plasma[1]))
                grad_chunk.setColorAt(1.0, QColor(cores_plasma[2]))
                brush_chunk = QBrush(grad_chunk)
            elif estado.tema_atual == "Platinum Disc":
                grad_chunk = QLinearGradient(0, 0, 0, h)
                grad_chunk.setColorAt(0.0, QColor("#E2E8F0"))
                grad_chunk.setColorAt(0.20, QColor("#94A3B8"))
                grad_chunk.setColorAt(0.50, QColor("#64748B"))
                grad_chunk.setColorAt(0.52, QColor("#475569"))
                grad_chunk.setColorAt(1.0, QColor("#708CAE"))
                brush_chunk = QBrush(grad_chunk)
            else:
                brush_chunk = QBrush(QColor(cor["cor_progresso_barra"]))

            caminho_chunk = QPainterPath()
            caminho_chunk.addRoundedRect(ret_chunk, raio - 2.0, raio - 2.0)
            painter.fillPath(caminho_chunk, brush_chunk)

        painter.restore()

        # Borda externa com anti-aliasing
        painter.setPen(pen_borda)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(caminho_capsula)
        painter.end()

class LabelProgresso(QLabel):

    """
    Texto com as estatísticas do download
    No Joint Landscape, ganha uma plaquinha cor de papel atrás (a do Frutiger Aero é pintada pelo 'aero.py')
    """

    def paintEvent(self, event):
        if estado.tema_atual == "Joint Landscape":
            painter = QPainter(self)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            pintar_fundo_texto(painter, self, QColor(250, 243, 230, 225), QColor(92, 82, 68, 140))
            painter.end()
        super().paintEvent(event)    # O texto é desenhado por cima, como em um QLabel normal

class BotaoSwitchTema(QPushButton):

    """
    Interruptor (Switch) estilizado dinamicamente de acordo com o tema ativo
    Responsável por controlar se as animações do tema devem tocar ou ficar estáticas
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setAutoDefault(False)  # Sem isto, o Enter em qualquer lugar da janela liga ou desliga o interruptor
        self.setFixedSize(48, 24)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = float(self.width())
        h = float(self.height())
        raio = h / 2.0
        ativo = self.isChecked()
        cor = TEMAS[estado.tema_atual]

        # O Frutiger Aero tem um interruptor de vidro próprio (bloqueado, ele usa o cinza dos outros temas)
        if estado.tema_atual == "Frutiger Aero" and self.isEnabled():
            pintar_interruptor(painter, w, h, ativo)
            painter.end()
            return

        ret_trilho = QRectF(1.0, 1.0, w - 2.0, h - 2.0)
        caminho_trilho = QPainterPath()
        caminho_trilho.addRoundedRect(ret_trilho, raio - 1.0, raio - 1.0)

        if not self.isEnabled():
            # Switch bloqueado (ex: durante um download), trilho cinza, igual aos outros itens desativados
            fundo_cinza, _, borda_cinza = cores_desativado(cor)
            brush_trilho = QBrush(QColor(fundo_cinza))
            pen_borda = QPen(QColor(borda_cinza), 1.2)
        elif estado.tema_atual in VIDRO_TEMAS:
            vidro = VIDRO_TEMAS[estado.tema_atual]
            if ativo:
                # Ligado, brilho de "plasma" com as cores do tema
                grad_trilho = QLinearGradient(0, 0, w, 0)
                grad_trilho.setColorAt(0.0, QColor(vidro["plasma"][0]))
                grad_trilho.setColorAt(1.0, QColor(vidro["plasma"][2]))
                pen_borda = QPen(QColor(255, 255, 255, 200), 1.2)
            else:
                # Desligado, vidro translúcido
                topo, base, borda = vidro["trilho"]
                grad_trilho = QLinearGradient(0, 0, 0, h)
                grad_trilho.setColorAt(0.0, QColor(*topo))
                grad_trilho.setColorAt(1.0, QColor(*base))
                pen_borda = QPen(QColor(*borda), 1.2)
            brush_trilho = QBrush(grad_trilho)
        elif estado.tema_atual == "Platinum Disc":
            if ativo:
                grad_trilho = QLinearGradient(0, 0, 0, h)
                grad_trilho.setColorAt(0.0, QColor("#8BA7CE"))
                grad_trilho.setColorAt(0.5, QColor("#547298"))
                grad_trilho.setColorAt(1.0, QColor("#405C80"))
                pen_borda = QPen(QColor("#C4D7F0"), 1.2)
            else:
                grad_trilho = QLinearGradient(0, 0, 0, h)
                grad_trilho.setColorAt(0.0, QColor("#181C24"))
                grad_trilho.setColorAt(0.5, QColor("#252B37"))
                grad_trilho.setColorAt(1.0, QColor("#181C24"))
                pen_borda = QPen(QColor("#64748B"), 1.2)
            brush_trilho = QBrush(grad_trilho)
        else:
            if ativo:
                brush_trilho = QBrush(QColor(cor["cor_botao_video"]))
                pen_borda = QPen(QColor(cor["cor_da_borda_botao_video"]), 1.2)
            else:
                brush_trilho = QBrush(QColor(cor["cor_progresso_fundo"]))
                pen_borda = QPen(QColor(cor["cor_borda_card"]), 1.2)

        painter.setPen(pen_borda)
        painter.setBrush(brush_trilho)
        painter.drawPath(caminho_trilho)

        diametro_pino = h - 6.0
        pos_x = (w - diametro_pino - 3.0) if ativo else 3.0
        ret_pino = QRectF(pos_x, 3.0, diametro_pino, diametro_pino)

        grad_pino = QLinearGradient(0, 3.0, 0, 3.0 + diametro_pino)
        if estado.tema_atual == "Platinum Disc":
            grad_pino.setColorAt(0.0, QColor("#FFFFFF"))
            grad_pino.setColorAt(0.5, QColor("#E2E8F0"))
            grad_pino.setColorAt(1.0, QColor("#94A3B8"))
            pen_pino = QPen(QColor("#475569"), 1.0)
        else:
            grad_pino.setColorAt(0.0, QColor("#FFFFFF"))
            grad_pino.setColorAt(1.0, QColor("#E6F2FA"))
            pen_pino = QPen(QColor(0, 0, 0, 45), 1.0)

        painter.setPen(pen_pino)
        painter.setBrush(QBrush(grad_pino))
        painter.drawEllipse(ret_pino)
        painter.end()

def colar_imagem(painter, x, y, imagem, escala_tela):

    # Cola uma imagem que já está na resolução real da tela, sem ampliar nada (1 pixel da imagem = 1 pixel da tela)
    # 'escala_tela' é a escala configurada no sistema (ex: 1.5 quando o usuário usa 150%)
    painter.save()
    painter.scale(1 / escala_tela, 1 / escala_tela)
    painter.drawPixmap(round(x * escala_tela), round(y * escala_tela), imagem)
    painter.restore()

FOTOS_ABERTAS = {}   # Fotos já lidas do disco, para cada janela nova não precisar abrir o arquivo de novo

def cobrir_com_foto(arquivo, largura, altura, escala_tela, ancora=0.5):

    """
    Ajusta uma foto da pasta 'Icons' para cobrir a área inteira sem distorcer (o que sobra é cortado, mantendo o centro)
    'ancora' escolhe o pedaço que aparece quando sobra largura (0 = esquerda, 0.5 = centro, 1 = direita)
    Devolve (imagem, x, y, escala): com eles, dá para achar um ponto da foto na tela (ex: a estrela que vai piscar)
    -> ponto na tela = x + ponto na foto * escala
    """

    imagem = QImage(math.ceil(largura * escala_tela), math.ceil(altura * escala_tela), QImage.Format.Format_ARGB32_Premultiplied)
    imagem.fill(Qt.GlobalColor.transparent)
    
    if arquivo not in FOTOS_ABERTAS:
        FOTOS_ABERTAS[arquivo] = QImage(os.path.join(caminho_icons, arquivo))
    foto = FOTOS_ABERTAS[arquivo]
    
    if foto.isNull():
        return imagem, 0, 0, 1    # Se o arquivo faltar, a cena mostra só o degradê de fundo

    escala = max(largura / foto.width(), altura / foto.height())
    
    x, y = (largura - foto.width() * escala) * ancora, (altura - foto.height() * escala) / 2

    pronta = foto.scaled(
        math.ceil(foto.width() * escala * escala_tela), math.ceil(foto.height() * escala * escala_tela),
        Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation
    )

    p = QPainter(imagem)
    p.drawImage(round(x * escala_tela), round(y * escala_tela), pronta)
    p.end()
    
    return imagem, x, y, escala

def pixelizar_foto(arquivo, w, h):

    """
    Transforma uma foto em pixel art para uma janela de tamanho (w, h): encolhe bem e usa só as 48 cores do arquivo
    Devolve (imagem pequena, tamanho de cada pixel na tela, x, y, escala), com a mesma conta do 'cobrir_com_foto'
    """

    tamanho_pixel = max(3, round(w / 320))
    lw, lh = math.ceil(w / tamanho_pixel), math.ceil(h / tamanho_pixel)
    foto, x, y, escala = cobrir_com_foto(arquivo, lw, lh, 1)

    # Encolher mistura as cores vizinhas e cria tons novos, então retorno para as 48 cores da imagem original
    # (poucas cores é o que dá o aspecto de pixel art)
    paleta = FOTOS_ABERTAS[arquivo].colorTable()
    if paleta:
        foto = foto.convertToFormat(QImage.Format.Format_Indexed8, paleta, Qt.ImageConversionFlag.AvoidDither)

    # A cor do tema por baixo só aparece se o arquivo da foto faltar
    imagem = QImage(lw, lh, QImage.Format.Format_RGB32)
    imagem.fill(QColor(TEMAS[estado.tema_atual]["cor_fundo_janela"]))
    p = QPainter(imagem)
    p.drawImage(0, 0, foto)
    p.end()

    return imagem, tamanho_pixel, x, y, escala

# --------------------------------------------------------------------------------------------------------------------
# --- Cena do Tema Star Hunter (espaço profundo) ---
# --------------------------------------------------------------------------------------------------------------------

class CenaStarHunter:

    """
    Céu do tema Star Hunter, usado no fundo da janela principal (animado) e no fundo das outras janelas (parado)
    -> Fundo: foto do telescópio James Webb, sempre parada, guardada já no tamanho da janela
    -> As estrelas mais fortes da foto brilham sem sair do lugar, e outras, em 2 camadas de profundidade,
       passam devagar na frente dela (as mais próximas andam mais rápido, efeito de paralaxe)
    -> De tempos em tempos, uma estrela cadente cruza o céu
    """

    # Estrelas mais fortes da foto: (x, y, tamanho do brilho), em pixels da imagem original
    ESTRELAS_DA_FOTO = (
        (324, 767, 130), (1125, 498, 85), (1964, 910, 90), (1241, 180, 65), (1892, 730, 50), (1532, 741, 50),
        (1231, 1163, 50), (57, 1028, 55), (145, 333, 50), (434, 358, 50), (1769, 545, 50), (1332, 419, 50)
    )

    def __init__(self):
        sorteio = random.Random(7)  # o céu é sempre o mesmo, só a animação muda
        self.tempo = 0
        self.estrelas = []
        cores = [QColor(255, 255, 255), QColor(200, 220, 255), QColor(255, 236, 200), QColor(190, 255, 240)]

        # Camada 1 = distante (menor, anda pouco) | camada 2 = próxima (maior, brilhante, anda mais)
        # A camada 0 é a própria foto, que já tem milhares de estrelas
        for camada, quantidade in ((1, 40), (2, 12)):
            for _ in range(quantidade):
                self.estrelas.append({
                    "x": sorteio.random(),
                    "y": sorteio.random(),
                    "camada": camada,
                    "raio": (0.6, 1.0, 1.6)[camada] * sorteio.uniform(0.8, 1.25),
                    "brilho": (0.45, 0.7, 0.95)[camada] * sorteio.uniform(0.75, 1.0),
                    "fase": sorteio.uniform(0, 6.28),
                    "ritmo": sorteio.uniform(0.02, 0.07),
                    "cor": sorteio.choice(cores)
                })
        self.cadente = None
        self.proxima_cadente = 120  # Quadros até a primeira estrela cadente (~5 segundos)
        self.cache = None
        self.cache_tamanho = None

    def _desenhar_cache(self, w, h, escala_tela):

        # Foto do espaço, ajustada só quando a janela muda de tamanho (ou de escala)
        foto, self.foto_x, self.foto_y, self.foto_escala = cobrir_com_foto("star_hunter.jpg", w, h, escala_tela)
        self.cache = QPixmap(foto.size())
        self.cache.fill(QColor("#04121D"))    # Azul-noite, só aparece se o arquivo da foto faltar
        p = QPainter(self.cache)
        p.drawImage(0, 0, foto)
        p.end()
        self.cache_tamanho = (w, h, escala_tela)

    def avancar(self):

        # Um passo da animação (chamado ~25 vezes por segundo)
        self.tempo += 1
        deriva = (0, 0.00016, 0.00042)  # Velocidade de cada camada (paralaxe), a foto (camada 0) não se move
        for estrela in self.estrelas:
            estrela["fase"] += estrela["ritmo"]
            estrela["x"] -= deriva[estrela["camada"]]
            if estrela["x"] < -0.01:
                estrela["x"] += 1.02

        if self.cadente:
            self.cadente["vida"] += 1
            if self.cadente["vida"] > self.cadente["duracao"]:
                self.cadente = None
        else:
            self.proxima_cadente -= 1
            if self.proxima_cadente <= 0:
                angulo = math.radians(random.uniform(200, 222))  # Cai para a esquerda e para baixo
                self.cadente = {
                    "x": random.uniform(0.45, 1.0),
                    "y": random.uniform(0.02, 0.35),
                    "dx": math.cos(angulo),
                    "dy": -math.sin(angulo),
                    "vida": 0,
                    "duracao": random.randint(26, 36)
                }
                self.proxima_cadente = random.randint(140, 300)  # A próxima vem entre ~6 e ~12 segundos

    def desenhar(self, painter, w, h):

        # Foto do espaço, fixa (movimentar a imagem inteira causava enjoo)
        escala_tela = painter.device().devicePixelRatio()
        if self.cache_tamanho != (w, h, escala_tela):
            self._desenhar_cache(w, h, escala_tela)
        t = self.tempo
        colar_imagem(painter, 0, 0, self.cache, escala_tela)

        # Estrelas fortes da foto pulsando: um halo azulado que cresce e diminui, cada um no seu ritmo
        painter.setPen(Qt.PenStyle.NoPen)
        for i, (foto_x, foto_y, tamanho) in enumerate(self.ESTRELAS_DA_FOTO):
            forca = max(0.0, math.sin(t * (0.022 + i * 0.0015) + i * 1.9))
            if forca < 0.05:
                continue
            x = self.foto_x + foto_x * self.foto_escala
            y = self.foto_y + foto_y * self.foto_escala
            r = tamanho * self.foto_escala * (0.45 + 0.35 * forca)
            halo = QRadialGradient(x, y, r)
            halo.setColorAt(0.0, QColor(255, 255, 255, int(200 * forca)))
            halo.setColorAt(0.2, QColor(150, 215, 255, int(70 * forca)))
            halo.setColorAt(1.0, QColor(70, 180, 255, 0))
            painter.setBrush(QBrush(halo))
            painter.drawEllipse(QPointF(x, y), r, r)

        # Estrelas em movimento, cintilando (a camada próxima ganha um halo de luz)
        for estrela in self.estrelas:
            pisca = 0.55 + 0.45 * math.sin(estrela["fase"])
            alfa = int(255 * estrela["brilho"] * pisca)
            x, y, r = estrela["x"] * w, estrela["y"] * h, estrela["raio"]
            if estrela["camada"] == 2:
                halo = QRadialGradient(x, y, r * 5)
                cor_halo = QColor(estrela["cor"])
                cor_halo.setAlpha(int(alfa * 0.35))
                cor_fim = QColor(estrela["cor"])
                cor_fim.setAlpha(0)
                halo.setColorAt(0.0, cor_halo)
                halo.setColorAt(1.0, cor_fim)
                painter.setBrush(QBrush(halo))
                painter.drawEllipse(QPointF(x, y), r * 5, r * 5)
            cor_estrela = QColor(estrela["cor"])
            cor_estrela.setAlpha(alfa)
            painter.setBrush(cor_estrela)
            painter.drawEllipse(QPointF(x, y), r, r)

        # Estrela cadente: cabeça brilhante com uma cauda que some aos poucos
        if self.cadente:
            c = self.cadente
            progresso = c["vida"] / c["duracao"]
            velocidade = 0.028
            hx = (c["x"] + c["dx"] * velocidade * c["vida"]) * w
            hy = (c["y"] + c["dy"] * velocidade * c["vida"]) * h
            cauda = min(w, h) * 0.22
            tx, ty = hx - c["dx"] * cauda, hy - c["dy"] * cauda
            forca = math.sin(progresso * math.pi)  # Acende e apaga suavemente
            grad = QLinearGradient(hx, hy, tx, ty)
            grad.setColorAt(0.0, QColor(255, 255, 255, int(230 * forca)))
            grad.setColorAt(0.3, QColor(190, 235, 255, int(120 * forca)))
            grad.setColorAt(1.0, QColor(150, 200, 255, 0))
            painter.setPen(QPen(QBrush(grad), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawLine(QPointF(hx, hy), QPointF(tx, ty))
            painter.setPen(Qt.PenStyle.NoPen)
            brilho = QRadialGradient(hx, hy, 7)
            brilho.setColorAt(0.0, QColor(255, 255, 255, int(220 * forca)))
            brilho.setColorAt(1.0, QColor(255, 255, 255, 0))
            painter.setBrush(QBrush(brilho))
            painter.drawEllipse(QPointF(hx, hy), 7, 7)

# --------------------------------------------------------------------------------------------------------------------
# --- Cena do Tema Komoki (floresta ao amanhecer, em pixel art) ---
# --------------------------------------------------------------------------------------------------------------------

class CenaKomoki:

    """
    Floresta com o sol passando entre as árvores, usada no fundo do tema Komoki
    -> Parte fixa: uma foto real, encolhida até virar pixel art (cada pixel da arte é um quadradinho na tela)
    -> Parte animada: raios que saem do sol e pulsam, folhas caindo com a brisa e luzinhas flutuando
    -> Tudo é desenhado na mesma imagem pequena e ampliado junto, assim os efeitos também ficam pixelados
    """

    SOL = (423, 77)    # Posição do sol na foto, em pixels da imagem original

    def __init__(self):
        sorteio = random.Random(5)  # Semente fixa: as folhas e luzinhas começam sempre nos mesmos lugares
        self.tempo = 0

        # Raios de sol: ângulo (90 = reto para baixo), abertura, comprimento e fase (cada raio pulsa no seu ritmo)
        self.raios = [
            {"angulo": 152, "abertura": 5, "comprimento": 0.75, "fase": 0.0},
            {"angulo": 128, "abertura": 7, "comprimento": 1.05, "fase": 1.7},
            {"angulo": 106, "abertura": 5, "comprimento": 0.95, "fase": 3.1},
            {"angulo": 80, "abertura": 6, "comprimento": 0.90, "fase": 4.4},
            {"angulo": 52, "abertura": 5, "comprimento": 0.80, "fase": 5.3}
        ]

        # Folhas: cada uma cai, balança de um lado para o outro e gira no ar
        cores_folhas = [QColor("#8DBF5A"), QColor("#6FA64A"), QColor("#B9D36A"), QColor("#4E8A43"), QColor("#D2C35A")]
        self.folhas = []
        for _ in range(13):
            self.folhas.append(self._nova_folha(sorteio, cores_folhas, sorteio.uniform(-0.1, 1.0)))
        self.cores_folhas = cores_folhas

        # Luzinhas: pontos de luz verde que flutuam devagar e acendem e apagam
        self.luzes = []
        for _ in range(16):
            self.luzes.append({
                "x": sorteio.uniform(0.05, 0.95), "y": sorteio.uniform(0.25, 0.86),
                "fase": sorteio.uniform(0, 6.28), "ritmo": sorteio.uniform(0.015, 0.035),
                "raio": sorteio.uniform(1.6, 2.6)
            })

        self.escala = 3            # Tamanho de cada pixel da arte na tela
        self.tamanho = None        # (largura, altura) da janela para a qual a floresta foi preparada

    @staticmethod
    def _nova_folha(sorteio, cores, y_inicial):
        return {
            "x": sorteio.uniform(0.0, 1.0), "y": y_inicial,
            "velocidade": sorteio.uniform(0.0014, 0.0030),   # Queda por quadro (fração da altura)
            "amplitude": sorteio.uniform(0.0008, 0.0022),    # Quanto ela balança para os lados
            "fase": sorteio.uniform(0, 6.28), "ritmo": sorteio.uniform(0.03, 0.06),
            "angulo": sorteio.uniform(0, 360), "giro": sorteio.uniform(-2.5, 2.5),
            "tamanho": sorteio.uniform(5.5, 10.0), "cor": sorteio.choice(cores)
        }

    def _preparar(self, w, h):

        # Encolhe a foto até a resolução da arte, só quando a janela muda de tamanho
        self.floresta, self.escala, x, y, zoom = pixelizar_foto("komoki_floresta.png", w, h)
        self.sol = ((x + self.SOL[0] * zoom) * self.escala, (y + self.SOL[1] * zoom) * self.escala)
        self.tamanho = (w, h)

    def avancar(self):

        # Um passo da animação (chamado ~25 vezes por segundo)
        self.tempo += 1
        vento = 0.00035 + math.sin(self.tempo * 0.006) * 0.0006  # Brisa que vai e volta

        for folha in self.folhas:
            folha["fase"] += folha["ritmo"]
            folha["y"] += folha["velocidade"]
            folha["x"] += vento + math.cos(folha["fase"]) * folha["amplitude"]
            folha["angulo"] += folha["giro"] + vento * 900
            # Saiu da tela: volta a cair do topo, numa posição nova
            if folha["y"] > 1.05 or folha["x"] < -0.08 or folha["x"] > 1.08:
                nova = self._nova_folha(random, self.cores_folhas, random.uniform(-0.15, -0.03))
                folha.update(nova)

        for luz in self.luzes:
            luz["fase"] += luz["ritmo"]
            luz["x"] += math.sin(luz["fase"] * 0.7) * 0.0005
            luz["y"] += math.cos(luz["fase"] * 0.5) * 0.0004

    def desenhar(self, painter, w, h):
        if self.tamanho != (w, h):
            self._preparar(w, h)
        t = self.tempo

        # Os efeitos são pintados sobre uma cópia da imagem pequena, sem suavizar as bordas
        # Com o 'scale', as contas abaixo continuam usando as medidas da janela
        quadro = self.floresta.copy()
        p = QPainter(quadro)
        p.scale(1 / self.escala, 1 / self.escala)
        p.setPen(Qt.PenStyle.NoPen)
        ampliacao = self.escala / 3    # Em janelas grandes os pixels crescem, e as folhas e luzinhas crescem junto

        # Raios de sol: faixas de luz dourada que se abrem a partir do sol, pulsam e balançam
        sol_x, sol_y = self.sol
        for raio in self.raios:
            forca = 0.60 + 0.40 * math.sin(t * 0.018 + raio["fase"])
            angulo = raio["angulo"] + math.sin(t * 0.004 + raio["fase"]) * 3
            alcance = raio["comprimento"] * h
            caminho = QPainterPath(QPointF(sol_x, sol_y))
            for lado in (-1, 1):
                direcao = math.radians(angulo + raio["abertura"] * lado)
                caminho.lineTo(sol_x + math.cos(direcao) * alcance, sol_y + math.sin(direcao) * alcance)
            caminho.closeSubpath()
            luz = QRadialGradient(sol_x, sol_y, alcance)
            luz.setColorAt(0.0, QColor(255, 245, 200, int(120 * forca)))
            luz.setColorAt(0.5, QColor(255, 240, 190, int(42 * forca)))
            luz.setColorAt(1.0, QColor(255, 240, 190, 0))
            p.setBrush(QBrush(luz))
            p.drawPath(caminho)

        # Brilho do sol, que respira devagar
        raio_sol = h * (0.10 + 0.02 * math.sin(t * 0.03))
        clarao = QRadialGradient(sol_x, sol_y, raio_sol)
        clarao.setColorAt(0.0, QColor(255, 252, 225, 210))
        clarao.setColorAt(0.35, QColor(255, 240, 180, 80))
        clarao.setColorAt(1.0, QColor(255, 235, 170, 0))
        p.setBrush(QBrush(clarao))
        p.drawEllipse(QPointF(sol_x, sol_y), raio_sol, raio_sol)

        # Luzinhas flutuando (como vaga-lumes ou espíritos da floresta)
        for luz_v in self.luzes:
            brilho = 0.5 + 0.5 * math.sin(luz_v["fase"])
            x, y, r = luz_v["x"] * w, luz_v["y"] * h, luz_v["raio"] * ampliacao
            halo = QRadialGradient(x, y, r * 5)
            halo.setColorAt(0.0, QColor(215, 255, 160, int(150 * brilho)))
            halo.setColorAt(1.0, QColor(215, 255, 160, 0))
            p.setBrush(QBrush(halo))
            p.drawEllipse(QPointF(x, y), r * 5, r * 5)
            p.fillRect(QRectF(x, y, self.escala, self.escala), QColor(240, 255, 210, int(230 * brilho)))

        # Folhas caindo: cada uma gira e "vira" (o achatamento imita a folha girando em 3D)
        for folha in self.folhas:
            s = folha["tamanho"] * ampliacao
            p.save()
            p.translate(folha["x"] * w, folha["y"] * h)
            p.rotate(folha["angulo"])
            p.scale(1.0, 0.45 + 0.55 * abs(math.cos(folha["fase"] * 1.3)))
            forma = QPainterPath(QPointF(-s, 0))
            forma.quadTo(0, -s * 0.9, s, 0)
            forma.quadTo(0, s * 0.9, -s, 0)
            p.setBrush(folha["cor"])
            p.drawPath(forma)
            p.restore()
        p.end()

        # Amplia a arte para o tamanho da janela, sem suavizar (cada pixel vira um quadradinho nítido)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        painter.drawImage(QRectF(0, 0, quadro.width() * self.escala, quadro.height() * self.escala), quadro)
        painter.restore()

# --------------------------------------------------------------------------------------------------------------------
# --- Cena do Tema Time Moves Slow (fim de tarde na cidade, em pixel art) ---
# --------------------------------------------------------------------------------------------------------------------

class CenaTimeMovesSlow:

    """
    Pôr do sol na cidade, visto entre os galhos de uma árvore, onde o tempo parece ter parado
    -> Parte fixa: uma foto real transformada em pixel art (a mesma técnica do Komoki)
    -> Parte animada (bem calma, de propósito): o sol que respira, o reflexo dele na lente da "câmera",
       janelas que apagam, acendem e piscam nos prédios e um bando de passarinhos cruzando o céu
    """

    COR_SILHUETA = "#130A13"  # Quase preto, puxado para o roxo
    SOL = (457, 322)          # Posição do sol na foto, em pixels da imagem original
    TOPO_PREDIOS = 301        # Altura do prédio mais alto na foto (os passarinhos voam acima dela)
    JANELAS = ((262, 357), (246, 351), (291, 353), (146, 354), (164, 364), (70, 351), (84, 361), (8, 322), (14, 343))  # Nos prédios

    # Reflexos na lente: ficam numa linha reta que sai do sol e passa pelo centro da tela, como numa câmera de verdade
    # Cada um tem (posição na linha: 0 = sol, 1 = centro da tela, 2 = lado oposto), tamanho, tom de cinza e força
    REFLEXOS = (
        (-0.45, 0.050, 235, 80), (0.38, 0.028, 255, 125), (0.62, 0.060, 240, 72), (0.92, 0.034, 225, 88),
        (1.30, 0.095, 230, 58), (1.62, 0.042, 245, 84), (2.05, 0.130, 220, 46)
    )

    def __init__(self):
        self.tempo = 0
        self.tamanho = None       # (largura, altura) da janela para a qual a arte foi preparada
        self.escala = 3           # Tamanho de cada pixel da arte na tela
        self.acesas = [True] * len(self.JANELAS)    # Quais janelas estão com a luz acesa
        self.proxima_janela = 50    # Quadros até a próxima mudança numa janela (~2 segundos)
        self.piscando = None        # Janela que está piscando agora: [qual é, quantas piscadas faltam]
        self.bando = None           # Bando de passarinhos cruzando o céu (None quando não há nenhum)
        self.proximo_bando = 250    # Quadros até o próximo bando (~10 segundos)

    def _preparar(self, w, h):

        # Transforma a foto em pixel art e acha nela o sol e as janelas dos prédios, só quando a janela muda de tamanho
        self.paisagem, self.escala, x, y, zoom = pixelizar_foto("time_moves_slow.png", w, h)
        self.lw, self.lh = self.paisagem.width(), self.paisagem.height()
        self.sol = (x + self.SOL[0] * zoom, y + self.SOL[1] * zoom)
        self.janelas = [(int(x + jx * zoom), int(y + jy * zoom)) for jx, jy in self.JANELAS]
        self.topo_predios = int(y + self.TOPO_PREDIOS * zoom)
        self.tamanho = (w, h)

    def avancar(self):

        # Um passo da animação: quase tudo muda muito devagar, para passar a sensação de tempo parado
        self.tempo += 1
        if self.tamanho is None:
            return

        # Janelas dos prédios: a cada poucos segundos, uma delas apaga, acende ou pisca (como uma lâmpada falhando)
        self.proxima_janela -= 1
        if self.piscando:
            if self.tempo % 3 == 0:
                qual, faltam = self.piscando
                self.acesas[qual] = not self.acesas[qual]
                self.piscando = [qual, faltam - 1] if faltam > 1 else None
        elif self.proxima_janela <= 0:
            qual = random.randrange(len(self.acesas))
            if self.acesas[qual] and random.random() < 0.35:
                self.piscando = [qual, random.choice((4, 6))]    # Número par: no fim, a luz volta a ficar acesa
            elif self.acesas[qual] and sum(self.acesas) <= 4:
                self.acesas[self.acesas.index(False)] = True     # Poucas luzes acesas: em vez de apagar, acende outra
            else:
                self.acesas[qual] = not self.acesas[qual]
            self.proxima_janela = random.randint(35, 110)        # Entre ~1,5 e ~4,5 segundos

        # Bando de passarinhos voando devagar pelo céu, em formação de "V"
        if self.bando:
            self.bando["x"] += 0.25
            if self.bando["x"] > self.lw + 30:
                self.bando = None
        else:
            self.proximo_bando -= 1
            if self.proximo_bando <= 0:
                self.bando = self._novo_bando()
                self.proximo_bando = random.randint(700, 1600)  # O próximo vem entre ~30 e ~60 segundos

    def _novo_bando(self):

        # Monta a formação: o líder na frente e os outros atrás, alternando entre os dois lados do "V"
        # Cada passarinho tem um pequeno desvio e uma fase própria, para as asas não baterem todas juntas
        # O bando voa no alto do céu ou logo acima dos prédios, as duas faixas que não ficam atrás dos cards
        membros = [(0, 0, random.randint(0, 15))]
        for i in range(1, random.randint(4, 7)):
            fileira = (i + 1) // 2
            lado = 1 if i % 2 else -1
            membros.append((-6 * fileira + random.randint(-1, 1), lado * fileira + random.randint(-1, 0), random.randint(0, 15)))
        altura = random.choice((int(self.lh * random.uniform(0.05, 0.08)), self.topo_predios - 5))
        return {"x": -10.0, "y": altura, "membros": membros}

    def _reflexo_lente(self, p, sol_x, sol_y):

        # Efeito de apontar uma câmera para o sol: a luz bate nas lentes e forma manchas claras em linha reta
        # -> Uma onda de brilho sai do sol e passa de mancha em mancha (~8 segundos cada volta)
        # -> A fileira toda estica e encolhe bem pouco, como se a câmera estivesse na mão de alguém
        centro_x, centro_y = self.lw / 2, self.lh / 2
        balanco = 1 + 0.05 * math.sin(self.tempo * 0.013)
        
        for posicao, tamanho, cinza, forca in self.REFLEXOS:
            onda = 0.5 + 0.5 * math.sin(self.tempo * 0.031 - abs(posicao) * 1.9)
            alfa = int(forca * (0.30 + 0.70 * onda))
            posicao *= balanco
            x = sol_x + (centro_x - sol_x) * posicao
            y = sol_y + (centro_y - sol_y) * posicao
            raio = max(2, tamanho * self.lh)

            # Cada mancha são dois hexágonos (o formato da abertura da lente), um dentro do outro, em degraus de luz
            for fracao, divisor in ((1.0, 2), (0.62, 3)):
                hexagono = QPainterPath(QPointF(x + raio * fracao, y))
                for canto in range(1, 6):
                    direcao = canto * math.pi / 3
                    hexagono.lineTo(x + math.cos(direcao) * raio * fracao, y + math.sin(direcao) * raio * fracao)
                hexagono.closeSubpath()
                p.setBrush(QColor(cinza, cinza, cinza, alfa // divisor))
                p.drawPath(hexagono)

        # Risco de luz na horizontal, saindo do sol para os dois lados (curto, para não passar atrás do texto do progresso)
        comprimento = self.lw * 0.12
        risco = QLinearGradient(sol_x - comprimento, 0, sol_x + comprimento, 0)
        risco.setColorAt(0.0, QColor(255, 255, 255, 0))
        risco.setColorAt(0.5, QColor(255, 255, 255, int(120 + 60 * math.sin(self.tempo * 0.031))))    # A onda começa aqui
        risco.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.fillRect(QRectF(int(sol_x - comprimento), int(sol_y), int(comprimento * 2), 1), risco)

    def desenhar(self, painter, w, h):
        if self.tamanho != (w, h):
            self._preparar(w, h)

        # Monta o quadro na resolução da arte: paisagem, sol, passarinhos, janelas e reflexos na lente
        quadro = self.paisagem.copy()
        p = QPainter(quadro)  # Sem antialiasing: as bordas ficam "quadradas", como na pixel art
        p.setPen(Qt.PenStyle.NoPen)

        # Brilho do sol, que respira devagar
        sol_x, sol_y = self.sol
        raio_sol = self.lh * (0.20 + 0.02 * math.sin(self.tempo * 0.015))
        brilho = QRadialGradient(sol_x, sol_y, raio_sol)
        brilho.setColorAt(0.0, QColor(255, 214, 120, int(120 + 35 * math.sin(self.tempo * 0.015))))
        brilho.setColorAt(0.4, QColor(255, 150, 70, 50))
        brilho.setColorAt(1.0, QColor(255, 120, 60, 0))
        p.setBrush(QBrush(brilho))
        p.drawEllipse(QPointF(sol_x, sol_y), raio_sol, raio_sol)

        if self.bando:
            cor_passaro = QColor(self.COR_SILHUETA)
            for dx, dy, fase in self.bando["membros"]:
                # Cada passarinho sobe e desce um pouquinho e bate as asas no seu próprio ritmo
                x = int(self.bando["x"] + dx)
                y = int(self.bando["y"] + dy + math.sin((self.tempo + fase) * 0.05))
                p.fillRect(x, y, 1, 1, cor_passaro)
                if ((self.tempo + fase) // 8) % 2 == 0:   # Asas para cima
                    p.fillRect(x - 2, y - 1, 2, 1, cor_passaro)
                    p.fillRect(x + 1, y - 1, 2, 1, cor_passaro)
                else:                                      # Asas abertas
                    p.fillRect(x - 2, y, 2, 1, cor_passaro)
                    p.fillRect(x + 1, y, 2, 1, cor_passaro)

        # Janelas acesas (amarelo quente)
        for acesa, (jx, jy) in zip(self.acesas, self.janelas):
            if acesa:
                p.fillRect(jx, jy, 1, 1, QColor(255, 206, 96))

        self._reflexo_lente(p, sol_x, sol_y)
        p.end()

        # Amplia a arte para o tamanho da janela, sem suavizar (cada pixel vira um quadradinho nítido)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        painter.drawImage(QRectF(0, 0, self.lw * self.escala, self.lh * self.escala), quadro)
        painter.restore()

# --------------------------------------------------------------------------------------------------------------------
# --- Cena do Tema Forever Morning (manhã no campo, pixel art do Misoshiru Studio) ---
# --------------------------------------------------------------------------------------------------------------------

class CenaForeverMorning:

    """
    Manhã de céu limpo com uma cidade ao longe, montada com as camadas originais
    -> Parte fixa: céu, cidade e campo
    -> Parte animada: as nuvens passam bem devagar, os dois cometas cintilam e, raramente, uma nave quebrada cruza o céu
    """

    LARGURA, ALTURA = 252, 108    # Tamanho das camadas, em "pixels de arte"

    # Pedaços animados: (arquivo, x, y, largura, altura) de cada um dentro da sua camada
    PEDACOS = {
        "nuvens":    ("forever_nuvens.png", 0, 58, 252, 40),
        "rastros":   ("forever_rastros.png", 45, 7, 56, 57),
        "cometa_1":  ("forever_cometas.png", 90, 20, 20, 14),
        "cometa_2":  ("forever_cometas.png", 90, 40, 20, 26),
        "nave":      ("forever_nave.png", 109, 18, 90, 47)
    }

    def __init__(self):
        self.tempo = 0
        self.tamanho = None         # (largura, altura, escala da tela) para o qual as camadas foram preparadas
        self.nuvem_x = 0.0          # Quanto as nuvens já andaram (em pixels de arte)
        self.nave_x = None          # Posição da nave (None quando ela não está no céu)
        self.proxima_nave = 1100    # Quadros até a nave passar (~45 segundos)

    def _camada(self, arquivo, x, y, largura, altura):

        # Abre uma camada, recorta o pedaço e amplia sem suavizar (cada pixel vira um quadradinho nítido)
        if arquivo not in FOTOS_ABERTAS:
            FOTOS_ABERTAS[arquivo] = QImage(os.path.join(caminho_icons, arquivo))
        fator = self.pixel * self.escala_tela
        pedaco = FOTOS_ABERTAS[arquivo].copy(x, y, largura, altura)
        
        if pedaco.isNull():
            # Se o arquivo faltar, essa camada fica invisível e o resto da cena continua funcionando
            pedaco = QImage(largura, altura, QImage.Format.Format_ARGB32_Premultiplied)
            pedaco.fill(Qt.GlobalColor.transparent)
        
        return QPixmap.fromImage(pedaco.scaled(round(largura * fator), round(altura * fator)))

    def _preparar(self, w, h, escala_tela):

        # Monta as imagens prontas, só quando a janela muda de tamanho. A arte fica encostada embaixo e no centro
        self.escala_tela = escala_tela
        self.pixel = max(3, round(w / 320))
        self.x0 = (w - self.LARGURA * self.pixel) / 2
        self.y0 = h - self.ALTURA * self.pixel
        self.pedacos = {nome: self._camada(*dados) for nome, dados in self.PEDACOS.items()}

        # Céu: a camada dos artistas, com a cor do topo dela completando o que faltar em cima
        self.ceu = QPixmap(math.ceil(w * escala_tela), math.ceil(h * escala_tela))
        self.ceu.fill(QColor(115, 174, 204))
        p = QPainter(self.ceu)
        ceu = self._camada("forever_ceu.png", 0, 0, self.LARGURA, self.ALTURA)
        p.drawTiledPixmap(0, round(self.y0 * escala_tela), self.ceu.width(), ceu.height(), ceu)
        p.end()

        # Chão: cidade e campo (os últimos 23 pixels da arte), repetidos para os lados quando a janela é larga
        chao = self._camada("forever_cidade.png", 0, 85, self.LARGURA, 23)
        p = QPainter(chao)
        p.drawPixmap(0, 0, self._camada("forever_campo.png", 0, 85, self.LARGURA, 23))
        p.end()
        self.chao = QPixmap(self.ceu.width(), chao.height())
        self.chao.fill(Qt.GlobalColor.transparent)
        p = QPainter(self.chao)
        p.drawTiledPixmap(0, 0, self.chao.width(), self.chao.height(), chao, round(-self.x0 * escala_tela) % chao.width(), 0)
        p.end()
        self.tamanho = (w, h, escala_tela)

    def avancar(self):

        # Um passo da animação (chamado ~25 vezes por segundo)
        self.tempo += 1
        self.nuvem_x = (self.nuvem_x + 0.022) % self.LARGURA
        
        if self.tamanho is None:
            return
        
        if self.nave_x is None:
            self.proxima_nave -= 1
            if self.proxima_nave <= 0:
                self.nave_x = -self.x0 / self.pixel - 92    # Começa fora da tela, à esquerda (a nave tem 90 de largura)
        else:
            self.nave_x += 0.24
            if self.x0 + self.nave_x * self.pixel > self.tamanho[0]:
                self.nave_x = None
                self.proxima_nave = random.randint(3000, 6000)    # A próxima vem entre ~2 e ~4 minutos

    def _colar(self, painter, nome, x, y, opacidade=1.0):

        # Desenha um pedaço na posição dada em pixels de arte
        painter.setOpacity(opacidade)
        colar_imagem(painter, self.x0 + x * self.pixel, self.y0 + y * self.pixel, self.pedacos[nome], self.escala_tela)
        painter.setOpacity(1.0)

    def desenhar(self, painter, w, h):
        escala_tela = painter.device().devicePixelRatio()
        
        if self.tamanho != (w, h, escala_tela):
            self._preparar(w, h, escala_tela)
        t = self.tempo
        colar_imagem(painter, 0, 0, self.ceu, escala_tela)

        # Nave quebrada, flutuando de leve
        if self.nave_x is not None:
            self._colar(painter, "nave", self.nave_x, 22 + math.sin(t * 0.02) * 1.5)

        # Cometas cintilando, cada um no seu ritmo, e os rastros com um brilho mais calmo
        # O '+ 8' desce os dois um pouco em relação à arte original, para aparecerem abaixo dos cards
        self._colar(painter, "rastros", 45, 7 + 8, 0.72 + 0.28 * math.sin(t * 0.035))
        self._colar(painter, "cometa_1", 90, 20 + 8, 0.62 + 0.38 * math.sin(t * 0.11))
        self._colar(painter, "cometa_2", 90, 40 + 8, 0.68 + 0.32 * math.sin(t * 0.08 + 2))

        # Nuvens: as pontas da imagem se encaixam, então basta repetir para os lados
        x = -self.nuvem_x
        while self.x0 + x * self.pixel > 0:
            x -= self.LARGURA
        while self.x0 + x * self.pixel < w:
            self._colar(painter, "nuvens", x, 58)
            x += self.LARGURA
        colar_imagem(painter, 0, h - 23 * self.pixel, self.chao, escala_tela)

# --------------------------------------------------------------------------------------------------------------------
# --- Cena do Tema Seamless (montanhas no inverno, arte do PWL) ---
# --------------------------------------------------------------------------------------------------------------------

class CenaSeamless:

    """
    Montanhas e pinheiros no inverno, montados com as camadas originais do artista
    -> Parte fixa: céu, montanhas e duas fileiras de pinheiros
    -> Parte animada: nuvens bem lentas, névoa passando entre as fileiras de pinheiros e neve caindo
    """

    LARGURA = 1920             # Largura da arte, em pixels
    LINHA_PINHEIROS = 682      # Altura (na arte) onde começam os pinheiros da frente

    # Camadas: (arquivo, altura na arte onde ela começa)
    CAMADAS = {
        "nuvens":    ("seamless_nuvens.png", 438),
        "montanhas": ("seamless_montanhas.png", 394),
        "longe":     ("seamless_pinheiros_longe.png", 612),
        "perto":     ("seamless_pinheiros_perto.png", 682)
    }

    def __init__(self):
        sorteio = random.Random(12)  # Semente fixa: a neve e a névoa começam sempre nos mesmos lugares
        self.tempo = 0
        self.tamanho = None          # (largura, altura, escala da tela) para o qual as camadas foram preparadas
        self.nuvem_x = 0.0           # Quanto as nuvens já andaram (fração da largura da arte)

        # Flocos de neve em 3 distâncias: os de longe são pequenos e lentos, os de perto são maiores e mais rápidos
        self.flocos = []
        for distancia, quantidade in ((0, 46), (1, 30), (2, 14)):
            for _ in range(quantidade):
                self.flocos.append({
                    "x": sorteio.random(), "y": sorteio.random(),
                    "raio": (0.9, 1.5, 2.4)[distancia] * sorteio.uniform(0.85, 1.2),
                    "velocidade": (0.0011, 0.0017, 0.0025)[distancia] * sorteio.uniform(0.85, 1.15),
                    "opacidade": (0.65, 0.80, 0.95)[distancia],
                    "fase": sorteio.uniform(0, 6.28), "ritmo": sorteio.uniform(0.012, 0.028)
                })

        # Névoa: cada faixa tem posição, altura (em relação à linha dos pinheiros), tamanho, velocidade e camada
        self.nevoas = [
            {"x": 0.05, "altura": -0.05, "largura": 0.75, "velocidade": 0.00016, "atras_de": "longe"},
            {"x": 0.70, "altura": -0.02, "largura": 0.60, "velocidade": 0.00022, "atras_de": "longe"},
            {"x": 0.35, "altura": 0.03, "largura": 0.85, "velocidade": 0.00030, "atras_de": "perto"},
            {"x": 1.00, "altura": 0.05, "largura": 0.65, "velocidade": 0.00024, "atras_de": "perto"}
        ]

    def _preparar(self, w, h, escala_tela):

        # Amplia ou reduz as camadas, só quando a janela muda de tamanho
        # Os pinheiros da frente ficam sempre a 85% da altura da janela, para as montanhas aparecerem abaixo dos cards
        self.escala = max(w / self.LARGURA, h * 0.00082)
        self.x0 = (w - self.LARGURA * self.escala) / 2
        self.y0 = h * 0.85 - self.LINHA_PINHEIROS * self.escala
        self.camadas = {}
        
        for nome, (arquivo, _) in self.CAMADAS.items():
            if arquivo not in FOTOS_ABERTAS:
                FOTOS_ABERTAS[arquivo] = QImage(os.path.join(caminho_icons, arquivo)).convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
            imagem = FOTOS_ABERTAS[arquivo]
            
            if imagem.isNull():
                self.camadas[nome] = QPixmap()    # Se o arquivo faltar, essa camada fica invisível
                continue
            self.camadas[nome] = QPixmap.fromImage(imagem.scaled(
                round(imagem.width() * self.escala * escala_tela), round(imagem.height() * self.escala * escala_tela),
                Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation
            ))

        # Céu: azul-gelo no alto (para a neve aparecer), chegando na cor original da arte perto das montanhas
        self.ceu = QPixmap(math.ceil(w * escala_tela), math.ceil(h * escala_tela))
        p = QPainter(self.ceu)
        grad = QLinearGradient(0, 0, 0, self.ceu.height())
        grad.setColorAt(0.0, QColor("#B4C9D9"))
        grad.setColorAt(0.70, QColor("#EEF1F4"))
        p.fillRect(self.ceu.rect(), grad)
        p.end()

        # Névoa: uma mancha oval bem suave para cada faixa, desenhada uma vez e só colada depois
        for nevoa in self.nevoas:
            largura, altura = nevoa["largura"] * w, h * 0.17
            mancha = QPixmap(math.ceil(largura * escala_tela), math.ceil(altura * escala_tela))
            mancha.fill(Qt.GlobalColor.transparent)
            p = QPainter(mancha)
            p.scale(mancha.width() / 200, mancha.height() / 200)    # Estica o círculo até virar uma faixa
            brilho = QRadialGradient(100, 100, 100)
            brilho.setColorAt(0.0, QColor(238, 243, 247, 175))
            brilho.setColorAt(0.5, QColor(238, 243, 247, 80))
            brilho.setColorAt(1.0, QColor(238, 243, 247, 0))
            p.fillRect(QRectF(0, 0, 200, 200), brilho)
            p.end()
            nevoa["imagem"] = mancha
        self.tamanho = (w, h, escala_tela)

    def avancar(self):

        # Um passo da animação (chamado ~25 vezes por segundo)
        self.tempo += 1
        self.nuvem_x = (self.nuvem_x + 0.00006) % 1.0
        for nevoa in self.nevoas:
            nevoa["x"] += nevoa["velocidade"]
            if nevoa["x"] > 1.0:
                nevoa["x"] = -nevoa["largura"]    # Saiu pela direita então volta pela esquerda
        vento = math.sin(self.tempo * 0.004) * 0.0004    # Brisa que vai e volta
        for floco in self.flocos:
            floco["fase"] += floco["ritmo"]
            floco["y"] += floco["velocidade"]
            # Vai de -0.01 a 1.01 (e não de 0 a 1), para o floco só trocar de lado quando já saiu inteiro da tela
            floco["x"] = (floco["x"] + vento + math.sin(floco["fase"]) * 0.0005 + 0.01) % 1.02 - 0.01
            if floco["y"] > 1.02:
                floco["y"] = -0.02
                floco["x"] = random.random()

    def _colar_camada(self, painter, nome, w, deslocamento=0.0):

        # Cola uma camada, repetindo para os lados se precisar (as pontas da arte se encaixam)
        imagem = self.camadas[nome]
        if imagem.isNull():
            return
        largura = imagem.width() / self.tamanho[2]
        x = self.x0 - deslocamento * largura
        while x > 0:
            x -= largura
        while x < w:
            colar_imagem(painter, x, self.y0 + self.CAMADAS[nome][1] * self.escala, imagem, self.tamanho[2])
            x += largura

    def desenhar(self, painter, w, h):
        escala_tela = painter.device().devicePixelRatio()
        
        if self.tamanho != (w, h, escala_tela):
            self._preparar(w, h, escala_tela)
        colar_imagem(painter, 0, 0, self.ceu, escala_tela)

        # De trás para a frente: nuvens, montanhas, névoa, pinheiros de longe, névoa e pinheiros de perto
        self._colar_camada(painter, "nuvens", w, -self.nuvem_x)
        self._colar_camada(painter, "montanhas", w)
        
        for nome in ("longe", "perto"):
            for nevoa in self.nevoas:
                if nevoa["atras_de"] == nome:
                    y = h * (0.85 + nevoa["altura"]) - h * 0.085    # 0.085 = metade da altura da faixa
                    colar_imagem(painter, nevoa["x"] * w, y, nevoa["imagem"], escala_tela)
            self._colar_camada(painter, nome, w)

        # Neve
        painter.setPen(Qt.PenStyle.NoPen)
        ampliacao = max(1.0, min(w / 1000, 1.6))    # Flocos um pouco maiores em janelas grandes
        for floco in self.flocos:
            painter.setBrush(QColor(255, 255, 255, int(255 * floco["opacidade"])))
            r = floco["raio"] * ampliacao
            painter.drawEllipse(QPointF(floco["x"] * w, floco["y"] * h), r, r)

# --------------------------------------------------------------------------------------------------------------------
# --- Cena do Tema Joint Landscape (pintura chinesa a nanquim, de Shen Zhou e Wen Zhengming) ---
# --------------------------------------------------------------------------------------------------------------------

class CenaJointLandscape:

    """
    Trecho de um rolo da dinastia Ming, começado por Shen Zhou e terminado pelo aluno dele, Wen Zhengming
    -> Parte fixa: a pintura original, sem alterar as cores
    -> Parte animada é um vento suave, que aparece como pinceladas claras e empurra as folhas que caem
    """

    # Cores das folhas: vermelho-cinábrio (como os carimbos das pinturas), um tom de outono e tinta nanquim
    CORES_FOLHAS = ("#B03A28", "#B03A28", "#BF6A3C", "#3A352E")

    def __init__(self):
        sorteio = random.Random(5)  # Semente fixa: as folhas e o vento começam sempre nos mesmos lugares
        self.tempo = 0
        self.tamanho = None         # (largura, altura, escala da tela) para o qual a pintura foi preparada

        self.folhas = []
        for i in range(16):
            self.folhas.append({
                "x": sorteio.random(), "y": sorteio.random(),
                "tamanho": sorteio.uniform(4.0, 7.5),
                "queda": sorteio.uniform(0.0009, 0.0018),
                "fase": sorteio.uniform(0, 6.28), "ritmo": sorteio.uniform(0.025, 0.05),
                "giro": sorteio.uniform(0, 360),
                "cor": QColor(self.CORES_FOLHAS[i % len(self.CORES_FOLHAS)])
            })

        # Sopros de vento: 'avanco' vai de 0 (começou) a 1 (sumiu), e os valores negativos são a espera entre um e outro
        self.ventos = []
        for i in range(3):
            self.ventos.append({
                "x": (0.42, 0.05, 0.30)[i], "y": (0.84, 0.70, 0.15)[i],
                "tamanho": sorteio.uniform(0.8, 1.1), "avanco": -0.5 * i
            })
        self.tracos = (self._criar_traco(com_espiral=True), self._criar_traco(com_espiral=False))

        # Desenho de uma folha: duas curvas que se encontram nas pontas (o tamanho é ajustado na hora de desenhar)
        self.folha = QPainterPath(QPointF(-1, 0))
        self.folha.quadTo(QPointF(-0.1, -0.75), QPointF(1, 0))
        self.folha.quadTo(QPointF(-0.1, 0.55), QPointF(-1, 0))

    def _criar_traco(self, com_espiral):

        # Caminho de um sopro: uma onda suave que, no traço principal, termina enrolada (o jeito clássico de desenhar o vento)
        # Os pontos são calculados uma vez só, com x indo de 0 a cerca de 0.4 (fração da largura da janela)
        x, y, pontos = 0.0, 0.0 if com_espiral else 0.018, []
        for i in range(100):
            pontos.append((x, y))
            parte = i / 100
            direcao, passo = math.sin(parte * 7) * 0.22, 0.0055
            if com_espiral and parte > 0.68:
                volta = (parte - 0.68) / 0.32
                direcao -= volta * 7.0                   # Vai virando para cima e para trás...
                passo *= 1 - 0.75 * volta                # ...com passos cada vez menores, fechando a espiral
            x += math.cos(direcao) * passo
            y += math.sin(direcao) * passo
        return pontos if com_espiral else pontos[12:78]

    def avancar(self):

        # Um passo da animação (chamado ~25 vezes por segundo)
        self.tempo += 1
        forca = 0.5 + 0.5 * math.sin(self.tempo * 0.012)    # O vento aumenta e diminui devagar (0 = calmo, 1 = mais forte)

        for folha in self.folhas:
            folha["fase"] += folha["ritmo"]
            folha["giro"] += 0.4 + 1.0 * forca
            folha["y"] += folha["queda"] * (1 - 0.35 * forca)
            folha["x"] += 0.0003 + 0.0013 * forca + math.sin(folha["fase"]) * 0.0007
            if folha["y"] > 1.04 or folha["x"] > 1.04:
                # Saiu da tela, então volta pelo alto ou pelo lado esquerdo (de onde o vento vem)
                if random.random() < 0.65:
                    folha["x"], folha["y"] = random.uniform(-0.1, 0.9), -0.04
                else:
                    folha["x"], folha["y"] = -0.04, random.uniform(0.0, 0.7)

        for vento in self.ventos:
            vento["avanco"] += 0.004 + 0.003 * forca
            if vento["avanco"] > 1:
                vento["avanco"] = -random.uniform(0.2, 0.9)
                vento["x"] = random.uniform(-0.05, 0.65)
                vento["y"] = random.choice((random.uniform(0.08, 0.18), random.uniform(0.68, 0.90)))    # Longe dos cards
                vento["tamanho"] = random.uniform(0.8, 1.1)

    def _desenhar_vento(self, painter, vento, w, h):

        # O pedaço visível corre ao longo do caminho, fino e transparente nas pontas, mais forte no meio
        escala = vento["tamanho"] * min(w, h * 1.6)
        visivel = 62
        for pontos, forca in zip(self.tracos, (200, 130)):
            fim = vento["avanco"] * (len(pontos) + visivel)
            anterior = None
            for i in range(max(0, int(fim - visivel)), min(len(pontos), int(fim))):
                ponto = QPointF(vento["x"] * w + pontos[i][0] * escala, vento["y"] * h + pontos[i][1] * escala)
                if anterior is not None:
                    meio = math.sin((fim - i) / visivel * math.pi)
                    caneta = QPen(QColor(255, 251, 240, max(0, int(forca * meio))), 0.7 + 1.6 * max(0, meio))
                    caneta.setCapStyle(Qt.PenCapStyle.FlatCap)    # Pontas retas, para os pedacinhos não se sobreporem
                    painter.setPen(caneta)
                    painter.drawLine(anterior, ponto)
                anterior = ponto

    def desenhar(self, painter, w, h):
        escala_tela = painter.device().devicePixelRatio()

        # Ajusta a pintura ao tamanho da janela só quando ele muda (usa o lado direito dela, que deixa a rocha no centro)
        if self.tamanho != (w, h, escala_tela):
            self.pintura = QPixmap(math.ceil(w * escala_tela), math.ceil(h * escala_tela))
            self.pintura.fill(QColor("#D9CDB6"))    # Cor de papel, aparece sozinha se o arquivo faltar
            p = QPainter(self.pintura)
            p.drawImage(0, 0, cobrir_com_foto("joint_landscape.jpg", w, h, escala_tela, ancora=1.0)[0])

            # Névoa cor de papel atrás do título, no céu, para o texto não se perder nos galhos (330 x 62 px, no meio da janela)
            p.scale(escala_tela, escala_tela)
            p.translate(w / 2, 40)
            p.scale(330 / 200, 62 / 200)      # Estica o círculo até virar uma faixa
            nevoa = QRadialGradient(0, 0, 100)
            nevoa.setColorAt(0.0, QColor(238, 229, 211, 225))
            nevoa.setColorAt(0.6, QColor(238, 229, 211, 190))
            nevoa.setColorAt(1.0, QColor(238, 229, 211, 0))
            p.fillRect(QRectF(-100, -100, 200, 200), nevoa)
            p.end()
            self.tamanho = (w, h, escala_tela)
        colar_imagem(painter, 0, 0, self.pintura, escala_tela)

        for vento in self.ventos:
            if vento["avanco"] > 0:
                self._desenhar_vento(painter, vento, w, h)

        painter.setPen(Qt.PenStyle.NoPen)
        ampliacao = max(1.0, min(w / 1000, 1.6))    # Folhas um pouco maiores em janelas grandes
        for folha in self.folhas:
            tamanho = folha["tamanho"] * ampliacao
            painter.save()
            painter.translate(folha["x"] * w, folha["y"] * h)
            painter.rotate(folha["giro"])
            # A largura muda conforme a folha balança, como se ela virasse de lado no ar
            painter.scale(tamanho, tamanho * (0.35 + 0.65 * abs(math.cos(folha["fase"]))))
            painter.setBrush(folha["cor"])
            painter.drawPath(self.folha)
            painter.restore()

# Cena de cada tema com paisagem (usada no fundo da janela principal e dos diálogos)
CENAS_TEMATICAS = {
    "Frutiger Aero": CenaAero, "Star Hunter": CenaStarHunter, "Komoki": CenaKomoki, "Time Moves Slow": CenaTimeMovesSlow,
    "Forever Morning": CenaForeverMorning, "Seamless": CenaSeamless, "Joint Landscape": CenaJointLandscape
}

def pintar_fundo_cena(janela):

    """
    Pinta a cena do tema atual (parada) no fundo de uma janela de diálogo
    Cada janela guarda as próprias cenas, assim a imagem da parte fixa fica no tamanho certo para ela
    """

    if not hasattr(janela, "_cenas"):
        janela._cenas = {}
    if estado.tema_atual not in janela._cenas:
        janela._cenas[estado.tema_atual] = CENAS_TEMATICAS[estado.tema_atual]()
    painter = QPainter(janela)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    janela._cenas[estado.tema_atual].desenhar(painter, janela.width(), janela.height())

    # O Frutiger Aero não está em VIDRO_TEMAS: o véu dele é branco e fraco, pois os textos já têm vidro atrás (veja 'aero.py')
    if estado.tema_atual == "Frutiger Aero":
        painter.fillRect(janela.rect(), QColor(234, 250, 255, 56))
        painter.end()
        return

    # Véu leve: nos diálogos, títulos e instruções ficam direto sobre a cena (sem card), e o véu garante a leitura
    # Cada tema pode pedir um véu mais forte com "veu_dialogo" (o padrão é 60) e outra cor com "cor_veu" (o padrão é preto)
    vidro = VIDRO_TEMAS[estado.tema_atual]
    painter.fillRect(janela.rect(), QColor(*vidro.get("cor_veu", (0, 0, 0)), vidro.get("veu_dialogo", 60)))
    painter.end()

# --------------------------------------------------------------------------------------------------------------------
# --- Superfície de Fundo Dinâmica ---
# --------------------------------------------------------------------------------------------------------------------

class WidgetFundoCrimson(QWidget):
    """
    Widget central com suporte a renderização dinâmica
    - 'Frutiger Aero': mostra uma paisagem dos anos 2000 com bolhas de vidro e brilhos na água (veja 'aero.py')
    - 'Platinum Disc': desenha uma superfície metálica de platina escovada com disco de sulcos concêntricos
      e reflexo anisotrópico em rotação contínua (estética vinil/CD de platina e cromo polido)
    - 'Star Hunter': mostra uma foto do espaço com estrelas cintilando e estrelas cadentes
    - 'Komoki': mostra uma floresta em pixel art com raios de sol, folhas caindo e luzinhas
    - 'Time Moves Slow': mostra um pôr do sol na cidade em pixel art, com animações bem lentas
    - 'Forever Morning': mostra uma manhã no campo em pixel art, com nuvens passando e cometas cintilando
    - 'Seamless': mostra montanhas e pinheiros no inverno, com névoa passando e neve caindo
    - 'Joint Landscape': mostra uma pintura chinesa a nanquim, com vento soprando e folhas caindo
    - Outros temas: preenchimento estático suave poupando 100% de CPU
    """

    # Temas que têm animação no fundo (os outros são estáticos e não gastam CPU)
    TEMAS_ANIMADOS = ("Platinum Disc",) + tuple(CENAS_TEMATICAS)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.angulo_platina = 0.0
        self.brilho_platina = 0.0
        # Uma cena para cada tema de vidro (ex: {"Star Hunter": CenaStarHunter(), "Komoki": CenaKomoki()})
        self.cenas = {nome: Cena() for nome, Cena in CENAS_TEMATICAS.items()}
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._atualizar_animacao)
        # Enquanto for True, a animação não começa (no Windows, a janela espera as fontes ficarem prontas, veja 'janela.py')
        self.esperando_fontes = False

    def soltar_temas_anteriores(self):

        # Ao trocar de tema, apaga da memória as fotos e as cenas prontas dos temas já visitados
        # O que o tema novo precisar é lido de novo na hora de pintar
        FOTOS_ABERTAS.clear()
        IMAGENS_AERO.clear()
        self.cenas = {nome: Cena() for nome, Cena in CENAS_TEMATICAS.items()}

    def sincronizar_tema(self):
        janela = self.window()
        minimizada = bool(janela and janela.isMinimized())
        if estado.tema_atual in self.TEMAS_ANIMADOS and not estado.desativar_animacoes and not minimizada and not self.esperando_fontes:
            if not self.timer.isActive():
                self.timer.start(40)  # ~25 FPS para fluidez impecável com consumo mínimo de CPU
        else:
            if self.timer.isActive():
                self.timer.stop()
        self.update()

    def _atualizar_animacao(self):
        janela = self.window()
        if estado.tema_atual not in self.TEMAS_ANIMADOS or estado.desativar_animacoes or (janela and janela.isMinimized()):
            self.timer.stop()
            return

        if estado.tema_atual == "Platinum Disc":
            self.angulo_platina = (self.angulo_platina + 0.5) % 360.0
            self.brilho_platina += 0.04
        elif estado.tema_atual in self.cenas:
            self.cenas[estado.tema_atual].avancar()

        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        if estado.tema_atual == "Platinum Disc":
            w = self.width()
            h = self.height()
            cx = w * 0.5
            cy = h * 0.52
            raio_disco = max(w, h) * 0.72

            # O reflexo giratório é a parte mais pesada deste tema, então a base e o reflexo são pintados numa imagem
            # com metade do tamanho (4 vezes menos pixels) e ampliados com suavização no final
            # Como são só degradês suaves, a diferença não aparece de forma tão perceptível
            largura_metal, altura_metal = math.ceil(w / 2), math.ceil(h / 2)
            metal = QImage(largura_metal, altura_metal, QImage.Format.Format_RGB32)
            area_metal = QRectF(0, 0, largura_metal * 2, altura_metal * 2)
            pintor_metal = QPainter(metal)
            pintor_metal.scale(0.5, 0.5)

            # Base metálica: platina escura escovada profunda
            grad_base = QRadialGradient(cx, cy, raio_disco)
            grad_base.setColorAt(0.0, QColor("#2A313E"))
            grad_base.setColorAt(0.48, QColor("#1D222B"))
            grad_base.setColorAt(1.0, QColor("#13161C"))
            pintor_metal.fillRect(area_metal, grad_base)

            # Reflexo anisotrópico rotativo (feixe de luz metálico em cruz/ampulheta)
            grad_conico = QConicalGradient(cx, cy, self.angulo_platina)
            c_luz1 = QColor(220, 235, 255, 42)
            c_luz2 = QColor(255, 255, 255, 65)
            c_sombra = QColor(10, 13, 18, 48)
            c_neutro = QColor(180, 200, 225, 14)

            grad_conico.setColorAt(0.0, c_neutro)
            grad_conico.setColorAt(0.12, c_luz1)
            grad_conico.setColorAt(0.18, c_luz2)
            grad_conico.setColorAt(0.24, c_luz1)
            grad_conico.setColorAt(0.35, c_sombra)
            grad_conico.setColorAt(0.50, c_neutro)
            grad_conico.setColorAt(0.62, c_luz1)
            grad_conico.setColorAt(0.68, c_luz2)
            grad_conico.setColorAt(0.74, c_luz1)
            grad_conico.setColorAt(0.85, c_sombra)
            grad_conico.setColorAt(1.0, c_neutro)
            pintor_metal.fillRect(area_metal, grad_conico)
            pintor_metal.end()

            # Amplia o metal pronto para o tamanho da janela
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            painter.drawImage(area_metal, metal)

            # Sulcos circulares concêntricos do disco de platina (estilo vinil / mídia óptica)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            passos_anel = 9
            for i in range(1, passos_anel + 1):
                r = (raio_disco / passos_anel) * i
                op_linha = 18 if i % 2 == 0 else 34
                painter.setPen(QPen(QColor(215, 230, 252, op_linha), 1.0))
                painter.drawEllipse(QPointF(cx, cy), r, r)

            # Brilho especular sutil pulsante central (miolo do disco)
            pulso = (math.sin(self.brilho_platina) + 1.0) * 0.5
            r_centro = 50 + pulso * 6
            grad_centro = QRadialGradient(cx, cy, r_centro)
            grad_centro.setColorAt(0.0, QColor(255, 255, 255, int(50 + pulso * 25)))
            grad_centro.setColorAt(0.5, QColor(190, 215, 245, int(22 + pulso * 15)))
            grad_centro.setColorAt(1.0, QColor(255, 255, 255, 0))
            painter.setBrush(QBrush(grad_centro))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(QPointF(cx, cy), r_centro, r_centro)

        elif estado.tema_atual in self.cenas:
            self.cenas[estado.tema_atual].desenhar(painter, self.width(), self.height())

        else:
            # Em outros temas, preenche com a cor sólida definida para a janela
            painter.fillRect(self.rect(), QColor(TEMAS[estado.tema_atual]["cor_fundo_janela"]))

        painter.end()
        super().paintEvent(event)