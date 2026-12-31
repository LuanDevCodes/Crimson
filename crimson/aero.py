# Projeto Crimson - Tema Frutiger Aero: paisagem com água e vidro no estilo dos anos 2000
# SPDX-License-Identifier: GPL-3.0-or-later

import math         # Usado no balanço das bolhas e no brilho da água
import os           # Monta o caminho das imagens do tema
import re           # Troca os números do progresso na hora de medir a plaquinha
import random       # Sorteia a posição e o tamanho das bolhas
import time         # Move o reflexo que passa pela barra de progresso

from PySide6.QtWidgets import QWidget, QAbstractButton, QComboBox, QDialog, QLabel, QTabBar
from PySide6.QtCore import Qt, QObject, QEvent, QPoint, QPointF, QRectF
from PySide6.QtGui import (
    QColor, QFontMetrics, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QPolygonF, QRadialGradient
)

from crimson.estado import estado
from crimson.icones import caminho_icons

NOME_TEMA = "Frutiger Aero"

# Cores dos botões de vidro (claras, com o texto em azul-marinho por cima)
AZUL = "#55B2F3"
VERDE = "#78D05A"
CINZA = "#B4C4D0"   # Botões desativados

# Espaço (em pixels) entre as estatísticas do download e a borda da plaquinha de vidro, igual em cima e embaixo
FOLGA_PROGRESSO = 4

# --------------------------------------------------------------------------------------------------------------------
# --- Ajudantes de Desenho ---
# --------------------------------------------------------------------------------------------------------------------

def cor_alfa(cor, opacidade):

    # Devolve a cor com transparência (0.0 = invisível, 1.0 = opaca)
    nova = QColor(cor)
    nova.setAlphaF(opacidade)
    return nova

def clarear(cor, quanto):

    # Mistura a cor com branco (0.0 = cor original, 1.0 = branco)
    r, g, b, _ = QColor(cor).getRgb()
    return QColor(int(r + (255 - r) * quanto), int(g + (255 - g) * quanto), int(b + (255 - b) * quanto))

def escurecer(cor, quanto):

    # Mistura a cor com preto (1.0 = cor original, 0.0 = preto)
    r, g, b, _ = QColor(cor).getRgb()
    return QColor(int(r * quanto), int(g * quanto), int(b * quanto))

def degrade_vertical(topo, base, *paradas):

    # Degradê de cima para baixo, cada parada é (posição de 0 a 1, cor)
    degrade = QLinearGradient(0, topo, 0, base)
    for posicao, cor in paradas:
        degrade.setColorAt(posicao, QColor(cor))
    return degrade

def degrade_circular(x, y, raio, *paradas):

    # Degradê do centro para fora
    degrade = QRadialGradient(x, y, raio)
    for posicao, cor in paradas:
        degrade.setColorAt(posicao, QColor(cor))
    return degrade

def retangulo_redondo(area, raio):

    # Retângulo de cantos arredondados (o raio nunca passa da metade do lado menor)
    raio = min(raio, area.height() / 2, area.width() / 2)
    caminho = QPainterPath()
    caminho.addRoundedRect(area, raio, raio)
    return caminho

# --------------------------------------------------------------------------------------------------------------------
# --- Paisagem (fundo das janelas) ---
# --------------------------------------------------------------------------------------------------------------------

_IMAGENS = {}   # Imagens já carregadas, para ler o disco uma vez só

def paisagem():

    # Carrega a paisagem na primeira vez, se o arquivo faltar, usa um degradê de céu e água no lugar
    if "paisagem" not in _IMAGENS:
        imagem = QImage(os.path.join(caminho_icons, "frutiger_aero.jpg"))
        if imagem.isNull():
            imagem = QImage(670, 440, QImage.Format.Format_RGB32)
            pintor = QPainter(imagem)
            pintor.fillRect(imagem.rect(), degrade_vertical(0, 440, (0, "#1C6FE0"), (0.62, "#CDEFFF"), (0.63, "#1577D0"), (1, "#25CDD2")))
            pintor.end()
        else:
            # A foto original tem uma linha branca de 1 pixel na borda esquerda, que fica de fora
            imagem = imagem.copy(1, 0, imagem.width() - 1, imagem.height())
        _IMAGENS["paisagem"] = imagem.convertToFormat(QImage.Format.Format_RGB32)
    return _IMAGENS["paisagem"]

