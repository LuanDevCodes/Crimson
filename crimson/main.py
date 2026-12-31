# Projeto Crimson - Inicialização da aplicação
# Copyright (C) 2026 LuanDevCodes
# SPDX-License-Identifier: GPL-3.0-or-later

import os
import sys

import shiboken6  # Parte do PySide6 que controla os objetos do Qt na memória
from PySide6.QtWidgets import QApplication

from crimson.estado import estado
from crimson.idiomas import idioma_tem_fonte
from crimson.janela import JanelaCrimson
from crimson.temas import EstiloCrimson


# Função que cria a aplicação Qt, abre a janela principal e mantém o programa rodando
def main():

    # O Python roda uma tarefa por vez e reveza entre elas a cada 5 ms. Enquanto o yt-dlp trabalha em segundo plano,
    # a tela esperaria esses 5 ms muitas vezes por quadro e as animações engasgariam
    # Com 0,5 ms, a tela volta a ter a vez bem mais rápido
    sys.setswitchinterval(0.0005)

    # No Linux, pede ao Qt que use o "portal" do sistema (xdg-desktop-portal) para as janelas de abrir/salvar
    # Assim o "Salvar como" e o "Selecionar pasta" usam o explorador de arquivos nativo (KDE, GNOME...)
    # em vez do seletor genérico do Qt. Se o sistema não tiver o portal, o Qt volta sozinho para o seletor próprio
    # O 'setdefault' respeita quem já escolheu outro tema (ex: qt6ct); precisa vir ANTES de criar o QApplication
    if sys.platform.startswith("linux"):
        os.environ.setdefault("QT_QPA_PLATFORMTHEME", "xdgdesktopportal")

    # O executável do Linux (PyInstaller) manda todo programa usar as bibliotecas embutidas nele, até os programas do sistema
    # abertos pelo Crimson. No KDE isso impedia o navegador de abrir ao clicar nos links. Aqui volta ao valor original
    if sys.platform.startswith("linux") and hasattr(sys, "_MEIPASS"):
        original = os.environ.get("LD_LIBRARY_PATH_ORIG")
        
        if original:
            os.environ["LD_LIBRARY_PATH"] = original
        else:
            os.environ.pop("LD_LIBRARY_PATH", None)

    app = QApplication(sys.argv)
    app.setApplicationName("Crimson")
    app.setDesktopFileName("io.github.luandevcodes.Crimson")

    # O estilo 'Fusion' é desenhado pelo próprio Qt, então fica idêntico no Windows e no Linux
    # (sem ele, o Qt usa o estilo do sistema, como Breeze no KDE, Windows 11 no Windows, etc.)
    # O 'EstiloCrimson' é o próprio Fusion, só recolorindo os ícones dos botões dos pop-ups conforme o tema
    app.setStyle(EstiloCrimson("Fusion"))

    # Se o idioma salvo não puder ser exibido neste computador (faltam as letras dele), o app abre em inglês
    if not idioma_tem_fonte(estado.idioma_atual):
        estado.idioma_atual = "English"

    janela = JanelaCrimson()
    janela.show()

    # Mantém o programa rodando até a janela ser fechada
    codigo_saida = app.exec()

    # Apaga a janela antes de o Qt ser encerrado (na ordem contrária, o programa às vezes quebrava ao fechar)
    shiboken6.delete(janela)

    # Devolve o código de saída do Qt para o sistema operacional
    return codigo_saida