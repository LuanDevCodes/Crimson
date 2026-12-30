# Projeto Crimson - Motor de download (yt-dlp + FFmpeg), pausa e limpeza de processos
# Copyright (C) 2026 LuanDevCodes
# SPDX-License-Identifier: GPL-3.0-or-later

import os           # Biblioteca para interagir com o sistema operacional (caminhos, variáveis de ambiente e PID)
import errno        # Códigos de erro do sistema (ex: ENOSPC = disco cheio)
import sys          # Necessário para identificar se está rodando como .exe e para ajustar o caminho de importação
import glob         # Para procurar arquivos na pasta temporária pelo nome
import math         # Arredonda o tempo restante para cima
import shutil       # Usado para limpeza segura de pastas temporárias e localização de binários no sistema
import subprocess   # Usado para executar comandos do sistema (como atualizar o yt-dlp ou finalizar processos)
import time         # Usado para saber a idade dos arquivos que sobraram na pasta temporária
import re           # Expressões regulares, são bem úteis para manipular, localizar e filtrar strings
import random       # Sorteia a duração da pausa longa entre os vídeos da playlist
import threading    # Acompanha a conversão do FFmpeg em paralelo, enquanto o yt-dlp espera ela terminar

from crimson.config import SISTEMA, lib_dir, temp_dir, registrar_erro

# --- Controle de várias janelas do Crimson abertas ao mesmo Tempo ---
# Cada janela aberta segura uma "trava" num arquivo próprio da pasta 'Lib/instancias' enquanto estiver aberta
# O sistema solta a trava sozinho quando a janela fecha (mesmo se ela travar ou o PC desligar)
pasta_travas = os.path.join(lib_dir, 'instancias')