def paisagem_fosca():

    # Versão bem desfocada da paisagem, é ela que aparece através do vidro
    # Encolher muito e ampliar de volta com suavização dá o mesmo efeito de um desfoque, e é bem mais rápido
    if "fosca" not in _IMAGENS:
        suave = Qt.TransformationMode.SmoothTransformation
        esticar = Qt.AspectRatioMode.IgnoreAspectRatio
        pequena = paisagem().scaled(67, 44, esticar, suave)
        _IMAGENS["fosca"] = pequena.scaled(168, 110, esticar, suave).scaled(670, 440, esticar, suave)
    return _IMAGENS["fosca"]

def recorte_paisagem(largura, altura, ancora):

    """
    Calcula como a paisagem cobre uma janela sem distorcer: devolve (x, y, escala) em relação à imagem original
    'ancora' escolhe o pedaço que aparece quando sobra largura (0 = esquerda, 0.5 = centro, 1 = direita)
    """

    imagem = paisagem()
    escala = max(largura / imagem.width(), altura / imagem.height())
    return (largura - imagem.width() * escala) * ancora, altura - imagem.height() * escala, escala

def ancora_da(janela):

    # Os diálogos são estreitos: neles a paisagem mostra o lado esquerdo, onde está o monitor com o globo
    return 0.0 if isinstance(janela, QDialog) else 0.5

class CenaAero:

    """
    Fundo do tema Frutiger Aero, com a mesma estrutura das cenas de 'widgets.py' (avancar e desenhar)
    -> A paisagem é uma imagem pronta, ajustada uma única vez para o tamanho da janela
    -> Por cima dela, bolhas de vidro sobem devagar e a água cintila
    """

    def __init__(self):
        self.tempo = 0
        self.bolhas = []
        for _ in range(9):
            self.bolhas.append({
                "x": random.random(),
                "y": random.random(),
                "raio": random.choice((7, 9, 12, 16, 21)),
                "velocidade": random.uniform(0.0008, 0.0019),
                "fase": random.uniform(0.0, 6.28),
                "opacidade": random.uniform(0.55, 0.95)
            })
        self.brilhos = []
        for i in range(26):
            # Só nas partes da imagem onde há água: a maioria nas ondas da direita, e alguns embaixo do monitor
            na_direita = i < 18
            self.brilhos.append({
                "x": random.uniform(0.38, 0.98) if na_direita else random.uniform(0.02, 0.36),
                "y": random.uniform(0.82, 0.97) if na_direita else random.uniform(0.94, 0.98),
                "fase": random.uniform(0.0, 6.28),
                "velocidade": random.uniform(0.03, 0.08)
            })
        self.cache = None
        self.cache_tamanho = None

    def avancar(self):
        self.tempo += 1
        for b in self.bolhas:
            b["y"] -= b["velocidade"]
            b["fase"] += 0.03
            if b["y"] < -0.1:
                b["y"] = 1.08
                b["x"] = random.random()

    def desenhar(self, painter, w, h):
        ancora = ancora_da(painter.device())
        escala_tela = painter.device().devicePixelRatio()
        x0, y0, escala = recorte_paisagem(w, h, ancora)
        largura, altura = paisagem().width() * escala, paisagem().height() * escala

        # Ajusta a paisagem ao tamanho da janela só quando ele muda
        if self.cache_tamanho != (w, h, escala_tela):
            self.cache = QPixmap(math.ceil(w * escala_tela), math.ceil(h * escala_tela))
            self.cache.fill(QColor("#1577D0"))    # Azul da água, para uma sobra de meio pixel na borda não mostrar lixo da memória
            self.cache.setDevicePixelRatio(escala_tela)
            p = QPainter(self.cache)
            pronta = paisagem().scaled(
                math.ceil(largura * escala_tela), math.ceil(altura * escala_tela),
                Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation
            )
            pronta.setDevicePixelRatio(escala_tela)
            p.drawImage(QPointF(x0, y0), pronta)
            p.end()
            self.cache_tamanho = (w, h, escala_tela)
        painter.drawPixmap(0, 0, self.cache)

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.setPen(Qt.PenStyle.NoPen)

        # Brilhos do sol na água: pequenas estrelas que acendem e apagam
        for b in self.brilhos:
            forca = max(0.0, math.sin(self.tempo * b["velocidade"] + b["fase"])) ** 5
            if forca < 0.05:
                continue
            x = x0 + b["x"] * largura
            y = y0 + b["y"] * altura
            r = (6.5 * b["y"] - 0.6) * forca + 1    # Quanto mais perto (mais embaixo), maior o brilho
            painter.setBrush(degrade_circular(x, y, r * 2.4, (0, cor_alfa("#FFFFFF", forca)), (1, cor_alfa("#FFFFFF", 0))))
            painter.drawEllipse(QPointF(x, y), r * 2.4, r * 1.1)
            painter.setBrush(cor_alfa("#FFFFFF", forca))
            painter.drawEllipse(QPointF(x, y), r * 2.2, 0.7)
            painter.drawEllipse(QPointF(x, y), 0.7, r * 1.5)

        # Bolhas de vidro subindo
        if "bolha" not in _IMAGENS:
            _IMAGENS["bolha"] = QPixmap(os.path.join(caminho_icons, "aero_bolha.png"))
        bolha = _IMAGENS["bolha"]
        for b in self.bolhas:
            r = b["raio"]
            x = (b["x"] + math.sin(b["fase"]) * 0.012) * w
            y = b["y"] * h
            painter.setOpacity(b["opacidade"])
            painter.drawPixmap(QRectF(x - r, y - r, 2 * r, 2 * r), bolha, QRectF(bolha.rect()))
        painter.restore()

