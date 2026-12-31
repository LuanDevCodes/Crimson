<h1 align="center">
  <img src="../crimson/Icons/Crimson.png" width="40" valign="middle"> 
  Projeto Crimson - Interface de Download Multi-Plataforma
</h1>

<p align="center">
  <a href="../LICENSE"><img src="https://img.shields.io/badge/Licença-GPLv3-blue" alt="Licença: GPLv3"></a>
  <img src="https://img.shields.io/badge/Versão-v5.0.0-brightgreen" alt="Versão: v5.0.0">
  <img src="https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/Interface-PySide6%20(Qt6)-41CD52?logo=qt&logoColor=white" alt="PySide6 Qt6">
  <img src="https://img.shields.io/badge/Motor-yt--dlp%20%7C%20FFmpeg-E50914" alt="Motor: yt-dlp & FFmpeg">
  <img src="https://img.shields.io/badge/Plataformas-Windows%20%7C%20Linux-8A63D2" alt="Plataformas">
</p>

<p align="center">
  <sub><a href="../README.md">English</a> &nbsp;|&nbsp; Português (Brasil)</sub>
</p>

## = Descrição do Projeto
O Crimson é uma aplicação desenvolvida em Python com uma interface gráfica moderna (PySide6 / Qt6) criada para facilitar e automatizar o arquivamento e download de vídeos e áudios em múltiplos ambientes de desktop. O projeto encapsula o poder da biblioteca `yt-dlp` e a capacidade de processamento de mídia do `FFmpeg` por trás de uma tela amigável, elegante e com anti-aliasing nativo no Windows e Linux. A aplicação também gerencia de forma autônoma as atualizações e integridade do seu motor interno para manter compatibilidade contínua com protocolos modernos de mídia. A ideia do projeto nasceu de uma necessidade pessoal de estudo e preservação offline de conteúdo.

## ❏ Interface Visual

### → Release 5.0.0 (Atual)
<div align="center">
  <p><b>Visão Geral da Nova Interface (Tema Frutiger Aero - PySide6)</b></p>
  <img src="../Screenshots/Crimson_main_window.png" alt="Janela Principal do Crimson" width="85%">
  
  <br><br>
  
  <p><b>Download Assíncrono com Atualização em Tempo Real</b></p>
  <img src="../Screenshots/Crimson_download_starting.png" alt="Iniciando Download" width="45%">
  &nbsp;
  <img src="../Screenshots/Crimson_download_progress.png" alt="Progresso do Download" width="45%">

  <br><br>

  <p><b>Painéis de Configuração: Sistema, Avançado e Sobre</b></p>
  <img src="../Screenshots/Crimson_settings_tab.png" alt="Aba Sistema" width="30%">
  &nbsp;
  <img src="../Screenshots/Crimson_advanced_tab.png" alt="Aba Avançado" width="30%">
  &nbsp;
  <img src="../Screenshots/Crimson_about_tab.png" alt="Aba Sobre e Repositórios" width="30%">

  <br><br>

  <p><b>Arquivamento Sequencial e Plataformas Suportadas</b></p>
  <img src="../Screenshots/Crimson_sequential_archiving.png" alt="Fila do Arquivamento Sequencial" width="45%">
  &nbsp;
  <img src="../Screenshots/Crimson_supported_platforms.png" alt="Diálogo de Plataformas Suportadas" width="45%">
</div>

<br>

## Δ Bibliotecas e Ferramentas
- **Python 3.x**
- **yt-dlp**: Motor principal responsável por buscar e realizar a extração bruta das mídias.
- **PySide6 (Qt6)**: Interface gráfica com anti-aliasing nativo vetorial, visual uniforme em todas as distribuições Linux e no Windows, estilo Fusion e cards modulares responsivos.
- **Threading**: Módulo responsável por criar rotinas em segundo plano, evitando o congelamento da interface gráfica durante o processo de download.
- **json & os & platform**: Orquestradas em conjunto para lidar com a pasta oficial de configurações do usuário (adaptada por sistema operacional) e salvar o estado da aplicação via memória persistente.
- **urllib.request & zipfile**: Usados para orquestrar o motor modular com streaming em blocos e timeout de segurança, agindo como ponte de download direto com a última versão oficial (release) do `yt-dlp`, aplicada na próxima abertura do app.
- **re**: Utilizado para tratar os dados de progresso e velocidade com expressões regulares pré-compiladas.
- **webbrowser**: Módulo nativo do Python usado para transformar os links dos repositórios no Painel de Créditos em botões clicáveis de redirecionamento.
- **Deno**: Runtime de JavaScript recomendado pelo `yt-dlp`, incluído nos executáveis do Windows e do Linux e usado quando uma página exige JavaScript.