def travar_arquivo(arquivo):

    # Tenta travar o arquivo sem esperar, devolve True se conseguiu (False = outra janela já segura a trava)
    try:
        if SISTEMA == 'Windows':
            import msvcrt
            arquivo.seek(0)
            msvcrt.locking(arquivo.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(arquivo.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        return False

def outra_instancia_aberta(caminho_proprio):

    # Testa a trava de cada janela registrada: se alguma ainda estiver segura, há outra janela do Crimson aberta
    # Os arquivos de janelas que já fecharam ficam livres, e são apagados aqui (o desta janela é pulado)
    ha_outra = False
    for caminho in glob.glob(os.path.join(glob.escape(pasta_travas), '*.lock')):
        if os.path.abspath(caminho) == os.path.abspath(caminho_proprio):
            continue
        try:
            with open(caminho, 'a+') as arquivo:
                livre = travar_arquivo(arquivo)  # Ao sair do 'with', o arquivo fecha e a trava de teste é solta
        except OSError:
            livre = False  # No Windows, o arquivo travado por outra janela pode nem abrir
        if livre:
            try:
                os.remove(caminho)
            except OSError:
                pass
        else:
            ha_outra = True
    return ha_outra

# Se algo der errado aqui (ex: pasta sem permissão), o Crimson segue como antes, como se fosse a única janela
trava_desta_janela = None
try:
    os.makedirs(pasta_travas, exist_ok=True)
    # Primeiro esta janela segura a própria trava, e só depois olha as outras: assim, se duas janelas abrirem
    # no mesmo instante, cada uma já enxerga a trava da outra
    # A trava fica aberta enquanto o Crimson estiver rodando (o nome usa o PID e a hora, para ser único)
    caminho_trava = os.path.join(pasta_travas, f"{os.getpid()}_{int(time.time() * 1000)}.lock")
    trava_desta_janela = open(caminho_trava, 'a+')
    travar_arquivo(trava_desta_janela)
    HA_OUTRA_INSTANCIA = outra_instancia_aberta(caminho_trava)
except Exception as erro_trava:
    registrar_erro("trava_instancias", erro_trava)
    HA_OUTRA_INSTANCIA = False

# --- Injeção de Dependência Modular com Autorrecuperação ---
# Procura se o motor do yt-dlp já foi baixado na pasta Lib
# Se existir, força o Python a ler as bibliotecas dessa pasta antes das bibliotecas congeladas (PyInstaller)
path_yt_dlp = os.path.join(lib_dir, 'yt-dlp-master')

# Atualização baixada na execução anterior: ela fica guardada em 'yt-dlp-novo' e só entra no lugar agora,
# antes do import, para nunca apagar arquivos de um motor que está em uso
# Com outra janela do Crimson aberta, a troca espera: ela ainda está usando o motor atual
path_yt_dlp_novo = os.path.join(lib_dir, 'yt-dlp-novo')
if not HA_OUTRA_INSTANCIA and os.path.isfile(os.path.join(path_yt_dlp_novo, 'yt_dlp', '__init__.py')):
    try:
        shutil.rmtree(path_yt_dlp, ignore_errors=True)
        os.replace(path_yt_dlp_novo, path_yt_dlp)
    except OSError as erro_troca:
        registrar_erro("trocar_motor_yt_dlp", erro_troca)

if os.path.exists(path_yt_dlp):
    # O .exe vem com a gravação de '.pyc' desligada, e sem eles o Python traduz o motor baixado inteiro de novo a cada
    # abertura. Com a gravação ligada, isso só acontece uma vez por versão
    sys.dont_write_bytecode = False
    sys.path.insert(0, path_yt_dlp)  # O insert 0 diz basicamente "olhe aqui antes de qualquer outro lugar"

try:
    import yt_dlp  # Tenta importar o motor atualizado (ou local se a pasta externa não existir)
except Exception as erro_import_ytdlp:

    # Se a pasta externa estiver corrompida por queda de energia/rede anterior, limpa e usa o motor nativo
    registrar_erro("import_yt_dlp_externo", erro_import_ytdlp)

    if path_yt_dlp in sys.path:
        sys.path.remove(path_yt_dlp)
    for modulo_nome in list(sys.modules.keys()):
        if modulo_nome == "yt_dlp" or modulo_nome.startswith("yt_dlp."):
            sys.modules.pop(modulo_nome, None)
    # Com outra janela do Crimson aberta, a pasta não é apagada (ela pode estar usando esse motor)
    if not HA_OUTRA_INSTANCIA:
        shutil.rmtree(path_yt_dlp, ignore_errors=True)
    import yt_dlp

# Peças do yt-dlp usadas pelas etapas de conversão do Crimson (importadas depois de escolher qual yt-dlp usar)
from yt_dlp.postprocessor.ffmpeg import FFmpegPostProcessor
from yt_dlp.utils import PostProcessingError

# Pasta raiz do projeto (um nível acima de 'crimson/'); dentro do .exe do PyInstaller é a pasta temporária do executável
caminho_base = getattr(sys, '_MEIPASS', os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Localização dinâmica do FFmpeg compatível com diferentes distros Linux, Flatpak, Homebrew e Windows
if SISTEMA == 'Windows':
    caminho_ffmpeg_local = os.path.join(caminho_base, 'ffmpeg')
    os.environ["PATH"] = os.environ.get("PATH", "") + os.pathsep + caminho_ffmpeg_local
    binario_ffmpeg = shutil.which("ffmpeg")
    caminho_ffmpeg_dir = os.path.dirname(binario_ffmpeg) if binario_ffmpeg else caminho_ffmpeg_local
else:
    binario_ffmpeg = shutil.which("ffmpeg")
    caminho_ffmpeg_dir = os.path.dirname(binario_ffmpeg) if binario_ffmpeg else '/usr/bin'

# --- Runtime de JavaScript (Deno) ---
# Algumas páginas de vídeo dependem de JavaScript para funcionar, e o yt-dlp precisa de um runtime para lê-las
# O Deno é o runtime recomendado pelo yt-dlp. Ele roda o código isolado, sem acesso aos arquivos nem à internet
nome_deno = 'deno.exe' if SISTEMA == 'Windows' else 'deno'
caminho_deno_local = os.path.join(caminho_base, 'deno', nome_deno)
binario_deno = caminho_deno_local if os.path.isfile(caminho_deno_local) else shutil.which('deno')

# --- Limpeza Segura de Processos Filhos ---
def encerrar_processos_filhos():

    # Finaliza apenas processos do FFmpeg criados por esta instância do Crimson (preservando outros apps do usuário)
    meu_pid = os.getpid()

    try:
        if SISTEMA == 'Windows':
            cmd_ps = (
                f"Get-CimInstance Win32_Process -Filter \"ParentProcessId = {meu_pid}\" | "
                "ForEach-Object { "
                "if ($_.Name -ieq 'ffmpeg.exe' -or $_.Name -ieq 'ffprobe.exe') { "
                "Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue "
                "} "
                "Get-CimInstance Win32_Process -Filter \"ParentProcessId = $($_.ProcessId)\" | "
                "Where-Object { $_.Name -ieq 'ffmpeg.exe' -or $_.Name -ieq 'ffprobe.exe' } | "
                "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue } "
                "}"
            )
            subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command", cmd_ps],
                capture_output=True,
                timeout=5,
                creationflags=subprocess.CREATE_NO_WINDOW
            )
        else:
            subprocess.run(
                ["pkill", "-KILL", "-P", str(meu_pid), "-x", "ffmpeg"],
                capture_output=True
            )
            subprocess.run(
                ["pkill", "-KILL", "-P", str(meu_pid), "-x", "ffprobe"],
                capture_output=True
            )
            res = subprocess.run(["pgrep", "-P", str(meu_pid)], capture_output=True, text=True)
            for linha in res.stdout.splitlines():
                pid_filho = linha.strip()
                if pid_filho.isdigit():
                    subprocess.run(
                        ["pkill", "-KILL", "-P", pid_filho, "-x", "ffmpeg"],
                        capture_output=True
                    )
    except Exception as erro_proc:
        registrar_erro("encerrar_processos_filhos", erro_proc)

# --------------------------------------------------------------------------------------------------------------------
# --- Mecanismo de Pausa Customizado (O Truque da Exceção) ---
# O yt-dlp é excelente, mas não possui uma função nativa de "pausa"
# Para contornar isso, nós criamos nossa própria Classe de Erro (Exception) abaixo. A lógica funciona em 4 passos:
# 1. O yt-dlp aciona o "espião" (a função atualizar_progresso) a cada avanço percentual do download
# 2. Se o usuário tiver clicado no botão Pausa, o espião dispara esse erro abaixo intencionalmente (raise DownloadPausado)
# 3. O disparo do erro corta a linha de execução do yt-dlp na mesma hora, forçando ele a parar e deixar o arquivo '.part' salvo na pasta
# 4. A função 'thread_download' pega esse erro no bloco 'try...except' e simplesmente dá um "pass" (ignora), evitando que o aplicativo quebre ou trave
# Quando o usuário clica em "Continuar", apenas mando ele baixar novamente. O yt-dlp acha o arquivo '.part' na pasta e retoma de onde o corte ocorreu
# Ela herda de 'DownloadCancelled' (a exceção de cancelamento do próprio yt-dlp) porque, em playlists, o yt-dlp
# pula qualquer outro erro e segue para o próximo vídeo; o cancelamento é o único erro que ele sempre deixa passar
class DownloadPausado(yt_dlp.utils.DownloadCancelled):
    pass

# --- Limpeza de Restos Antigos na Pasta Temporária ---
def limpar_temp_antigo(horas=24):

    # Apaga da pasta temporária o que ficou para trás há mais de 'horas' (ex: depois de uma queda de energia)
    # Itens recentes são preservados, pois podem ser um download pausado de outra janela do Crimson
    limite = time.time() - horas * 3600
    try:
        for nome in os.listdir(temp_dir):
            caminho = os.path.join(temp_dir, nome)
            try:
                if os.path.getmtime(caminho) < limite:
                    if os.path.isdir(caminho):
                        shutil.rmtree(caminho, ignore_errors=True)
                    else:
                        os.remove(caminho)
            except OSError:
                pass
    except OSError as erro_limpeza:
        registrar_erro("limpar_temp_antigo", erro_limpeza)

# --- Detecção de Disco Cheio ---
def erro_disco_cheio(erro):

    """
    Descobre se um erro foi causado por falta de espaço em disco
    O yt-dlp costuma "embrulhar" o erro original do sistema dentro do dele, então procura em toda a cadeia de erros:
    -> Linux/macOS: OSError com errno 28 (ENOSPC, "No space left on device")
    -> Windows: OSError com winerror 112 (ERROR_DISK_FULL)
    """

    vistos = set()
    while erro is not None and id(erro) not in vistos:
        vistos.add(id(erro))
        if isinstance(erro, OSError) and (erro.errno == errno.ENOSPC or getattr(erro, 'winerror', None) == 112):
            return True
        texto = str(erro)
        if "No space left on device" in texto or "not enough space on the disk" in texto:
            return True

        # Próximo elo da cadeia: o erro original guardado pelo yt-dlp (exc_info) ou pelo próprio Python (__cause__/__context__)
        exc_info = getattr(erro, 'exc_info', None)
        if exc_info and len(exc_info) > 1 and exc_info[1] is not erro:
            erro = exc_info[1]
        else:
            erro = erro.__cause__ or erro.__context__
    return False

# --- Tradução de Erros para o Usuário ---
# O yt-dlp devolve mensagens técnicas em inglês (ex: "ERROR: [youtube] abc: Private video. Sign in if...")
# Esta lista liga trechos dessas mensagens a uma chave do dicionário de idiomas, com um texto amigável e traduzido
# A ordem importa e a primeira categoria que bater vence (ex: "Private video. Sign in..." deve virar "indisponível", não "login")
CATEGORIAS_ERRO = [
    ("erro_ao_vivo",       ["live event will begin", "premieres in", "this live event", "is upcoming", "will begin in"]),
    ("erro_drm",           ["drm"]),
    ("erro_regiao",        ["not available in your country", "in your country", "from your location", "geo restrict", "geo-restrict"]),
    ("erro_bloqueio",      ["http error 429", "too many requests", "rate-limit", "rate limit", "http error 403", "forbidden"]),
    ("erro_indisponivel",  ["private video", "this video is private", "has been removed", "http error 404", "http error 410"]),
    ("erro_login",         ["sign in", "log in", "logged-in", "logged in", "login", "confirm your age", "age-restricted", "age restricted",
                            "inappropriate for some users", "members-only", "members only", "join this channel", "cookies", "authentication",
                            "purchase", "payment", "rental", "premium"]),
    ("erro_formato",       ["requested format is not available", "format is not available", "no video formats found", "no formats found"]),
    ("erro_conversao",     ["ffmpeg", "ffprobe", "postprocessing", "conversion failed", "invalid data found"]),  # Antes de "not found", por causa do "ffmpeg not found"
    ("erro_conexao",       ["http error 5"]),  # Antes de "unavailable", por causa do "503: Service Unavailable" (servidor fora do ar)
    ("erro_indisponivel",  ["unavailable", "does not exist", "not found", "been deleted", "terminated", "no longer available"]),
    ("erro_conexao",       ["unable to download", "getaddrinfo", "name or service not known", "temporary failure in name resolution",
                            "timed out", "connection", "network is unreachable", "urlopen error", "http error 5", "ssl"]),
    ("erro_link_invalido", ["unsupported url", "is not a valid url", "not a valid url"]),
    ("erro_permissao",     ["permission denied", "errno 13", "read-only file system", "errno 30", "access is denied", "winerror 5"]),
]

def classificar_erro(mensagem):

    # Devolve a chave do dicionário de idiomas com a explicação amigável do erro (ou a genérica, se nenhuma bater)
    texto = str(mensagem)

    # Tira do texto os links e a identificação do vídeo (ex: "[site] aB3drmXy9: "), que não explicam o erro
    # e podem conter trechos que enganam a busca (um link com "premium" ou um código de vídeo com "drm")
    texto = re.sub(r'https?://\S+', ' ', texto)
    texto = re.sub(r'\[[^\]]+\]\s*[^\s:]+:', ' ', texto)
    texto = texto.lower()

    for chave, trechos in CATEGORIAS_ERRO:
        if any(trecho in texto for trecho in trechos):
            return chave
    return "erro_desconhecido"

def espaco_livre(*pastas):

    # Devolve o menor espaço livre (em bytes) entre as pastas informadas (a pasta temporária e a de destino)
    livres = []
    for pasta in pastas:
        if pasta and os.path.isdir(pasta):
            try:
                livres.append(shutil.disk_usage(pasta).free)
            except OSError:
                pass
    return min(livres) if livres else 0

def localizar_arquivo_final(info, nome_temporario):

    # Depois de todas as conversões, o yt-dlp informa o caminho do arquivo final em 'requested_downloads'
    for item in (info or {}).get('requested_downloads') or []:
        caminho = item.get('filepath')
        if caminho and os.path.exists(caminho):
            return caminho

    # Plano B: procura na pasta temporária pelo nome do download, ignorando arquivos parciais
    candidatos = [
        arq for arq in glob.glob(glob.escape(os.path.join(temp_dir, nome_temporario)) + ".*")
        if not arq.endswith((".part", ".ytdl", ".temp"))
    ]
    if not candidatos:
        raise FileNotFoundError("O arquivo final não foi encontrado na pasta temporária.")
    return max(candidatos, key=os.path.getsize)

# Qualidades disponíveis (valores internos, salvos no JSON)
# Áudio: taxa de bits em kbps | Vídeo: altura máxima em pixels | "melhor" = a maior que o site oferecer
QUALIDADES_AUDIO = ["melhor", "320", "256", "192", "128", "96", "64", "48"]
QUALIDADES_VIDEO = ["melhor", "4320", "2160", "1440", "1080", "720", "480", "360", "240", "144"]

# Formatos disponíveis, na ordem em que aparecem na tela (os mais comuns primeiro)
FORMATOS_AUDIO = ["mp3", "m4a", "aac", "opus", "ogg", "flac", "alac", "wav", "aiff"]
FORMATOS_VIDEO = ["mp4", "mkv", "webm", "mov", "gif"]

def extensao_do_formato(formato):

    # Quase sempre a extensão é o próprio nome do formato, a exceção é o alac, que é guardado em arquivos '.m4a'
    return "m4a" if formato == "alac" else formato

def arquivos_da_playlist(pasta_playlist):

    # Lista os arquivos prontos de uma playlist (ignorando os parciais), em ordem, junto com o título de cada um
    # O título vem do próprio nome do arquivo, que o yt-dlp montou como "001 - Título.ext"
    arquivos = []
    for arq in sorted(glob.glob(os.path.join(glob.escape(pasta_playlist), "*"))):
        if os.path.isfile(arq) and not arq.endswith((".part", ".ytdl", ".temp")):
            arquivos.append((arq, os.path.splitext(os.path.basename(arq))[0]))
    if not arquivos:
        raise FileNotFoundError("Nenhum arquivo da playlist foi encontrado na pasta temporária.")
    return arquivos

class RegistradorYtDlp:

    """
    "Ouvinte" das mensagens do yt-dlp, com duas funções:
    -> Pausar e Cancelar enquanto a página do vídeo ainda está sendo lida: nessa hora não há progresso de download
       para interromper, mas o yt-dlp escreve uma mensagem a cada passo, e aqui aproveito para ver se o usuário clicou
    -> Nas playlists, o yt-dlp pula os vídeos que falham e só escreve o erro no terminal, este registrador guarda
       esses erros numa lista, para avisar o usuário no final (e descobrir se o disco encheu)
    """

    def __init__(self, falhas, hook_progresso):
        self.falhas = falhas
        self.hook_progresso = hook_progresso

    def debug(self, mensagem):
        self.hook_progresso({'status': 'lendo'})  # Interrompe aqui mesmo se o usuário pausou ou cancelou
        # As linhas de progresso ("[download]  42.0% ...") chegam aqui o tempo todo: não imprimo para não poluir o terminal
        if not mensagem.startswith('[download]'):
            print(mensagem)

    def info(self, mensagem):
        self.debug(mensagem)

    def warning(self, mensagem):
        pass

    def error(self, mensagem):
        print(mensagem)
        self.falhas.append(mensagem)

# --- Tempo Restante do Download ---
class EstimadorTempo:

    """
    Calcula quanto falta para o download terminar, sem os saltos da conta do yt-dlp (que recomeça a cada bloco de 10 MB e aconteciam anteriormente)
    -> Usa a velocidade média dos últimos 15 segundos, assim uma oscilação rápida quase não muda o resultado
    -> Desconta 15% dessa velocidade: é melhor o download terminar antes do previsto do que depois
    -> O valor muda no máximo uma vez por segundo, e só sobe se a internet piorar de verdade
    """

    JANELA = 15       # Segundos de histórico usados na média
    MINIMO = 3        # Segundos de download antes de mostrar a primeira estimativa
    FOLGA = 0.15      # Desconto na velocidade média

    def __init__(self):
        self.recomecar()

    def recomecar(self):
        self.arquivo = None       # Arquivo que está sendo baixado (o vídeo e o áudio podem vir separados)
        self.amostras = []        # Histórico: (momento, bytes baixados até ali)
        self.restante = None      # Última estimativa, em segundos
        self.momento = None       # Quando ela foi calculada

    def atualizar(self, arquivo, baixados, total, agora=None):

        # Devolve a estimativa em segundos, ou None enquanto ainda não há dados suficientes
        agora = time.monotonic() if agora is None else agora

        # Arquivo novo, ou download que voltou para trás: o histórico antigo não serve mais
        if arquivo != self.arquivo or (self.amostras and baixados < self.amostras[-1][1]):
            self.recomecar()
            self.arquivo = arquivo
        self.amostras.append((agora, baixados))
        while len(self.amostras) > 2 and agora - self.amostras[1][0] >= self.JANELA:
            self.amostras.pop(0)

        inicio, baixados_no_inicio = self.amostras[0]
        duracao = agora - inicio
        
        if duracao < self.MINIMO or baixados <= baixados_no_inicio:
            return self.restante
        
        if self.momento is not None and agora - self.momento < 1:
            return self.restante

        velocidade = (baixados - baixados_no_inicio) / duracao * (1 - self.FOLGA)
        novo = max(0, total - baixados) / velocidade
        
        if self.restante is not None:
            # Se nada mudou na internet, o tempo restante de agora é o anterior menos os segundos que passaram
            esperado = max(0, self.restante - (agora - self.momento))
            if novo > esperado * 1.2 + 1:
                novo = esperado + (novo - esperado) * 0.3    # Piorou bastante: sobe aos poucos
            elif novo > esperado:
                novo = esperado                              # Piorou pouco: ignora e continua a contagem
        self.restante = novo
        self.momento = agora

        return novo

def formatar_tempo(segundos):

    # Escreve o tempo como "00:42" ou, quando passa de uma hora, "1:05:09"
    if segundos is None:
        return "--"

    minutos, segundos = divmod(math.ceil(segundos), 60)
    horas, minutos = divmod(minutos, 60)
    return f"{horas}:{minutos:02d}:{segundos:02d}" if horas else f"{minutos:02d}:{segundos:02d}"

# --- Porcentagem da Conversão ---
class AcompanhaConversao:

    """
    Descobre em que ponto a conversão do FFmpeg está
    O FFmpeg escreve num arquivo de texto até que momento da mídia já chegou (opção '-progress'), e aqui esse momento é
    comparado com a duração total. O yt-dlp avisa quando cada etapa começa e termina, chamando 'avisar'
    """

    def __init__(self, hook_progresso, nome_temporario):
        self.hook_progresso = hook_progresso
        # O nome começa diferente dos arquivos do download, para nunca ser confundido com um deles
        self.caminho = os.path.join(temp_dir, f"progresso_{nome_temporario}.txt")
        self.parar = None    # Evento que encerra o acompanhamento da etapa atual

    def argumentos_ffmpeg(self):
        return ['-progress', f'file:{self.caminho}']

    def avisar(self, d):

        # As etapas 'Fixup' são correções de menos de um segundo, mostrar a porcentagem delas só confundiria
        etapa = d.get('postprocessor') or ''
        
        if d['status'] == 'started' and not etapa.startswith(('Fixup', 'MoveFiles')):
            self.encerrar()
            duracao = (d.get('info_dict') or {}).get('duration')
            if duracao and etapa == 'CriarGif':
                duracao = min(duracao, CriarGifPP.SEGUNDOS)    # O GIF usa só o começo do vídeo

            if duracao:
                self.parar = threading.Event()
                threading.Thread(target=self.acompanhar, args=(self.parar, duracao), daemon=True).start()
        elif d['status'] == 'finished':
            self.encerrar()

    def encerrar(self):

        # Para o acompanhamento e apaga o arquivo de texto
        if self.parar:
            self.parar.set()
            self.parar = None
        try:
            os.remove(self.caminho)
        except OSError:
            pass    # Ele pode nem existir (ex: etapa que não usa o FFmpeg)

    def acompanhar(self, parar, duracao):
        while not parar.wait(0.2):
            try:
                with open(self.caminho, encoding='utf-8', errors='ignore') as arquivo:
                    momentos = re.findall(r'out_time_us=(\d+)', arquivo.read())
                if momentos and not parar.is_set():
                    # Segura em 99%: depois do último trecho, o FFmpeg ainda organiza o arquivo por alguns instantes
                    porcentagem = min(99, int(int(momentos[-1]) / 1_000_000 / duracao * 100))
                    self.hook_progresso({'status': 'convertendo', 'porcentagem': porcentagem})
            except DownloadPausado:
                return    # Cancelado: quem encerra a conversão é a janela, aqui só paro de acompanhar
            except OSError:
                pass      # O FFmpeg ainda não criou o arquivo

# --- Etapas de Conversão (rodam depois do download, usando o FFmpeg) ---
# Elas são 'postprocessors' do yt-dlp: ele chama 'run' quando o arquivo termina de baixar
# 'run' devolve duas coisas: a lista de arquivos que podem ser apagados e as informações do download atualizadas

class EtapaConversao(FFmpegPostProcessor):

    # Base das três etapas abaixo, com a parte que é igual em todas elas
    def converter(self, origem, destino, opcoes, opcoes_entrada=()):

        # Grava em um arquivo provisório e só dá o nome final quando termina. Assim, se faltar espaço no meio,
        # não sobra um arquivo pela metade que pareceria pronto ao continuar o download
        nome, extensao = os.path.splitext(destino)
        provisorio = f"{nome}.temp{extensao}"
        try:
            self.real_run_ffmpeg([(origem, list(opcoes_entrada))], [(provisorio, opcoes)])
        except Exception:
            if os.path.exists(provisorio):
                os.remove(provisorio)
            raise
        os.replace(provisorio, destino)

class ConverterAudioPP(EtapaConversao):

    """
    Extrai o áudio e converte para o formato escolhido
    O yt-dlp tem uma etapa parecida, mas ela não gera aiff, e quem pede alac ou aac recebe outro tipo de arquivo
    """

    # Formato: (codec que o FFmpeg usa, nome desse codec dentro do arquivo, opção de melhor qualidade)
    # Os formatos sem perda (flac, alac, wav e aiff) não têm opção de qualidade, pois guardam o som inteiro
    CODECS = {
        "mp3":  ("libmp3lame", "mp3", ["-q:a", "0"]),
        "m4a":  ("aac", "aac", ["-q:a", "4"]),
        "aac":  ("aac", "aac", ["-q:a", "4"]),
        "opus": ("libopus", "opus", ["-b:a", "160k"]),
        "ogg":  ("libvorbis", "vorbis", ["-q:a", "10"]),
        "flac": ("flac", "flac", None),
        "alac": ("alac", "alac", None),
        "wav":  ("pcm_s16le", "pcm_s16le", None),
        "aiff": ("pcm_s16be", "pcm_s16be", None)
    }

    def __init__(self, formato, qualidade):
        super().__init__()
        self.formato = formato
        self.qualidade = qualidade    # "melhor" ou a taxa em kbps (ex: "192")

    def run(self, info):
        origem = info["filepath"]
        codec, nome_codec, melhor = self.CODECS[self.formato]
        dados = self.get_metadata_object(origem)
        audio = next((faixa for faixa in dados.get("streams", []) if faixa.get("codec_type") == "audio"), None)
        if audio is None:
            raise PostProcessingError("this media has no audio stream")

        # Taxa atual em kbps (alguns arquivos só informam a taxa total, que serve quando não há vídeo junto)
        taxa_atual = float(audio.get("bit_rate") or 0) / 1000
        if not taxa_atual and len(dados["streams"]) == 1:
            taxa_atual = float(dados.get("format", {}).get("bit_rate") or 0) / 1000

        # Se o som já está no formato certo, só copia, pois converter de novo perderia qualidade sem necessidade
        # A exceção é quando a taxa atual é bem maior que a pedida (a folga de 25% cobre as variações normais)
        copiar = audio.get("codec_name") == nome_codec
        if copiar and melhor and self.qualidade != "melhor" and taxa_atual > int(self.qualidade) * 1.25:
            copiar = False

        extensao = extensao_do_formato(self.formato)
        if copiar and info["ext"] == extensao and len(dados["streams"]) == 1:
            return [], info    # Já está pronto (ex: playlist retomada)

        if copiar:
            opcoes = ["-c:a", "copy"]
        else:
            opcoes = ["-c:a", codec]
            if melhor and self.qualidade == "melhor":
                opcoes += melhor
            elif melhor:
                taxa = int(self.qualidade)
                if self.formato in ("opus", "ogg"):
                    # Estes dois recusam taxas altas demais para a quantidade de canais (ex: 320 kbps em som mono)
                    taxa = min(taxa, 160 * int(audio.get("channels") or 2))
                opcoes += ["-b:a", f"{taxa}k"]
            if self.formato in ("opus", "ogg"):
                opcoes += ["-ar", "48000"]    # Amostragem aceita em todas as taxas

        destino = os.path.splitext(origem)[0] + "." + extensao
        self.converter(origem, destino, ["-map", "0:a:0", "-vn", *opcoes])

        info["filepath"], info["ext"] = destino, extensao
        return [origem] if origem != destino else [], info

class AjustarVideoPP(EtapaConversao):

    """
    Troca a "embalagem" do vídeo para o formato escolhido, sem refazer a imagem nem o som (leva segundos)
    Quando a troca é impossível ou o tamanho pedido não existe, anota em 'ressalvas' para a janela avisar no final
    """

    # O que cada embalagem aceita: (imagem, som). O mkv aceita tudo, então não precisa estar aqui
    ACEITA = {
        "mp4":  (("h264", "hevc", "av1", "vp9", "mpeg4"), ("aac", "mp3", "opus", "ac3", "eac3", "flac", "alac")),
        "webm": (("vp8", "vp9", "av1"), ("opus", "vorbis")),
        "mov":  (("h264", "hevc", "mpeg4"), ("aac", "mp3", "alac", "ac3"))
    }

    def __init__(self, formato, qualidade, ressalvas):
        super().__init__()
        self.formato = formato
        self.qualidade = qualidade
        self.ressalvas = ressalvas

    def cabe(self, extensao, faixas):

        # Diz se todas as faixas de imagem e som do arquivo são aceitas pela embalagem
        if extensao == "mkv":
            return True
        imagens, sons = self.ACEITA[extensao]
        return all(faixa.get("codec_name") in (imagens if faixa["codec_type"] == "video" else sons) for faixa in faixas)

    def run(self, info):
        origem = info["filepath"]
        faixas = [
            faixa for faixa in self.get_metadata_object(origem).get("streams", [])
            if faixa.get("codec_type") in ("video", "audio") and not (faixa.get("disposition") or {}).get("attached_pic")
        ]

        # Tenta o formato pedido, depois o mp4, se nenhum servir, o arquivo fica como o site entregou
        for extensao in (self.formato, "mp4"):
            if info["ext"] == extensao:
                break
            if self.cabe(extensao, faixas):
                destino = os.path.splitext(origem)[0] + "." + extensao
                opcoes = ["-map", "0:v?", "-map", "0:a?", "-c", "copy"]
                if extensao in ("mp4", "mov"):
                    opcoes += ["-movflags", "+faststart"]    # O vídeo abre mais rápido quando é enviado para a internet
                self.converter(origem, destino, opcoes)
                info["filepath"], info["ext"] = destino, extensao
                break

        ressalva = {}
        if info["ext"] != self.formato:
            ressalva["formato"] = (self.formato, info["ext"])
        entregue = self.conferir_tamanho(faixas)
        if entregue:
            ressalva["tamanho"] = (f"{self.qualidade}p", f"{entregue}p")
        if ressalva:
            self.ressalvas.append(ressalva)

        return [origem] if info["filepath"] != origem else [], info

    def conferir_tamanho(self, faixas):

        """
        Devolve o tamanho entregue (ex: 720) se ele for diferente do pedido, ou None se estiver certo
        -> O lado menor é a medida principal, assim um vídeo em pé de 1080 x 1920 também é 1080p
        -> Um filme de 1920 x 816 também é 1080p, só que mais largo, por isso o lado maior conta como alternativa
        """

        imagem = next((faixa for faixa in faixas if faixa["codec_type"] == "video"), None)
        if self.qualidade == "melhor" or not imagem or not imagem.get("width") or not imagem.get("height"):
            return None

        pedido = int(self.qualidade)
        menor, maior = sorted((imagem["width"], imagem["height"]))
        equivalente = max(menor, round(maior * 9 / 16))    # Tamanho que este vídeo teria se fosse 16:9
        if menor > pedido * 1.05:
            equivalente = menor        # Só existia maior que o pedido
        elif equivalente >= pedido * 0.95:
            return None                # A folga de 5% cobre medidas quebradas, como 1918 x 1078

        # Mostra o nome conhecido (ex: 720) quando a medida é quase igual a ele
        for conhecido in QUALIDADES_VIDEO[1:]:
            if abs(equivalente - int(conhecido)) <= int(conhecido) * 0.05:
                return int(conhecido)
        return equivalente

class CriarGifPP(EtapaConversao):

    """
    Transforma o começo do vídeo em um GIF sem som
    O GIF comprime muito mal, então a duração, o tamanho e os quadros por segundo são limitados
    """

    SEGUNDOS = 15    # Duração máxima
    LADO = 480       # Tamanho máximo do lado maior, em pixels
    QUADROS = 12     # Quadros por segundo

    def run(self, info):
        origem = info["filepath"]
        if info["ext"] == "gif":
            return [], info    # Já está pronto (ex: playlist retomada)
        destino = os.path.splitext(origem)[0] + ".gif"

        # O GIF só tem 256 cores: 'palettegen' escolhe as melhores para este vídeo, e 'paletteuse' pinta com elas
        filtro = (
            f"fps={self.QUADROS},scale='min({self.LADO},iw)':'min({self.LADO},ih)':force_original_aspect_ratio=decrease:flags=lanczos,"
            "split[a][b];[a]palettegen[cores];[b][cores]paletteuse"
        )
        # O limite de tempo vai na entrada, para o FFmpeg nem ler o resto do vídeo
        self.converter(origem, destino, ["-an", "-vf", filtro, "-loop", "0"], opcoes_entrada=["-t", str(self.SEGUNDOS)])

        info["filepath"], info["ext"] = destino, "gif"
        return [origem], info

class PausaEntreVideos:

    """
    Espaça os downloads seguidos para não sobrecarregar os servidores:
    -> antes de cada vídeo (menos o primeiro), uma pausa aleatória de 2 a 5 segundos
    -> a cada 15 vídeos, uma pausa maior, de 15 a 30 segundos
    -> 'pausar_primeiro' pausa também antes do primeiro (usado nos links da fila depois do primeiro)
    Ela entra no yt-dlp como 'match_filter', uma função que ele chama antes de baixar cada vídeo
    Diferente da pausa do próprio yt-dlp, esta pode ser interrompida pelos botões Pausar e Cancelar
    """

    A_CADA = 15  # Quantos vídeos entre uma pausa longa e outra

    def __init__(self, hook_progresso, molde_existente, pausar_primeiro=False):
        self.hook_progresso = hook_progresso
        self.molde_existente = molde_existente  # Função que diz onde ficariam os arquivos daquele vídeo na pasta temporária
        self.pausar_primeiro = pausar_primeiro
        self.vistos = set()  # Ids dos vídeos que já passaram por aqui
        self.novos = 0       # Quantos vídeos realmente começaram a ser baixados agora

    def __call__(self, info, *, incomplete):
        # Enquanto o yt-dlp ainda lê a lista (incomplete=True), os dados do vídeo estão pela metade: só deixa seguir
        if incomplete:
            return None

        # O yt-dlp pode consultar o filtro mais de uma vez para o mesmo vídeo, então cada vídeo (id) conta só uma vez
        id_video = info.get('id')
        if id_video in self.vistos:
            return None
        self.vistos.add(id_video)

        # Vídeo que já tem arquivo na pasta temporária (download sendo retomado): segue sem pausa e fora da contagem
        if glob.glob(self.molde_existente(info)):
            return None

        # Pausa longa antes do 16º, 31º, 46º... vídeo novo. Nos outros, a pausa curta
        if self.novos > 0 and self.novos % self.A_CADA == 0:
            self.esperar(15, 30, info)
        elif self.novos > 0 or self.pausar_primeiro:
            self.esperar(2, 5, info)
        self.novos += 1
        return None  # None = pode baixar este vídeo

    def esperar(self, minimo, maximo, info):
        fim = time.time() + random.uniform(minimo, maximo)
        while time.time() < fim:
            # Chama o "espião" do progresso aos poucos: ele atualiza a tela e, se o usuário pausar ou cancelar,
            # interrompe a espera na hora
            self.hook_progresso({'status': 'aguardando', 'info_dict': info})
            time.sleep(0.25)

# --- Conversão de Links do Vimeo ---
# Desde 2026 o Vimeo exige login para ler a página comum do vídeo (vimeo.com/ID), e o yt-dlp falha com
# "The web client only works when logged-in". Já o player embutido (player.vimeo.com/video/ID) funciona sem login
# reconhece padrões como 'vimeo.com/ID', 'vimeo.com/ID/CODIGO' (vídeo não listado), 'vimeo.com/channels/NOME/ID',
# 'vimeo.com/groups/NOME/videos/ID', 'vimeo.com/album/NOME/video/ID', 'vimeo.com/showcase/NOME/video/ID', 'vimeo.com/video/ID' e 'vimeo.com/m/ID'
# links de coleções inteiras (showcase, álbuns, perfis) não batem com o padrão e seguem sem alteração
# '[0-9]' em vez de '\d': no Python, '\d' também aceita dígitos de outros alfabetos (ex: os arábicos '١٢٣')
# O código do vídeo não listado tem sempre 10 caracteres hexadecimais, a mesma regra usada pelo yt-dlp
# re.IGNORECASE ignora maiúsculas e minúsculas (ex: 'VIMEO.com' também é reconhecido)
PADRAO_LINK_VIMEO = re.compile(
    r'^https?://(?:www\.)?vimeo\.com/'
    r'(?:channels/[^/]+/|groups/[^/]+/videos/|(?:album|showcase)/[^/]+/video/|videos?/|m/)?'
    r'([0-9]+)(?:/([0-9a-f]{10}))?/?(?:[?#].*)?$',
    re.IGNORECASE
)

def converter_link_vimeo(url):
    
    # Devolve o link do player embutido, qualquer link que não seja de um vídeo do Vimeo volta igual
    encontrado = PADRAO_LINK_VIMEO.match(url.strip())
    
    if not encontrado:
        return url

    id_video, codigo_privado = encontrado.groups()
    link_player = f"https://player.vimeo.com/video/{id_video}"
    
    # Vídeos não listados precisam do código extra, que no player vai no parâmetro '?h='
    if codigo_privado:
        link_player += f"?h={codigo_privado}"
    return link_player

def preparar_motor():

    # Deixa o yt-dlp pronto antes do primeiro download: ele carrega milhares de regras de sites na primeira vez que é usado,
    # e isso atrasava o primeiro clique em "baixar". Roda em segundo plano, sem acessar a internet
    try:
        with yt_dlp.YoutubeDL({'quiet': True, 'no_warnings': True}):
            pass
        for extrator in yt_dlp.extractor.gen_extractor_classes():
            extrator.suitable("https://exemplo.invalid/")  # Link falso, só para cada site preparar a própria regra
    except Exception as erro_preparo:
        
        # Se falhar, nada se perde: o yt-dlp se prepara sozinho na hora do download, como sempre fez
        registrar_erro("preparar_motor", erro_preparo)
        
        # Se o motivo for um '.pyc' estragado (ex: por uma queda de energia), apaga todos: o Python cria de novo
        for pasta_pyc in glob.glob(os.path.join(glob.escape(path_yt_dlp), '**', '__pycache__'), recursive=True):
            shutil.rmtree(pasta_pyc, ignore_errors=True)

def espera_progressiva(n):

    # Tempo de espera antes de tentar de novo depois de um erro (backoff exponencial)
    # O yt-dlp chama esta função pelo nome do parâmetro (n=...), por isso ele precisa se chamar exatamente 'n'
    # 'n' começa em 0: espera 1, 2, 4 e no máximo 8 segundos
    # Assim as novas tentativas não saem todas de uma vez, dando tempo para a conexão ou o servidor se recuperarem
    return min(2 ** n, 8)

def criar_espera(hook_progresso):

    # Monta a função que o yt-dlp chama entre uma tentativa e outra
    # Se o yt-dlp fizesse a espera sozinho, os botões 'Pausar' e 'Cancelar' só funcionariam quando ela acabasse
    # Aqui a espera é feita aos poucos, chamando o "espião" do progresso, que a interrompe na hora se preciso
    def esperar(n):
        fim = time.time() + espera_progressiva(n)
        while time.time() < fim:
            hook_progresso({'status': 'tentando_de_novo'})
            time.sleep(0.25)
        return 0  # 0 = a espera já foi feita aqui, o yt-dlp não precisa esperar mais nada
    return esperar

def baixar_midia(url, tipo, formato, hook_progresso, nome_temporario, qualidade="melhor", baixar_playlist=False, falhas=None, pausar_antes=False, ressalvas=None):

    """
    Baixa a mídia na pasta temporária e devolve uma LISTA de tuplas (caminho_do_arquivo, titulo)
    -> Vídeo único: lista com 1 item
    -> Playlist (com o switch ligado): um item para cada vídeo baixado
    'falhas' é uma lista opcional onde anoto os erros dos vídeos da playlist que não puderam ser baixados
    'pausar_antes' faz uma pausa aleatória antes do download (usado nos links da fila depois do primeiro)
    'ressalvas' é uma lista opcional onde anoto os vídeos entregues em formato ou tamanho diferente do pedido
    """

    if falhas is None:
        falhas = []
    if ressalvas is None:
        ressalvas = []

    # Links comuns do Vimeo passam a usar o player embutido, que não exige login
    url = converter_link_vimeo(url)

    # O download acontece na pasta temporária do aplicativo, e não direto na pasta que o usuário escolheu
    # (no Flatpak o app só pode escrever nos locais liberados pelo portal)
    # O molde termina em '.%(ext)s' para o yt-dlp colocar sozinho a extensão correta, evitando nomes como 'audio.mp3.mp3'
    if baixar_playlist:
        # Cada playlist ganha uma subpasta própria, e cada arquivo leva o número na lista + o título
        # '%(playlist_index|)03d' escreve o número com 3 dígitos (001, 002...) para os arquivos ficarem em ordem,
        # e '%(playlist_index& - |)s' coloca o " - " depois dele; os dois ficam vazios se o link não for uma playlist
        pasta_playlist = os.path.join(temp_dir, nome_temporario)
        molde_saida = os.path.join(pasta_playlist, "%(playlist_index|)03d%(playlist_index& - |)s%(title).150B.%(ext)s")
    else:
        molde_saida = os.path.join(temp_dir, nome_temporario + ".%(ext)s")

    # Configurações base de Download (ydl_opts)
    ydl_opts = {
        'outtmpl': molde_saida,

        # Conecta a função da nossa barra de progresso no sistema do yt-dlp
        'progress_hooks': [hook_progresso],

        # Indica para o yt-dlp onde encontrar o executável do ffmpeg
        'ffmpeg_location': caminho_ffmpeg_dir,

        # Switch desligado: links com listas de reprodução baixam apenas o vídeo individual
        # Switch ligado: baixa a playlist inteira, pulando vídeos indisponíveis em vez de parar tudo
        'noplaylist': not baixar_playlist,
        'ignoreerrors': 'only_download' if baixar_playlist else False,

        # Mostra o progresso no console
        'quiet': False,
        'no_warnings': True,

        # Desativa códigos de cores (ANSI) para que o texto da barra de progresso fique limpo
        'color': 'no_color',

        # Otimização de rede por divisão de blocos e múltiplas conexões
        'concurrent_fragment_downloads': 5,  # Usa 5 conexões simultâneas para baixar os pedaços
        'http_chunk_size': 10485760,         # Divide em blocos de 10MB para download estável

        # Se a conexão cair no meio, tenta de novo até 10 vezes, continuando de onde parou
        # (sem isto, o yt-dlp desiste na primeira falha quando é usado dentro de outro programa)
        'retries': 10,
        'fragment_retries': 5,

        # Vídeo em pedaços: se um pedaço não vier de jeito nenhum, avisa o erro em vez de entregar o vídeo com um buraco
        'skip_unavailable_fragments': False,

        # Se der erro, espera cada vez mais antes de tentar de novo (ver espera_progressiva)
        # Vale para o download do arquivo, dos pedaços (fragmentos) e para a leitura da página do vídeo
        'retry_sleep_functions': {
            'http': criar_espera(hook_progresso),
            'fragment': criar_espera(hook_progresso),
            'extractor': criar_espera(hook_progresso),
        },
    }

    # Pede ao FFmpeg que informe o andamento da conversão, para a tela mostrar a porcentagem (veja em 'AcompanhaConversao')
    conversao = AcompanhaConversao(hook_progresso, nome_temporario)
    ydl_opts['postprocessor_args'] = {'ffmpeg': conversao.argumentos_ffmpeg()}
    ydl_opts['postprocessor_hooks'] = [conversao.avisar]

    # Avisa o yt-dlp exatamente onde está o Deno (sem ele, o yt-dlp procuraria só no PATH do sistema)
    if binario_deno:
        ydl_opts['js_runtimes'] = {'deno': {'path': binario_deno}}

    # Os scripts que o Deno executa vêm do pacote 'yt-dlp-ejs', levado junto com o Crimson
    # Quando o yt-dlp se atualiza sozinho, ele pode passar a exigir outra versão desses scripts, nesse caso,
    # esta opção deixa o yt-dlp baixar a versão certa do repositório oficial dele (o arquivo é conferido pelo hash
    # antes de ser usado e fica guardado no cache, então só é baixado uma vez por versão)
    ydl_opts['remote_components'] = ['ejs:github']

    # Intervalo entre downloads seguidos: espaça os pedidos para não sobrecarregar os servidores (veja 'PausaEntreVideos')
    # Fica de fora do download único e do primeiro link da fila, para não atrasar o uso normal
    if baixar_playlist:
        # Na playlist, os arquivos de cada vídeo começam pelo número dele na lista (ex: "007 - ")
        molde_existente = lambda info: os.path.join(glob.escape(pasta_playlist), f"{info.get('playlist_index') or 0:03d} - *")
        ydl_opts['match_filter'] = PausaEntreVideos(hook_progresso, molde_existente)
    elif pausar_antes:
        molde_existente = lambda info: glob.escape(os.path.join(temp_dir, nome_temporario)) + ".*"
        ydl_opts['match_filter'] = PausaEntreVideos(hook_progresso, molde_existente, pausar_primeiro=True)

    if baixar_playlist:
        # Guarda os erros dos vídeos pulados (ver RegistradorYtDlp)
        ydl_opts['logger'] = RegistradorYtDlp(falhas, hook_progresso)
        
        # Na playlist, o yt-dlp lê muitas páginas seguidas para descobrir os vídeos
        # aqui ele espera meio segundo entre essas leituras (a primeira não espera)
        ydl_opts['sleep_interval_requests'] = 0.5
    else:
        # O 'noplaylist' só vale para links que são vídeo E playlist ao mesmo tempo (ex: watch?v=...&list=...)
        # Num link que é só de playlist, o yt-dlp baixaria tudo; aqui limito ao primeiro vídeo
        ydl_opts['playlist_items'] = '1'
        
        # A lista vazia é só para o registrador ter onde anotar: aqui o erro já chega como exceção e é tratado na janela
        ydl_opts['logger'] = RegistradorYtDlp([], hook_progresso)

    # Se o usuário escolheu áudio, configuro para extrair o áudio
    if tipo == 'audio':
        ydl_opts['format'] = 'bestaudio/best'  # Pega a melhor qualidade de áudio
        etapa_final = ConverterAudioPP(formato, qualidade)

    # GIF: usa só um pedaço pequeno e sem som do vídeo, então baixa uma versão pequena e sem áudio
    elif formato == 'gif':
        ydl_opts['format'] = 'bestvideo/best'
        ydl_opts['format_sort'] = ['lang', 'res:360']
        etapa_final = CriarGifPP()

    # Se o usuário escolheu vídeo, configuro para baixar vídeo e áudio juntos
    else:
        # Dá preferência a imagem e som que cabem na embalagem escolhida
        # evitando que o FFmpeg precise re-renderizar o vídeo (poupando 100% de CPU)
        # O '/' separa as alternativas: se o site não tiver a primeira, o yt-dlp tenta a próxima
        qualquer = 'bestvideo+bestaudio/best'
        if formato == 'mp4' and qualidade == "melhor":
            ydl_opts['format'] = f'bestvideo[ext=mp4]+bestaudio[ext=m4a]/{qualquer}'
        elif formato == 'webm':
            imagem, som = '[vcodec~="^(vp|av0?1)"]', '[acodec~="^(opus|vorbis)"]'
            ydl_opts['format'] = f'bestvideo{imagem}+bestaudio{som}/best{imagem}{som}/{qualquer}'
        elif formato == 'mov':
            imagem, som = '[vcodec~="^(avc|h264)"]', '[acodec~="^(mp4a|aac|mp3)"]'
            ydl_opts['format'] = f'bestvideo{imagem}+bestaudio{som}/best{imagem}{som}/{qualquer}'
        else:
            ydl_opts['format'] = qualquer

        if qualidade != "melhor":
            # 'res:1080' escolhe o tamanho mais próximo abaixo de 1080 e, se não houver, o menor acima dele
            # (a medida é o lado menor da imagem, então vídeos em pé também funcionam)
            ydl_opts['format_sort'] = ['lang', f'res:{qualidade}']
            if formato == 'mp4':
                ydl_opts['format_sort'].append('ext:mp4:m4a')    # No mesmo tamanho, prefere o que já é mp4

        # O merge_output_format diz ao FFmpeg apenas para juntar o áudio e o vídeo (Muxing)
        # O webm só é usado se os dois couberem nele, senão junta em mp4. O mov sai do mp4, na etapa 'AjustarVideoPP'
        ydl_opts['merge_output_format'] = {'webm': 'webm/mp4', 'mov': 'mp4'}.get(formato, formato)
        etapa_final = AjustarVideoPP(formato, qualidade, ressalvas)

    # Avisa o yt-dlp da extensão final: assim, ao retomar uma playlist, ele reconhece os arquivos
    # que já foram convertidos e não baixa tudo de novo
    ydl_opts['final_ext'] = extensao_do_formato(formato)

    # Evita exibir a URL bruta no terminal para proteger tokens/links privado
    print(f"[*] Preparando para baixar mídia ({tipo} - {formato})...")

    # Ao continuar um vídeo em pedaços, apaga os pedaços que ficaram pela metade na pausa, para serem baixados de novo
    # (o yt-dlp não conseguia retomá-los e pulava esses trechos do vídeo). Os pedaços completos são mantidos
    pedacos = os.path.join(glob.escape(pasta_playlist), "*") if baixar_playlist else glob.escape(os.path.join(temp_dir, nome_temporario)) + "*"
    
    for pedaco in glob.glob(pedacos + "-Frag*.part"):
        os.remove(pedaco)

    # Inicializa o yt-dlp com as configurações preparadas e dispara o download
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.add_post_processor(etapa_final)    # Roda depois que o download (e a junção de imagem e som) termina
            info = ydl.extract_info(url, download=True)
    finally:
        conversao.encerrar()  # Também em caso de erro ou cancelamento no meio da conversão

    print("[*] Download concluído com sucesso")

    # Devolve os arquivos finais (já convertidos ou mesclados) que ficaram na pasta temporária
    if baixar_playlist:
        # Se algum vídeo falhou por falta de espaço, trato como disco cheio (o app pausa e avisa o usuário)
        for mensagem in falhas:
            if "No space left on device" in mensagem or "not enough space on the disk" in mensagem:
                raise OSError(errno.ENOSPC, mensagem)
        try:
            return arquivos_da_playlist(pasta_playlist)
        except FileNotFoundError:
            # Nenhum vídeo deu certo: mostra o primeiro erro do yt-dlp, que explica melhor o motivo
            if falhas:
                raise RuntimeError(falhas[0])
            raise

    # Link de playlist com o switch desligado: o yt-dlp devolve a playlist, então uso o primeiro vídeo dela
    if info and info.get('_type') == 'playlist' and info.get('entries'):
        info = next((item for item in info['entries'] if item), info)
    titulo = (info or {}).get('title') or nome_temporario
    return [(localizar_arquivo_final(info, nome_temporario), titulo)]