# --------------------------------------------------------------------------------------------------------------------
# --- Peças de Vidro ---
# --------------------------------------------------------------------------------------------------------------------

# Tinta de cada vidro, de cima para baixo: (cor, opacidade)
VIDRO_PAINEL = (("#FFFFFF", 0.74), ("#E4F6FF", 0.56), ("#D2F0FF", 0.66))
VIDRO_CLARO = (("#FFFFFF", 0.92), ("#E6F6FF", 0.72), ("#CDEBFF", 0.80))     # Botões do topo e abas fechadas
FUNDO_CAMPO = (("#DCEFFF", 0.92), ("#F4FBFF", 0.93), ("#FFFFFF", 0.96))     # Campos de texto

def pintar_painel(p, widget, area, raio, tinta=VIDRO_PAINEL):

    """
    Painel de vidro fosco: a paisagem desfocada aparece por trás, com reflexos na diagonal e borda iluminada
    """

    janela = widget.window()
    origem = widget.mapTo(janela, QPoint(0, 0))
    area = QRectF(area).adjusted(0.5, 0.5, -0.5, -0.5)
    contorno = retangulo_redondo(area, raio)

    # Sombra suave ao redor
    p.setBrush(Qt.BrushStyle.NoBrush)
    for i in range(4):
        p.setPen(QPen(cor_alfa("#02203C", 0.05), 1 + i))
        p.drawPath(retangulo_redondo(area.adjusted(0, 0.5, 0, 0.8), raio))

    p.save()
    p.setClipPath(contorno)

    # Paisagem desfocada, alinhada com a paisagem nítida do fundo
    x0, y0, escala = recorte_paisagem(janela.width(), janela.height(), ancora_da(janela))
    destino = QRectF(x0 - origem.x(), y0 - origem.y(), paisagem().width() * escala, paisagem().height() * escala)
    p.setOpacity(0.88)
    p.drawImage(destino, paisagem_fosca())
    p.setOpacity(1.0)

    # Tinta do vidro, com o corte de brilho no meio
    topo, meio, base = tinta
    p.fillPath(contorno, degrade_vertical(
        area.top(), area.bottom(),
        (0, cor_alfa(*topo)), (0.42, cor_alfa(meio[0], meio[1] + 0.06)), (0.43, cor_alfa(*meio)), (1, cor_alfa(*base))
    ))

    # Reflexos na diagonal (posição, largura e força), como nas janelas do Windows Vista
    p.setPen(Qt.PenStyle.NoPen)
    inclinacao = area.height() * 0.75
    for posicao, largura, forca in ((0.10, 0.10, 0.27), (0.24, 0.035, 0.20), (0.66, 0.16, 0.20)):
        x = area.left() + area.width() * posicao
        l = area.width() * largura
        p.setBrush(degrade_vertical(area.top(), area.bottom(), (0, cor_alfa("#FFFFFF", forca)), (1, cor_alfa("#FFFFFF", 0))))
        p.drawPolygon(QPolygonF([
            QPointF(x + inclinacao, area.top()), QPointF(x + inclinacao + l, area.top()),
            QPointF(x + l, area.bottom()), QPointF(x, area.bottom())
        ]))
    p.restore()

    # Borda dupla: uma linha escura por fora e um fio de luz por dentro
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(cor_alfa("#04406E", 0.42), 1))
    p.drawPath(contorno)
    luz = degrade_vertical(area.top(), area.bottom(), (0, cor_alfa("#FFFFFF", 0.95)), (0.5, cor_alfa("#FFFFFF", 0.45)), (1, cor_alfa("#FFFFFF", 0.75)))
    p.setPen(QPen(luz, 1))
    p.drawPath(retangulo_redondo(area.adjusted(1, 1, -1, -1), raio - 1))

