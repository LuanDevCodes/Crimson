# Projeto Crimson - Carregamento e recoloração de ícones (com o próprio Qt) e cache em memória
# Copyright (C) 2026 LuanDevCodes
# SPDX-License-Identifier: GPL-3.0-or-later

import os               # Biblioteca para interagir com o sistema operacional (verificar se um arquivo existe, montar caminhos)
import sys              # Necessário para identificar se está rodando como .exe

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap

# Pasta dos ícones da interface: dentro do .exe do PyInstaller fica em 'Icons' (via --add-data),
# e no código-fonte fica na pasta 'Icons' ao lado deste arquivo (crimson/Icons)
if hasattr(sys, '_MEIPASS'):
    caminho_icons = os.path.join(sys._MEIPASS, "Icons")
else:
    caminho_icons = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Icons")

# --------------------------------------------------------------------------------------------------------------------
# --- Utilitários Visuais ---
# --------------------------------------------------------------------------------------------------------------------

# Caches em RAM para eliminar completamente I/O de disco e processamento gráfico repetitivo
_CACHE_PIXMAPS = {}
_CACHE_ICONES = {}

def carregar_pixmap_icone(nome_arquivo, tamanho=(96, 96), cor_hex=None, opacidade=1.0):

    """
    Carrega um ícone da pasta Icons/, aplica recoloração temática opcional e ajuste de opacidade,
    retornando um QPixmap em alta resolução
    Se cor_hex for None, mantém a cor estática e original do ícone sem alteração
    Utiliza cache em memória para evitar leituras de disco repetidas e economizar CPU
    """

    chave = (nome_arquivo, tamanho, cor_hex, opacidade)
    if chave in _CACHE_PIXMAPS:
        return _CACHE_PIXMAPS[chave]

    # Se o arquivo não existir ou estiver corrompido, o Qt devolve um QPixmap vazio (o botão fica sem ícone, sem quebrar)
    original = QPixmap(os.path.join(caminho_icons, nome_arquivo))
    
    if original.isNull():
        return original
    original = original.scaled(*tamanho, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)

    # Copia o ícone para uma imagem transparente, já com a opacidade pedida
    pixmap = QPixmap(original.size())
    pixmap.fill(Qt.GlobalColor.transparent)
    pintor = QPainter(pixmap)
    pintor.setOpacity(opacidade)
    pintor.drawPixmap(0, 0, original)

    # 'SourceIn' troca a cor de cada pixel pela cor do tema, mantendo o formato (transparência) do desenho
    if cor_hex:
        pintor.setOpacity(1.0)
        pintor.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        pintor.fillRect(pixmap.rect(), QColor(cor_hex))
    pintor.end()

    _CACHE_PIXMAPS[chave] = pixmap
    return pixmap

def carregar_icone_tematico(nome_arquivo, tamanho=(96, 96), cor_hex=None, opacidade=1.0):

    """Retorna um QIcon em alta resolução pronto para uso em QPushButton com cache em RAM"""

    chave = (nome_arquivo, tamanho, cor_hex, opacidade)
    if chave in _CACHE_ICONES:
        return _CACHE_ICONES[chave]

    pixmap = carregar_pixmap_icone(nome_arquivo, tamanho, cor_hex, opacidade)
    icone = QIcon(pixmap) if not pixmap.isNull() else QIcon()
    _CACHE_ICONES[chave] = icone
    return icone