## § Funcionalidades
- **Vários formatos**: Áudio em `mp3`, `m4a`, `aac`, `opus`, `ogg`, `flac`, `alac`, `wav` e `aiff`. Vídeo em `mp4`, `mkv`, `webm`, `mov` e `gif` (os primeiros 15 segundos).
- **Qualidade à sua escolha**: De 48 a 320 kbps no áudio e de 144p a 4320p no vídeo. Se o tamanho do vídeo não existir, o Crimson entrega o mais próximo e avisa você.
- **Playlists e fila**: Baixe playlists inteiras ou enfileire até 50 links com o Arquivamento Sequencial.
- **Pausar e continuar**: Se a internet cair durante um download único, ou se o disco encher, ele é pausado, e não perdido.
- **Vídeos rápidos**: O FFmpeg junta imagem e som em segundos, sem recodificar, mantendo a qualidade original.
- **Pasta padrão**: Escolha uma vez onde salvar, e os arquivos vão direto para lá com o título da mídia.
- **12 temas**: Do Frutiger Aero a temas animados feitos com imagens reais e obras de artistas. As animações podem ser desligadas.
- **Erros fáceis de entender**: Uma explicação curta e no seu idioma, em vez de mensagens técnicas.
- **Motor sempre atualizado**: O `yt-dlp` se atualiza sozinho em segundo plano, e cada arquivo é verificado antes do uso (no Flatpak, as atualizações vêm do Flathub).
- **Leve**: A janela continua respondendo durante os downloads, e as animações param quando ela é minimizada.

## ಄ Idiomas Suportados (63 Idiomas Nativos)

Os 63 idiomas estão totalmente traduzidos, e o menu do aplicativo mostra cada um pelo seu nome nativo (alguns ficam escondidos se o seu sistema não tiver fonte para eles). Árabe, persa e urdu usam a tela espelhada, da direita para a esquerda.

<table>
  <tr><td>አማርኛ (Amárico)</td><td>&lrm;العربية (Árabe)</td><td>Azərbaycanca (Azerbaijano)</td><td>Bamanankan (Bambara)</td></tr>
  <tr><td>বাংলা (Bengali)</td><td>Български (Búlgaro)</td><td>Català (Catalão)</td><td>中文 (Mandarim Simplificado)</td></tr>
  <tr><td>Hrvatski (Croata)</td><td>Čeština (Tcheco)</td><td>Dansk (Dinamarquês)</td><td>Nederlands (Holandês)</td></tr>
  <tr><td>English (Inglês)</td><td>Eesti (Estoniano)</td><td>Filipino / Tagalog</td><td>Suomi (Finlandês)</td></tr>
  <tr><td>Français (Francês)</td><td>Deutsch (Alemão)</td><td>Ελληνικά (Grego)</td><td>ગુજરાતી (Guzerate)</td></tr>
  <tr><td>Kreyòl ayisyen (haitiano)</td><td>Harshen Hausa (Hauçá)</td><td>हिन्दी (Hindi)</td><td>Magyar (Húngaro)</td></tr>
  <tr><td>Igbo</td><td>Bahasa Indonesia</td><td>Italiano</td><td>日本語 (Japonês)</td></tr>
  <tr><td>ಕನ್ನಡ (Canarês)</td><td>Қазақша (Cazaque)</td><td>ខ្មែរ (Khmer)</td><td>한국어 (Coreano)</td></tr>
  <tr><td>Latina (Latim)</td><td>Latviešu (Letão)</td><td>Lietuvių (Lituano)</td><td>Bahasa Melayu (Malaio)</td></tr>
  <tr><td>മലയാളം (Malaiala)</td><td>मराठी (Marati)</td><td>नेपाली (Nepalês)</td><td>Norsk (Norueguês)</td></tr>
  <tr><td>&lrm;فارسی (Persa)</td><td>Polski (Polonês)</td><td>Português (Brasil)</td><td>ਪੰਜਾਬੀ (Punjabi)</td></tr>
  <tr><td>Runasimi (Quíchua)</td><td>Română (Romeno)</td><td>Русский (Russo)</td><td>Српски (Sérvio)</td></tr>
  <tr><td>Slovenčina (Eslovaco)</td><td>Español (Espanhol)</td><td>Kiswahili (Suaíli)</td><td>Svenska (Sueco)</td></tr>
  <tr><td>தமிழ் (Tâmil)</td><td>తెలుగు (Telugu)</td><td>ไทย (Tailandês)</td><td>繁體中文 (Chinês Tradicional)</td></tr>
  <tr><td>Türkçe (Turco)</td><td>Українська (Ucraniano)</td><td>&lrm;اردو (Urdu)</td><td>Oʻzbekcha (Uzbeque)</td></tr>
  <tr><td>Tiếng Việt (Vietnamita)</td><td>Yorùbá (Iorubá)</td><td>isiZulu (Zulu)</td></tr>