def pintar_botao(p, area, cor, raio=9, ligado=True, mouse_em_cima=False):

    """
    Botão de vidro colorido: brilho forte na metade de cima e uma luz que sobe da base
    """

    if not ligado:
        cor = CINZA
    area = QRectF(area).adjusted(0.5, 0.5, -0.5, -1.5)
    contorno = retangulo_redondo(area, raio)
    altura = area.height()

    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(cor_alfa("#001830", 0.20))
    p.drawPath(retangulo_redondo(area.translated(0, 1.4), raio))
    p.setBrush(degrade_vertical(
        area.top(), area.bottom(), (0, clarear(cor, 0.82)), (0.47, clarear(cor, 0.40)), (0.49, cor), (1, clarear(cor, 0.18))
    ))
    p.drawPath(contorno)

    p.save()
    p.setClipPath(contorno)

    # Luz da base: ciano nos botões azuis e verde-limão nos verdes
    luz = "#7FF4FF" if QColor(cor).blue() > QColor(cor).green() else "#D4FF6A"
    p.save()
    p.translate(area.center().x(), area.bottom() + altura * 0.05)
    p.scale(area.width() / altura * 0.62, 0.52)
    p.setBrush(degrade_circular(0, 0, altura, (0, cor_alfa(luz, 0.62 if ligado else 0.20)), (1, cor_alfa(luz, 0))))
    p.drawEllipse(QPointF(0, 0), altura, altura)
    p.restore()
    if mouse_em_cima and ligado:
        p.fillRect(area, cor_alfa("#FFFFFF", 0.13))
    p.restore()

    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(escurecer(cor, 0.55), 1))
    p.drawPath(contorno)
    fio = degrade_vertical(area.top(), area.bottom(), (0, cor_alfa("#FFFFFF", 0.75)), (0.5, cor_alfa("#FFFFFF", 0.22)), (1, cor_alfa("#FFFFFF", 0.40)))
    p.setPen(QPen(fio, 1))
    p.drawPath(retangulo_redondo(area.adjusted(1, 1, -1, -1), raio - 1))

def pintar_campo(p, area, raio=10):

    # Campo de texto afundado no vidro: sombra na borda de cima e luz na de baixo
    area = QRectF(area).adjusted(0.5, 0.5, -0.5, -0.5)
    h = area.height()
    topo, meio, base = FUNDO_CAMPO
    p.setPen(QPen(cor_alfa("#0B5A94", 0.60), 1))
    p.setBrush(degrade_vertical(0, h, (0, cor_alfa(*topo)), (0.35, cor_alfa(*meio)), (1, cor_alfa(*base))))
    p.drawPath(retangulo_redondo(area, raio))
    fio = degrade_vertical(0, h, (0, cor_alfa("#04304E", 0.28)), (0.3, cor_alfa("#04304E", 0)), (0.8, cor_alfa("#FFFFFF", 0.1)), (1, cor_alfa("#FFFFFF", 0.9)))
    p.setPen(QPen(fio, 1))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(retangulo_redondo(area.adjusted(1, 1, -1, -1), raio - 1))

def pintar_fundo_texto(p, label, fundo=None, borda=None):

    """
    Dá leitura aos textos que ficam direto sobre a paisagem
    -> Títulos ganham um brilho branco atrás, como os títulos das janelas do Windows Vista
    -> Textos pequenos ganham uma plaquinha de vidro ('fundo' e 'borda' trocam as cores dela, usados pelo Joint Landscape)
    """

    if not label.text():
        return
    p.setFont(label.font())
    opcoes = opcoes_do_texto(label)
    medida = QRectF(QFontMetrics(label.font()).boundingRect(label.contentsRect(), opcoes, label.text()))

    if label.objectName() in ("labelInstrucao", "tituloModal"):
        brilho = medida.adjusted(-26, -9, 26, 9)
        raio = brilho.height() * 0.62
        p.save()
        p.setPen(Qt.PenStyle.NoPen)
        p.translate(brilho.center())
        p.scale(brilho.width() / brilho.height(), 1)
        p.setBrush(degrade_circular(0, 0, raio, (0, cor_alfa("#FFFFFF", 0.80)), (0.6, cor_alfa("#FFFFFF", 0.50)), (1, cor_alfa("#FFFFFF", 0))))
        p.drawEllipse(QPointF(0, 0), raio, raio)
        p.restore()
    else:
        placa = medida.adjusted(-12, -2, 12, 2) & QRectF(label.rect())
        raio = 8

        # Nas estatísticas do download, o '|' desce mais que as letras, então a plaquinha é medida pelo desenho real
        # do texto (e não pela caixa da fonte), deixando a mesma folga em cima e embaixo
        if label.objectName() == "labelProgresso":
            topo, base = altura_do_desenho(label)
            folga = min(FOLGA_PROGRESSO, topo, label.height() - base)
            placa.setTop(topo - folga)
            placa.setBottom(base + folga)
            raio = placa.height() / 2

        p.setPen(QPen(borda or cor_alfa("#FFFFFF", 0.70), 1))
        p.setBrush(fundo or cor_alfa("#F4FBFF", 0.80))
        p.drawPath(retangulo_redondo(placa.adjusted(0.5, 0.5, -0.5, -0.5), raio))