</table>

Revisões de tradução feitas por falantes nativos são muito bem-vindas: se encontrar um termo que soe estranho no seu idioma, abra uma issue.

A troca de idioma é feita em tempo real pelo Painel de Configurações, sem necessidade de reiniciar o aplicativo.

## ദ്ദി( • ᴗ - ) ✧ Sistemas Operacionais Suportados

O Crimson detecta automaticamente o sistema operacional em execução e adapta seu comportamento (caminhos de pasta, localização do FFmpeg, comandos de processo, etc.)

### Windows
| Versão | Status |
|---|---|
| Windows 10 / 11 | [✓] Suporte completo |

### Linux
> [!NOTE]
> A forma recomendada de instalar o Crimson no Linux é pelo **[Flathub](https://flathub.org/apps/io.github.luandevcodes.Crimson)**, que funciona em qualquer distribuição e já traz todas as dependências. O executável avulso (`.tar.gz`) funciona melhor em distribuições recentes.
>
> Para rodar pelo código-fonte, o `ffmpeg` precisa estar instalado via gerenciador de pacotes da sua distribuição. O PySide6 e demais dependências são instalados no ambiente virtual Python. Consulte o [Guia Linux](../Guides/Guia_Linux.md) para instruções detalhadas.

| Família | Exemplos de Distros | Status |
|---|---|---|
| **Arch Linux** | CachyOS *(testado)*, Manjaro, EndeavourOS, Arch puro | [✓] Suporte completo |
| **Debian / Ubuntu** | Ubuntu, Linux Mint, Pop!\_OS, Zorin OS | [✓] Suporte completo |
| **Fedora / RHEL** | Fedora, AlmaLinux, Rocky Linux | [✓] Suporte completo |
| **openSUSE** | Tumbleweed, Leap | [✓] Suporte completo |
| **Alpine Linux** | Alpine puro | [✓] Suporte completo |

## + Guia de Uso e Configuração de Ambiente
Caso você venha a clonar este repositório para inspecionar, executar ou modificar o código através de uma IDE local, existem alguns pré-requisitos fundamentais para o funcionamento.

### Windows
O Crimson não confia na instalação global das dependências no computador do usuário. Ele exige e rastreia o **FFmpeg** em um escopo totalmente local (na mesma pasta do código):

1. **Instale as Bibliotecas**: Instale as bibliotecas com `pip install -r Requirements/requirements_windows.txt`.
2. **Setup do FFmpeg**: Crie uma pasta chamada `ffmpeg` na raiz deste projeto (a mesma pasta onde ficam o `meson.build` e a pasta `crimson/`).
3. Baixe os binários de execução do FFmpeg (.exe) e aloque-os dentro dessa pasta (ffmpeg.exe e ffprobe.exe):
**[ » Acessar Repositório do FFmpeg Builds ](https://github.com/BtbN/FFmpeg-Builds/releases)**

4. Ao rodar o código pela IDE, o Python irá ler o caminho relativo dessa pasta de forma inteligente e injetar temporariamente nas Variáveis de Ambiente (`os.environ["PATH"]`).
5. **Setup do Deno (para compilar)**: Crie uma pasta chamada `deno` na raiz do projeto e coloque nela o `deno.exe`, extraído do arquivo `deno-x86_64-pc-windows-msvc.zip`:
**[ » Acessar as Releases do Deno ](https://github.com/denoland/deno/releases)**

### Linux
No Linux, o FFmpeg é instalado pelo sistema, não sendo necessária pasta local. Consulte o **[Guia Linux completo](../Guides/Guia_Linux.md)** para o passo a passo de instalação de dependências, execução e compilação do executável.

## ° Tecnologias Avançadas de Estabilidade e Otimização
O Crimson passou por otimizações no seu núcleo para resolver gargalos de instabilidade de rede, uso excessivo de CPU e bibliotecas estáticas desatualizadas:
- **Compatibilidade Adaptativa de Fluxos**: Com perfis de extração atualizados, o Crimson seleciona automaticamente fluxos de áudio e vídeo de alta definição (1080p e 4K) compatíveis com mesclagem direta via FFmpeg.
- **Uso reduzido de CPU e GPU**: Adoção de PySide6 (Qt6) com renderização nativa Fusion, cache de ícones em RAM, throttling na barra de progresso e pausa automática de animações quando minimizado, economizando cerca de 85% de ciclos da CPU gráfica.
- **Injeção Modular de Motor de Download**: O Crimson baixa o pacote do motor no PyPI (no máximo uma vez por dia) e valida o SHA-256 e a estrutura dele em uma pasta de validação (staging) antes de injetá-lo no caminho de busca do Python (`sys.path.insert`).

## • Arquitetura de Compilação
O Crimson nasce não só como uma utilidade do dia a dia, mas também com o papel de ser um **projeto de homologação para o sistema de "Releases" do GitHub**.

A arquitetura final do projeto tem como objetivo compilar (via **PyInstaller**) tanto as lógicas do Python quanto os binários do `FFmpeg` na construção de um único artefato autossuficiente. No Windows, esse artefato é um `.exe` portátil; no Linux, um binário ELF compilado. Esse pacote encapsulado será testado nas publicações de Release do GitHub, servindo como modelo para que qualquer pessoa consiga baixar o software de forma limpa e no melhor conceito "Plug and Play".

## ▪ Estrutura do Projeto
Desde a V.4.0.0, o Crimson é um pacote Python modular (`crimson/`) com sistema de build próprio (**Meson**, veja o `meson.build`, e o `pyproject.toml` para o `pip`):

| Módulo | Responsabilidade |
|---|---|
| `crimson/main.py` | Inicialização do aplicativo |
| `crimson/janela.py` | Janela principal e fluxo de download |
| `crimson/dialogos.py` | Janelas de Configurações/Sobre e de Plataformas Suportadas |
| `crimson/widgets.py` | Widgets personalizados (dropdown, barra de progresso, interruptor e fundo animado) |
| `crimson/motor.py` | Motor de download (yt-dlp e FFmpeg), mecanismo de pausa e limpeza de processos |
| `crimson/idiomas.py` / `crimson/temas.py` | As 63 traduções e os 12 temas visuais |
| `crimson/config.py` / `crimson/estado.py` | Configurações salvas, caminhos e estado compartilhado |
| `crimson/icones.py` | Carregamento e recoloração dos ícones |
| `data/` | Atalho (`.desktop`) e metadados AppStream para Linux |

A versão legado de arquivo único (V.3.0.1) foi mantida em `Crimson_Old/` apenas como referência.

---

## ◉ Créditos e Repositórios
Este projeto foi criado com o auxílio de inteligências artificiais (AI), buscando melhoria contínua e novos aprendizados, mas sem omitir seu uso na estruturação e suporte à codificação. 
Além disso, só foi possível graças às excelentes comunidades *Open Source* e aos desenvolvedores e artistas que fornecem ferramentas vitais de forma livre. Meus mais profundos agradecimentos a:

### ◓ Tecnologias Base
- **[yt-dlp](https://github.com/yt-dlp/yt-dlp)**: Motor principal de extração de mídias.
- **[FFmpeg Builds](https://github.com/BtbN/FFmpeg-Builds/releases)**: Processador e conversor integrado de mídia.

### ◒ Design e Ícones
- **[Material Symbols](https://github.com/google/material-design-icons)** (Google, licença Apache 2.0): ícones da interface (interrogação, lixeira, continuar, pausar, configurações, comunidade, limpeza, pasta, recarregar e texto).
- **[Logo do GitHub](https://brand.github.com/)**: logo oficial, usado apenas nos links para repositórios do GitHub. É marca registrada da GitHub, Inc.
- **Ícone do Crimson**: criado por LuanDevCodes.

---

## ! Aviso Legal (Disclaimer)

- **Sem Vínculo Institucional**: O projeto Crimson é uma ferramenta independente de código aberto e não possui qualquer tipo de afiliação, parceria, patrocínio ou endosso por parte de qualquer plataforma ou serviço de mídia.
- **Marcas Registradas**: Todos os nomes de produtos, logotipos, marcas e marcas registradas citados neste projeto pertencem exclusivamente aos seus respectivos proprietários.
- **Responsabilidade do Usuário**: O Crimson é disponibilizado como um cliente de uso geral para arquivamento offline e conversão de mídia. Cabe única e exclusivamente ao usuário certificar-se de que os downloads realizados estão em conformidade com as leis de direitos autorais vigentes em sua jurisdição e com os termos de uso de cada provedor de conteúdo.

---

## ◈ Licença

O projeto **Crimson** é distribuído e licenciado sob os termos da **[GNU General Public License v3.0 (GPLv3)](../LICENSE)**.

Este software é disponibilizado na esperança de que seja útil, mas SEM QUALQUER GARANTIA; sem mesmo a garantia implícita de COMERCIABILIDADE ou ADEQUAÇÃO A UM DETERMINADO PROPÓSITO. Consulte o arquivo [LICENSE](../LICENSE) para obter mais detalhes.

Para consultar as licenças dos componentes e ferramentas de terceiros (FFmpeg, yt-dlp, PySide6, Material Symbols e demais bibliotecas), veja [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md).

---

**Desenvolvido por Luan** <br>
*Ad Infinitum*