def altura_do_desenho(label):

    """
    Devolve onde as letras começam e terminam dentro do label, em pixels
    -> Desenha o texto em um rascunho invisível e procura as linhas que têm tinta, o que funciona em qualquer alfabeto
    -> O '|' entra na conta mesmo quando o texto não tem um, para a plaquinha não mudar de altura
    """

    escala = label.devicePixelRatio()

    # Só para medir, cada número vira '0' (ex: '49.3%' = '0.0%'): senão o texto centralizado anda meio pixel quando ganha
    # um dígito e a plaquinha treme. Assim o texto medido quase nunca muda, e a medida guardada é reaproveitada
    texto = re.sub(r"\d+", "0", label.text())
    receita = (texto, label.width(), label.height(), escala, label.font().key())
    guardada = getattr(label, "_altura_guardada", None)
    
    if guardada and guardada[0] == receita:
        return guardada[1]

    rascunho = QImage(math.ceil(label.width() * escala), math.ceil(label.height() * escala), QImage.Format.Format_Grayscale8)
    rascunho.setDevicePixelRatio(escala)
    rascunho.fill(Qt.GlobalColor.black)
    p = QPainter(rascunho)
    p.setFont(label.font())
    p.setPen(QColor("#FFFFFF"))
    p.drawText(label.contentsRect(), opcoes_do_texto(label), texto + "|")
    p.end()

    # Cada linha da imagem é uma sequência de tons de cinza: 0 = vazio, 255 = letra
    # ('passo' pode ser maior que a largura, pois o Qt completa cada linha com alguns bytes sem uso, que ficam de fora)
    pontos, passo, largura = bytes(rascunho.constBits()), rascunho.bytesPerLine(), rascunho.width()
    com_tinta = [y for y in range(rascunho.height()) if max(pontos[y * passo:y * passo + largura]) > 100]
    medida = (com_tinta[0] / escala, (com_tinta[-1] + 1) / escala) if com_tinta else (0, label.height())
    label._altura_guardada = (receita, medida)
    return medida

def opcoes_do_texto(label):

    # Alinhamento do texto na tela (nos idiomas da direita para a esquerda, o Qt inverte os lados)
    alinhamento = label.alignment()
    if label.isRightToLeft():
        if alinhamento & Qt.AlignmentFlag.AlignRight:
            alinhamento = Qt.AlignmentFlag.AlignLeft
        elif alinhamento & Qt.AlignmentFlag.AlignLeft:
            alinhamento = Qt.AlignmentFlag.AlignRight
    opcoes = alinhamento.value
    if label.wordWrap():
        opcoes |= Qt.TextFlag.TextWordWrap.value
    return opcoes

# --------------------------------------------------------------------------------------------------------------------
# --- Pintor de Vidro (desenha o vidro atrás dos widgets) ---
# --------------------------------------------------------------------------------------------------------------------

# Nome (objectName) dos widgets que recebem cada tipo de vidro
PAGINAS = ("abaSistema", "abaAvancado", "abaSobre")
PAINEIS = ("cardAcao", "cardControles")
BOTOES_CLAROS = ("botaoIconeTopo", "botaoListaOficial")
BOTOES_VERDES = ("botaoVideo", "botaoPrimario")
BOTOES_AZUIS = ("botaoAudio", "botaoSecundario")
CAMPOS = ("entradaUrl", "campoPasta")
TEXTOS_NO_FUNDO = ("labelInstrucao", "labelProgresso", "tituloModal", "textoInstrucao", "textoAviso")
COM_VIDRO = PAGINAS + PAINEIS + BOTOES_CLAROS + BOTOES_VERDES + BOTOES_AZUIS + CAMPOS + TEXTOS_NO_FUNDO + ("cardInterno",)

class PintorVidro(QObject):

    """
    O Qt avisa este objeto antes de cada widget se desenhar (isso se chama 'event filter')
    Ele pinta o vidro primeiro, e depois o próprio widget desenha o texto e o ícone por cima
    -> Cada peça é desenhada uma única vez e guardada, nos quadros seguintes a imagem pronta é só colada
    """

    def __init__(self, pai):
        super().__init__(pai)
        self.prontas = {}

    def eventFilter(self, widget, evento):
        if evento.type() != QEvent.Type.Paint:
            return False

        # A "receita" reúne tudo o que muda a aparência da peça, se ela for igual à anterior, a imagem guardada serve
        janela = widget.window()
        escala_tela = widget.devicePixelRatio()
        receita = [
            widget.width(), widget.height(), janela.width(), janela.height(), escala_tela,
            widget.mapTo(janela, QPoint(0, 0)).toTuple(), widget.isEnabled()
        ]
        if isinstance(widget, (QComboBox, QAbstractButton)):
            receita.append(widget.underMouse())    # Só botões e dropdowns mudam com o mouse em cima
        if isinstance(widget, QTabBar):
            receita.append([(widget.tabRect(i).getRect(), i == widget.currentIndex()) for i in range(widget.count())])
        elif isinstance(widget, QLabel) or widget.objectName() in BOTOES_VERDES + BOTOES_AZUIS:
            receita.extend([widget.text(), widget.font().key(), widget.isRightToLeft()])

        guardada = self.prontas.get(widget)
        if guardada is None or guardada[0] != receita:
            imagem = QPixmap(math.ceil(widget.width() * escala_tela), math.ceil(widget.height() * escala_tela))
            imagem.setDevicePixelRatio(escala_tela)
            imagem.fill(Qt.GlobalColor.transparent)
            p = QPainter(imagem)
            p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
            self.desenhar(p, widget)
            p.end()
            guardada = (receita, imagem)
            self.prontas[widget] = guardada

        p = QPainter(widget)
        p.drawPixmap(0, 0, guardada[1])
        p.end()
        return False    # False = o widget continua se desenhando normalmente

    def desenhar(self, p, widget):
        nome = widget.objectName()
        area = widget.rect()
        ligado = widget.isEnabled()
        mouse = widget.underMouse()

        if isinstance(widget, QTabBar):
            # Os 4 px de cada lado são a margem entre as abas, definida no estilo
            for i in range(widget.count()):
                aba = widget.tabRect(i).adjusted(4, 0, -4, 0)
                if i == widget.currentIndex():
                    pintar_botao(p, aba, VERDE)
                else:
                    pintar_painel(p, widget, aba, 9, VIDRO_CLARO)
        elif isinstance(widget, QComboBox):
            pintar_botao(p, area, VERDE if nome == "dropdownVideo" else AZUL, 9, ligado, mouse)
        elif nome in PAGINAS:
            pintar_painel(p, widget, area.adjusted(1, 8, -1, -1), 13)
        elif nome in PAINEIS:
            pintar_painel(p, widget, area, 13)
        elif nome == "cardInterno" and not widget.property("semVidro"):
            # Card dentro de uma aba: vidro mais leve, pois já existe um painel atrás dele
            quadro = QRectF(area).adjusted(1, 1, -1, -1)
            p.setPen(QPen(cor_alfa("#FFFFFF", 0.80), 1))
            p.setBrush(degrade_vertical(0, quadro.height(), (0, cor_alfa("#DCEFFF", 0.62)), (1, cor_alfa("#FFFFFF", 0.40))))
            p.drawPath(retangulo_redondo(quadro, 11))
        elif nome in BOTOES_CLAROS:
            pintar_painel(p, widget, area, 11, VIDRO_CLARO)
            if mouse and ligado:
                p.fillPath(retangulo_redondo(QRectF(area).adjusted(1, 1, -1, -1), 10), cor_alfa("#FFFFFF", 0.35))
        elif nome in CAMPOS:
            pintar_campo(p, area)
        elif nome in TEXTOS_NO_FUNDO:
            pintar_fundo_texto(p, widget)
        elif nome in BOTOES_VERDES + BOTOES_AZUIS:
            pintar_botao(p, area, VERDE if nome in BOTOES_VERDES else AZUL, 9, ligado, mouse)
            # Fio de luz embaixo do texto (os botões com ícone ficam sem, pois o texto deles não fica no centro)
            if widget.icon().isNull() and ligado:
                p.setFont(widget.font())
                p.setPen(cor_alfa("#FFFFFF", 0.60))
                p.drawText(QRectF(area).translated(0, 1.2), Qt.AlignmentFlag.AlignCenter, widget.text())

def vestir_vidro(janela):

    """
    Liga o vidro nos widgets de uma janela quando o tema é o Frutiger Aero, e desliga nos outros temas
    """

    ativo = estado.tema_atual == NOME_TEMA
    if not hasattr(janela, "_pintor_vidro"):
        if not ativo:
            return
        janela._pintor_vidro = PintorVidro(janela)
    pintor = janela._pintor_vidro
    pintor.prontas.clear()

    for widget in janela.findChildren(QWidget):
        if widget.window() is not janela:
            continue    # Pertence a outra janela aberta por cima desta
        if widget.objectName() in COM_VIDRO or isinstance(widget, (QComboBox, QTabBar)):
            widget.removeEventFilter(pintor)
            if ativo:
                widget.installEventFilter(pintor)

# --------------------------------------------------------------------------------------------------------------------
# --- Barra de Progresso e Interruptor ---
# --------------------------------------------------------------------------------------------------------------------

def pintar_barra_progresso(p, w, h, inicio, largura):

    # Trilho de vidro com preenchimento verde brilhante ('inicio' e 'largura' dizem onde fica o preenchimento)
    area = QRectF(0.5, 0.5, w - 1, h - 1)
    raio = h / 2
    p.setPen(QPen(cor_alfa("#0B4A7C", 0.70), 1))
    p.setBrush(degrade_vertical(0, h, (0, cor_alfa("#B8CFE0", 0.9)), (0.45, cor_alfa("#F4FAFF", 0.9)), (1, cor_alfa("#DCECF6", 0.9))))
    p.drawPath(retangulo_redondo(area, raio))

    if largura > 0:
        verde = "#22B83E"
        p.save()
        # O recorte no formato do trilho garante que o preenchimento nunca tenha cantos retos
        p.setClipPath(retangulo_redondo(area.adjusted(1.5, 1.5, -1.5, -1.5), raio))
        cheio = QRectF(inicio, 2, largura, h - 4)
        p.fillPath(retangulo_redondo(cheio, raio), degrade_vertical(2, h - 2, (0, clarear(verde, 0.75)), (0.46, clarear(verde, 0.35)), (0.5, verde), (1, clarear(verde, 0.40))))

        # Reflexo que passa pela barra a cada poucos segundos, como no Windows Vista
        if not estado.desativar_animacoes:
            p.setClipRect(cheio, Qt.ClipOperation.IntersectClip)
            x = -160 + (time.monotonic() * 180) % (w + 460)
            brilho = QLinearGradient(x, 0, x + 150, 0)
            brilho.setColorAt(0, cor_alfa("#FFFFFF", 0))
            brilho.setColorAt(0.5, cor_alfa("#FFFFFF", 0.60))
            brilho.setColorAt(1, cor_alfa("#FFFFFF", 0))
            p.fillRect(cheio, brilho)
        p.restore()

    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(cor_alfa("#FFFFFF", 0.55), 1))
    p.drawPath(retangulo_redondo(area.adjusted(1, 1, -1, -1), raio))

def pintar_interruptor(p, w, h, marcado):

    # Interruptor de vidro: verde quando ligado, cinza-azulado quando desligado
    area = QRectF(1, 1, w - 2, h - 2)
    pintar_botao(p, area, VERDE if marcado else "#7D95A8", 99)
    lado = area.height() - 5
    x = area.right() - lado - 2.5 if marcado else area.left() + 2.5
    pino = QRectF(x, area.top() + 2, lado, lado)
    p.setPen(QPen(cor_alfa("#10304A", 0.60), 1))
    p.setBrush(degrade_circular(
        pino.center().x() - lado * 0.15, pino.top() + lado * 0.25, lado * 0.9, (0, "#FFFFFF"), (0.6, "#E2EEF6"), (1, "#A4BCCC")
    ))
    p.drawEllipse(pino)

# --------------------------------------------------------------------------------------------------------------------
# --- Estilo dos Widgets (o fundo fica transparente, pois quem pinta o vidro é o PintorVidro) ---
# --------------------------------------------------------------------------------------------------------------------

SEM_FUNDO = "background: transparent; border: 1px solid transparent;"
SEM_FUNDO_CARD = "background: transparent; border: 1.5px solid transparent;"    # Mantém o tamanho que os cards sempre tiveram

# Fundo dos pop-ups de mensagem (as janelas maiores cobrem este degradê com a paisagem)
FUNDO_DIALOGO = "background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #BEE5FF, stop:0.5 #DEF3FF, stop:1 #C2F2D7);"