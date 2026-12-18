"""
JARVIS v2 - terminal + servidor web (interface.html na mesma pasta)
Feito para Windows.  Rodar:  python jarvis.py
Instalar:  pip install pyautogui psutil
"""
import ast
import ctypes
import datetime
import html as htmllib
import http.client
import io
import json
import operator
import os
import re
import socket
import subprocess
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote_plus

try:
    import pyautogui
    pyautogui.PAUSE = 0
except ImportError:
    pyautogui = None

try:
    import psutil
except ImportError:
    psutil = None

# Força IPv4: no Windows, tentar IPv6 primeiro pode atrasar cada chamada de internet em vários segundos
_getaddrinfo = socket.getaddrinfo


def _so_ipv4(*a, **k):
    r = _getaddrinfo(*a, **k)
    return [x for x in r if x[0] == socket.AF_INET] or r


socket.getaddrinfo = _so_ipv4

# ================= CONFIGURAÇÃO =================
TOKEN = "Ark7"
PORT = 5000

# Cérebro de IA (opcional). Sem nenhuma chave, só os comandos fixos funcionam.
# MAIS RÁPIDO E GRÁTIS: Groq. Crie a chave em https://console.groq.com/keys
# (ou, melhor, só digite no Jarvis:  chave gsk_...)
CHAVE_GROQ = os.environ.get("GROQ_API_KEY", "")
MODELO_GROQ = "openai/gpt-oss-20b"  # se sumir, o Jarvis acha outro sozinho

# VOZ: ElevenLabs. Crie a chave em https://elevenlabs.io (Developers > API Keys) e digite no Jarvis:
#   chave voz SUA_CHAVE        (sem chave, ele usa a voz do navegador)
CHAVE_ELEVEN = os.environ.get("ELEVENLABS_API_KEY", "")
VOZ_ID = "nPczCjzI2devNBz1zQrb"      # voz "Brian" (grave, estilo Jarvis). Troque pelo ID de outra voz se quiser
MODELO_VOZ = "eleven_flash_v2_5"      # rápido e fala português; se falhar, tenta eleven_multilingual_v2

# Também grátis, um pouco mais lento: Gemini. Crie em https://aistudio.google.com/apikey (ou use a
# variável de ambiente GEMINI_API_KEY).
CHAVE_GEMINI = os.environ.get("GEMINI_API_KEY", "")
MODELO_GEMINI = "gemini-3.8-flash"  # se der erro, o Jarvis procura outro modelo Flash sozinho

# Alternativa paga: chave da Anthropic (Claude). Só é usada se não houver chave do Gemini.
CHAVE_API = os.environ.get("ANTHROPIC_API_KEY", "")
MODELO_IA = "claude-sonnet-5-5"

TEM_IA = bool(CHAVE_GROQ or CHAVE_GEMINI or CHAVE_API)

PASTA = Path(__file__).resolve().parent
# Modo app do PC (Electron): os arquivos da interface e os dados (chaves, notas) ficam em pastas separadas
WEB = Path(os.environ.get("JARVIS_WEB") or PASTA)        # index.html, hud.css, *.js
DADOS = Path(os.environ.get("JARVIS_DADOS") or PASTA)    # chaves, notas, prints
DADOS.mkdir(parents=True, exist_ok=True)
EMBUTIDO = bool(os.environ.get("JARVIS_EMBUTIDO"))       # rodando dentro do app: sem terminal e sem abrir navegador
HOME = Path.home()

# Chave salva pelo comando "chave ..." (fica em chave.txt, na pasta do Jarvis)
CHAVE_ARQ = DADOS / "chave.txt"            # Gemini
CHAVE_ARQ_GROQ = DADOS / "chave_groq.txt"  # Groq
CHAVE_ARQ_ELEVEN = DADOS / "chave_eleven.txt"  # ElevenLabs
if CHAVE_ARQ.exists():
    CHAVE_GEMINI = CHAVE_ARQ.read_text(encoding="utf-8").strip() or CHAVE_GEMINI
if CHAVE_ARQ_ELEVEN.exists():
    CHAVE_ELEVEN = CHAVE_ARQ_ELEVEN.read_text(encoding="utf-8").strip() or CHAVE_ELEVEN
if CHAVE_ARQ_GROQ.exists():
    CHAVE_GROQ = CHAVE_ARQ_GROQ.read_text(encoding="utf-8").strip() or CHAVE_GROQ
CHAVE_ARQ_CLAUDE = DADOS / "chave_claude.txt"  # Claude (Anthropic)
VOZ_ARQ = DADOS / "voz_id.txt"                 # ID da voz da ElevenLabs
if CHAVE_ARQ_CLAUDE.exists():
    CHAVE_API = CHAVE_ARQ_CLAUDE.read_text(encoding="utf-8").strip() or CHAVE_API
if VOZ_ARQ.exists():
    VOZ_ID = VOZ_ARQ.read_text(encoding="utf-8").strip() or VOZ_ID
TEM_IA = bool(CHAVE_GROQ or CHAVE_GEMINI or CHAVE_API)

APPS = {
    "chrome": "chrome", "bloco de notas": "notepad", "calculadora": "calc",
    "explorador": "explorer", "paint": "mspaint", "cmd": "cmd", "spotify": "spotify",
    "word": "winword", "excel": "excel", "powerpoint": "powerpnt", "discord": "discord",
    "steam": "steam", "vscode": "code", "gerenciador de tarefas": "taskmgr",
    "configuracoes": "ms-settings:",
}
SITES = {
    "youtube": "https://www.youtube.com", "google": "https://www.google.com",
    "gmail": "https://mail.google.com", "whatsapp": "https://web.whatsapp.com",
    "github": "https://github.com", "netflix": "https://www.netflix.com",
    "instagram": "https://www.instagram.com", "chatgpt": "https://chatgpt.com",
    "claude": "https://claude.ai",
}
PASTAS = {
    "downloads": "Downloads", "documentos": "Documents", "desktop": "Desktop",
    "area de trabalho": "Desktop", "imagens": "Pictures", "fotos": "Pictures",
    "musicas": "Music", "videos": "Videos",
}
PROTEGIDOS = {"python", "pythonw", "explorer", "system", "winlogon", "csrss"}

AJUDA = """COMANDOS
Apps:     abrir <app/site> | fechar <app> | fechar janela | trocar janela | minimizar tudo
Mídia:    play/pausar | próxima | anterior | tocar <música> | volume 40 | volume subir/descer/mudo
Pesquisa: pesquisar <texto> | clima [cidade] | calcular 15% de 200 | calcular 12 x 8
Arquivos: buscar arquivo <nome> | abrir arquivo <nome> | abrir pasta downloads
Sistema:  status | processos | print | meu ip | hora | travar | suspender | desligar | reiniciar
Texto:    digitar <texto> (escreve na janela ativa do PC)
Notas:    anotar <texto> | notas
Avisos:   lembrar em 10 minutos de <algo> | timer 30 segundos
IA:       qualquer frase livre (precisa de chave) | chave <sua chave> | remover chave
Voz:      chave voz <chave ElevenLabs> | remover chave voz"""

# ================= UTILIDADES =================
def sem_acento(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def precisa(modulo, nome):
    if modulo is None:
        raise RuntimeError(f"Instale: pip install {nome}")


# ================= AÇÕES =================
def abrir(alvo):
    a = sem_acento(alvo).lower()
    if a in SITES:
        webbrowser.open(SITES[a])
        return f"Abrindo {a}."
    if a in APPS:
        subprocess.Popen(f'start "" {APPS[a]}', shell=True)
        return f"Abrindo {a}."
    if re.match(r"^[\w.-]+\.(com|com\.br|org|net|io|dev)(/.*)?$", a):
        webbrowser.open("https://" + a)
        return f"Abrindo {a}."
    subprocess.Popen(f'start "" {a}', shell=True)
    return f"Tentando abrir {a}."


def fechar(alvo):
    a = sem_acento(alvo).lower()
    exe = APPS.get(a, a).split(":")[0]
    exe = exe.replace(".exe", "")
    if exe in PROTEGIDOS:
        return "Esse processo é protegido."
    r = subprocess.run(f"taskkill /f /im {exe}.exe", shell=True, capture_output=True)
    return f"{a} fechado." if r.returncode == 0 else f"Não achei '{a}' aberto."


def tecla(*teclas):
    precisa(pyautogui, "pyautogui")
    pyautogui.hotkey(*teclas) if len(teclas) > 1 else pyautogui.press(teclas[0])


def midia(acao):
    mapa = {"play": "playpause", "proxima": "nexttrack", "anterior": "prevtrack"}
    tecla(mapa[acao])
    return {"play": "Play/pausa.", "proxima": "Próxima faixa.", "anterior": "Faixa anterior."}[acao]


def tocar(termo):
    webbrowser.open(f"https://www.youtube.com/results?search_query={quote_plus(termo)}")
    return f"Procurando '{termo}' no YouTube."


def volume_definir(n):
    precisa(pyautogui, "pyautogui")
    n = max(0, min(100, int(n)))
    pyautogui.press("volumedown", presses=50)
    pyautogui.press("volumeup", presses=n // 2)
    return f"Volume em {n}%."


def volume_acao(a):
    precisa(pyautogui, "pyautogui")
    a = sem_acento(a)
    if a == "mudo":
        pyautogui.press("volumemute")
        return "Mudo alternado."
    tecla_ = "volumeup" if a in ("subir", "aumentar") else "volumedown"
    pyautogui.press(tecla_, presses=5)
    return f"Volume: {a}."


def pesquisar(termo):
    webbrowser.open(f"https://www.google.com/search?q={quote_plus(termo)}")
    return f"Pesquisando: {termo}"


def clima(cidade=None):
    url = f"https://wttr.in/{quote_plus(cidade or '')}?format=%l:+%c+%t+(sensacao+%f),+umidade+%h&lang=pt"
    req = urllib.request.Request(url, headers={"User-Agent": "curl/8"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return r.read().decode("utf-8").strip()


OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
       ast.Div: operator.truediv, ast.Mod: operator.mod, ast.Pow: operator.pow,
       ast.USub: operator.neg}


def _avaliar(no):
    if isinstance(no, ast.Constant) and isinstance(no.value, (int, float)):
        return no.value
    if isinstance(no, ast.BinOp) and type(no.op) in OPS:
        d = _avaliar(no.right)
        if isinstance(no.op, ast.Pow) and abs(d) > 100:
            raise ValueError("expoente grande demais")
        return OPS[type(no.op)](_avaliar(no.left), d)
    if isinstance(no, ast.UnaryOp) and type(no.op) in OPS:
        return OPS[type(no.op)](_avaliar(no.operand))
    raise ValueError("expressão inválida")


class NaoEntendi(Exception):
    """A regra não serviu para esta frase: segue para as próximas regras ou para a IA."""


def calcular(expr):
    try:
        return _calcular(expr)
    except (SyntaxError, ValueError, KeyError, TypeError, ZeroDivisionError) as e:
        if isinstance(e, ZeroDivisionError):
            return "Divisão por zero."
        raise NaoEntendi()


def _calcular(expr):
    e = sem_acento(expr.lower())
    e = re.sub(r"(\d+(?:[.,]\d+)?)\s*%\s*de\s*(\d+(?:[.,]\d+)?)", r"(\1/100*\2)", e)
    for a, b in [("dividido por", "/"), ("dividido", "/"), ("vezes", "*"), ("mais", "+"),
                 ("menos", "-"), ("x", "*"), ("^", "**"), (",", ".")]:
        e = e.replace(a, b)
    r = _avaliar(ast.parse(e.strip(), mode="eval").body)
    return f"= {round(r, 6):g}"


def status():
    precisa(psutil, "psutil")
    cpu = psutil.cpu_percent(interval=0.6)
    mem = psutil.virtual_memory()
    disco = psutil.disk_usage(os.path.abspath(os.sep))
    linhas = [f"CPU: {cpu:.0f}%",
              f"RAM: {mem.percent:.0f}% ({mem.used / 2**30:.1f} de {mem.total / 2**30:.1f} GB)",
              f"Disco: {disco.percent:.0f}% usado ({disco.free / 2**30:.0f} GB livres)"]
    bat = psutil.sensors_battery()
    if bat:
        linhas.append(f"Bateria: {bat.percent:.0f}% ({'carregando' if bat.power_plugged else 'na bateria'})")
    return "\n".join(linhas)


def processos():
    precisa(psutil, "psutil")
    uso = {}
    for p in psutil.process_iter(["name", "memory_info"]):
        try:
            uso[p.info["name"]] = uso.get(p.info["name"], 0) + p.info["memory_info"].rss
        except Exception:
            pass
    top = sorted(uso.items(), key=lambda x: x[1], reverse=True)[:6]
    return "Mais pesados (RAM):\n" + "\n".join(f"{n}: {b / 2**20:.0f} MB" for n, b in top)


def tirar_print():
    precisa(pyautogui, "pyautogui")
    nome = DADOS / datetime.datetime.now().strftime("print_%Y%m%d_%H%M%S.png")
    pyautogui.screenshot(str(nome))
    return f"Print salvo: {nome.name}"


def digitar(texto):
    precisa(pyautogui, "pyautogui")
    subprocess.run(["powershell", "-NoProfile", "-Command", "Set-Clipboard", "-Value", texto],
                   capture_output=True)
    pyautogui.hotkey("ctrl", "v")
    return "Digitado na janela ativa."


def anotar(texto):
    with open(DADOS / "notas.txt", "a", encoding="utf-8") as f:
        f.write(f"[{datetime.datetime.now():%d/%m %H:%M}] {texto}\n")
    return "Anotado."


def ler_notas():
    arq = DADOS / "notas.txt"
    if not arq.exists():
        return "Nenhuma nota ainda."
    linhas = arq.read_text(encoding="utf-8").strip().splitlines()[-8:]
    return "\n".join(linhas)


def alerta(msg):
    try:
        import winsound
        winsound.Beep(1000, 500)
    except Exception:
        pass
    try:
        ctypes.windll.user32.MessageBoxW(0, msg, "Jarvis", 0x40 | 0x1000)
    except Exception:
        print("\n[Lembrete]", msg)


def lembrar(n, unidade, msg):
    seg = int(n) * {"s": 1, "m": 60, "h": 3600}[sem_acento(unidade)[0].lower()]
    msg = re.sub(r"^(?:de|para|que)\s+", "", (msg or "").strip()) or "Tempo esgotado!"
    threading.Timer(seg, alerta, args=(msg,)).start()
    return f"Combinado. Aviso em {n} {unidade}: {msg}"


def _raizes():
    base = [HOME / "Desktop", HOME / "Documents", HOME / "Downloads"]
    return [p for p in base if p.exists()]


def buscar_arquivos(nome, limite=5):
    alvo = sem_acento(nome).lower()
    achados = []
    for raiz in _raizes():
        for pasta, subs, arquivos in os.walk(raiz):
            subs[:] = [s for s in subs if not s.startswith(".") and s not in ("node_modules", "AppData")]
            if pasta[len(str(raiz)):].count(os.sep) > 4:
                subs.clear()
            for a in arquivos:
                if alvo in sem_acento(a).lower():
                    achados.append(Path(pasta) / a)
                    if len(achados) >= limite:
                        return achados
    return achados


def buscar_arquivo_cmd(nome):
    achados = buscar_arquivos(nome)
    if not achados:
        return f"Nenhum arquivo com '{nome}'."
    return "Encontrei:\n" + "\n".join(str(p) for p in achados)


def abrir_arquivo(nome):
    achados = buscar_arquivos(nome, 1)
    if not achados:
        return f"Nenhum arquivo com '{nome}'."
    os.startfile(achados[0])
    return f"Abrindo {achados[0].name}"


def abrir_pasta(nome):
    chave = sem_acento(nome).lower()
    if chave not in PASTAS:
        return "Pastas: " + ", ".join(PASTAS)
    os.startfile(HOME / PASTAS[chave])
    return f"Abrindo {chave}."


def limpar_temp():
    pasta = Path(os.environ.get("TEMP", ""))
    if not pasta.is_dir():
        return "Pasta TEMP não encontrada."
    livre = n = 0
    for f in pasta.rglob("*"):
        try:
            if f.is_file():
                tam = f.stat().st_size
                f.unlink()
                livre += tam
                n += 1
        except Exception:
            pass  # arquivo em uso: ignora
    return f"Limpeza concluída: {n} arquivos, {livre / 2**20:.0f} MB liberados."


def ip_local():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def energia(acao):
    cmds = {
        "travar": ("rundll32.exe user32.dll,LockWorkStation", "PC travado."),
        "suspender": ("rundll32.exe powrprof.dll,SetSuspendState 0,1,0", "Suspendendo."),
        "desligar": ("shutdown /s /t 15", "Desligando em 15s. Diga 'cancelar desligamento' para parar."),
        "reiniciar": ("shutdown /r /t 15", "Reiniciando em 15s. Diga 'cancelar desligamento' para parar."),
        "cancelar": ("shutdown /a", "Cancelado."),
    }
    subprocess.Popen(cmds[acao][0], shell=True)
    return cmds[acao][1]


def hora():
    d = datetime.datetime.now()
    dias = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]
    return f"{d:%H:%M}, {dias[d.weekday()]}-feira, {d:%d/%m/%Y}." if d.weekday() < 5 else f"{d:%H:%M}, {dias[d.weekday()]}, {d:%d/%m/%Y}."


def _erro_http(e):
    try:
        motivo = json.load(e).get("error", {}).get("message", "")
    except Exception:
        motivo = ""
    return f"({e.code}): {motivo or e.reason}"


def definir_chave(chave):
    global CHAVE_GEMINI, CHAVE_GROQ, TEM_IA
    chave = chave.strip().strip("\"'")
    groq = chave.startswith("gsk_")
    antiga = CHAVE_GROQ if groq else CHAVE_GEMINI
    if groq:
        CHAVE_GROQ = chave
    else:
        CHAVE_GEMINI = chave

    def restaurar():
        global CHAVE_GROQ, CHAVE_GEMINI
        if groq:
            CHAVE_GROQ = antiga
        else:
            CHAVE_GEMINI = antiga

    try:
        (_groq if groq else _gemini)('Responda apenas com o JSON {"ok": true}', "teste")
    except urllib.error.HTTPError as e:
        restaurar()
        return "Chave recusada " + _erro_http(e)
    except Exception as e:
        restaurar()
        return f"Não consegui testar a chave: {type(e).__name__}: {e}"
    (CHAVE_ARQ_GROQ if groq else CHAVE_ARQ).write_text(chave, encoding="utf-8")
    TEM_IA = True
    return f"Chave {'Groq' if groq else 'Gemini'} testada e salva. IA ativada!"


def remover_chave():
    global CHAVE_GEMINI, CHAVE_GROQ, TEM_IA
    CHAVE_GEMINI = CHAVE_GROQ = ""
    TEM_IA = bool(CHAVE_API)
    for arq in (CHAVE_ARQ, CHAVE_ARQ_GROQ):
        if arq.exists():
            arq.unlink()
    return "Chaves removidas. IA desligada."


def _msg_eleven(e):
    try:
        d = json.load(e).get("detail", "")
        return d.get("message", str(d)) if isinstance(d, dict) else str(d)
    except Exception:
        return str(e.reason)


def _eleven_tts(texto):
    """Gera o áudio (mp3) da fala com a ElevenLabs."""
    global MODELO_VOZ
    ultimo = None
    for modelo in dict.fromkeys((MODELO_VOZ, "eleven_multilingual_v2")):
        try:
            audio = _requisitar(
                "POST", f"https://api.elevenlabs.io/v1/text-to-speech/{VOZ_ID}?output_format=mp3_44100_64",
                json.dumps({"text": texto[:400], "model_id": modelo}).encode(),
                {"xi-api-key": CHAVE_ELEVEN, "content-type": "application/json",
                 "accept": "audio/mpeg", "User-Agent": "Jarvis/1.0"}, 20)
            MODELO_VOZ = modelo
            return audio
        except urllib.error.HTTPError as e:
            ultimo = RuntimeError(f"({e.code}) {_msg_eleven(e)}")
            if e.code not in (400, 404, 422):  # chave/limite: trocar de modelo não ajuda
                raise ultimo
    raise ultimo


def definir_chave_voz(chave):
    global CHAVE_ELEVEN
    antiga, CHAVE_ELEVEN = CHAVE_ELEVEN, chave.strip().strip("\"'")
    try:
        _eleven_tts("Pronto.")
    except Exception as e:
        CHAVE_ELEVEN = antiga
        return f"Chave de voz recusada {e}"
    CHAVE_ARQ_ELEVEN.write_text(CHAVE_ELEVEN, encoding="utf-8")
    return "Voz da ElevenLabs ativada! Agora é assim que eu falo."


def remover_chave_voz():
    global CHAVE_ELEVEN
    CHAVE_ELEVEN = ""
    if CHAVE_ARQ_ELEVEN.exists():
        CHAVE_ARQ_ELEVEN.unlink()
    return "Chave de voz removida. Voltei para a voz do navegador."


def definir_chave_claude(chave):
    global CHAVE_API, TEM_IA
    antiga, CHAVE_API = CHAVE_API, chave.strip().strip("\"'")
    try:
        _claude('Responda apenas com o JSON {"ok": true}', "teste")
    except urllib.error.HTTPError as e:
        CHAVE_API = antiga
        return "Chave recusada " + _erro_http(e)
    except Exception as e:
        CHAVE_API = antiga
        return f"Não consegui testar a chave: {type(e).__name__}: {e}"
    CHAVE_ARQ_CLAUDE.write_text(CHAVE_API, encoding="utf-8")
    TEM_IA = True
    return "Chave Claude testada e salva."


# ================= REGRAS (frase -> ação) =================
V_ABRIR = r"(?:abrir|abre|abra)"
REGRAS = [
    (r"^(?:ajuda|help|comandos)$", lambda: AJUDA),
    (r"^(?:remover|apagar|tirar)\s+chave\s+voz$", remover_chave_voz),
    (r"^chave\s+voz\s+(\S+)$", definir_chave_voz),
    (r"^(?:remover|apagar|tirar)\s+chave$", remover_chave),
    (r"^(?:chave|api|definir chave|colar chave)\s+(\S+)$", definir_chave),
    (rf"^{V_ABRIR}\s+pasta\s+(.+)$", abrir_pasta),
    (rf"^{V_ABRIR}\s+arquivo\s+(.+)$", abrir_arquivo),
    (r"^(?:buscar|procurar|achar|encontrar)\s+arquivo\s+(.+)$", buscar_arquivo_cmd),
    (rf"^{V_ABRIR}\s+(.+)$", abrir),
    (r"^(?:fechar|fecha|feche)\s+janela$", lambda: (tecla("alt", "f4"), "Janela fechada.")[1]),
    (r"^(?:fechar|fecha|feche)\s+(.+)$", fechar),
    (r"^(?:trocar|mudar)\s+(?:de\s+)?janela$", lambda: (tecla("alt", "tab"), "Janela trocada.")[1]),
    (r"^(?:minimizar tudo|mostrar desktop|mostrar area de trabalho)$",
     lambda: (tecla("win", "d"), "Desktop.")[1]),
    (r"^(?:play|pausar|pausa|continuar|pause|despausar)$", lambda: midia("play")),
    (r"^(?:proxima|proxima musica|proxima faixa|pular)$", lambda: midia("proxima")),
    (r"^(?:anterior|musica anterior|faixa anterior|voltar musica)$", lambda: midia("anterior")),
    (r"^(?:tocar|toca|coloca|colocar)\s+(.+)$", tocar),
    (r"^volume\s+(\d{1,3})\s*%?$", volume_definir),
    (r"^volume\s+(subir|aumentar|descer|diminuir|mudo)$", volume_acao),
    (r"^(?:pesquisar|pesquisa|googlar|buscar)\s+(.+)$", pesquisar),
    (r"^(?:clima|tempo|previsao)(?:\s+(?:em|de|para)\s+(.+))?$", clima),
    (r"^(?:calcular|calcula|quanto e|conta)\s+(.+)$", calcular),
    (r"^(?:status|sistema|como esta o pc)$", status),
    (r"^(?:limpar|otimizar)\s+(?:temporarios|temp|lixo|pc)$", limpar_temp),
    (r"^(?:processos|o que esta pesado)$", processos),
    (r"^(?:print|screenshot|captura de tela)$", tirar_print),
    (r"^(?:meu ip|ip)$", lambda: f"IP do PC: {ip_local()}"),
    (r"^(?:hora|data|que horas sao|que dia e hoje)$", hora),
    (r"^(?:digitar|digita|escrever|escreve)\s+(.+)$", digitar),
    (r"^(?:anotar|anota|nota)\s+(.+)$", anotar),
    (r"^(?:notas|ler notas|minhas notas)$", ler_notas),
    (r"^(?:me\s+)?(?:lembrar|lembra|lembre|timer|alarme|avisar|avisa)\s+(?:em\s+|de\s+)?"
     r"(\d+)\s*(segundos?|seg|minutos?|min|horas?|h)\b\s*(.*)$", lembrar),
    (r"^(?:travar|bloquear)(?:\s+pc)?$", lambda: energia("travar")),
    (r"^suspender$", lambda: energia("suspender")),
    (r"^desligar$", lambda: "Tem certeza? Diga: desligar confirmar"),
    (r"^desligar confirmar$", lambda: energia("desligar")),
    (r"^reiniciar$", lambda: "Tem certeza? Diga: reiniciar confirmar"),
    (r"^reiniciar confirmar$", lambda: energia("reiniciar")),
    (r"^cancelar desligamento$", lambda: energia("cancelar")),
]

PERIGOSOS = ("desligar", "reiniciar", "suspender")


def executar(texto: str, ia: bool = True) -> str:
    orig = texto.strip()
    if not orig:
        return ""
    t = sem_acento(orig).lower()
    for padrao, fn in REGRAS:
        m = re.match(padrao, t)
        if not m:
            continue
        args = []
        for i in range(1, m.re.groups + 1):
            if m.group(i) is None:
                args.append(None)
            elif len(t) == len(orig):
                args.append(orig[m.start(i):m.end(i)].strip())
            else:
                args.append(m.group(i).strip())
        try:
            return fn(*args)
        except NaoEntendi:
            continue
        except Exception as e:
            return f"Erro: {e}"
    if ia and TEM_IA:
        try:
            return cerebro(orig)
        except urllib.error.HTTPError as e:
            try:
                motivo = json.load(e).get("error", {}).get("message", "")
            except Exception:
                motivo = ""
            return f"Erro da API ({e.code}): {motivo or e.reason}"
        except Exception as e:
            return f"O cérebro de IA falhou: {type(e).__name__}: {e}"
    if ia and not TEM_IA:
        return ("Não entendi. Diga 'ajuda' para ver os comandos.\n"
                "Dica: ative a IA grátis (Groq, mais rápido): chave gsk_SUA_CHAVE")
    return "Não entendi. Diga 'ajuda' para ver os comandos."


# ================= CÉREBRO DE IA (opcional) =================
_CONEXOES, _TRAVA = {}, threading.Lock()


def _requisitar(metodo, url, corpo, headers, timeout):
    """HTTPS com conexão reaproveitada (keep-alive): evita refazer DNS + TLS a cada chamada à IA/voz."""
    u = urllib.parse.urlsplit(url)
    caminho = u.path + ("?" + u.query if u.query else "")
    for tentativa in (0, 1):
        with _TRAVA:
            c = _CONEXOES.pop(u.netloc, None)
        if c is None:
            c = http.client.HTTPSConnection(u.netloc, timeout=timeout)
        try:
            if c.sock:
                c.sock.settimeout(timeout)
            c.request(metodo, caminho, body=corpo, headers=headers)
            r = c.getresponse()
            dados = r.read()
        except (http.client.HTTPException, OSError):
            c.close()
            if tentativa:
                raise
            continue  # conexão velha: tenta de novo com uma nova
        if r.will_close:
            c.close()
        else:
            with _TRAVA:
                _CONEXOES[u.netloc] = c
        if r.status >= 400:
            raise urllib.error.HTTPError(url, r.status, r.reason, r.msg, io.BytesIO(dados))
        return dados


def _post_json(url, corpo, headers, timeout=20):
    return json.loads(_requisitar("POST", url, json.dumps(corpo).encode(), headers, timeout))


def _get_json(url, cab, timeout=15):
    return json.loads(_requisitar("GET", url, None, cab, timeout))


def _achar_modelo_flash(base):
    req = urllib.request.Request(base, headers={"x-goog-api-key": CHAVE_GEMINI})
    with urllib.request.urlopen(req, timeout=15) as r:
        modelos = json.load(r).get("models", [])
    ruins = ("lite", "image", "tts", "live", "audio", "embedding", "vision", "robotics")
    flash = [m["name"].split("/")[-1] for m in modelos
             if "flash" in m["name"] and not any(x in m["name"] for x in ruins)
             and "generateContent" in m.get("supportedGenerationMethods", [])]
    if not flash:
        raise RuntimeError("nenhum modelo Flash disponível na sua chave")
    return sorted(flash)[-1]


def _gemini(sistema, texto):
    global MODELO_GEMINI
    base = "https://generativelanguage.googleapis.com/v1beta/models"
    cab = {"x-goog-api-key": CHAVE_GEMINI, "content-type": "application/json"}
    corpo = {
        "systemInstruction": {"parts": [{"text": sistema}]},
        "contents": [{"role": "user", "parts": [{"text": texto}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "maxOutputTokens": 600,
            "thinkingConfig": {"thinkingBudget": 0},  # sem "pensar" = bem mais rápido
        },
    }

    def chamar():
        try:
            return _post_json(f"{base}/{MODELO_GEMINI}:generateContent", corpo, cab)
        except urllib.error.HTTPError as e:
            if e.code == 400 and "thinkingConfig" in corpo["generationConfig"]:
                # este modelo não aceita desligar o pensamento: tenta sem
                corpo["generationConfig"].pop("thinkingConfig")
                return _post_json(f"{base}/{MODELO_GEMINI}:generateContent", corpo, cab)
            raise

    try:
        resp = chamar()
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
        MODELO_GEMINI = _achar_modelo_flash(base)  # modelo antigo sumiu
        resp = chamar()
    return "".join(p.get("text", "") for p in resp["candidates"][0]["content"]["parts"])


_GROQ_EVITAR = ("whisper", "orpheus", "guard", "tts", "compound", "embed", "playai")
_GROQ_PREFERIDOS = ("openai/gpt-oss-20b", "llama-3.1-8b-instant", "openai/gpt-oss-120b",
                    "llama-3.3-70b-versatile", "qwen/qwen3.8-27b")


def _modelo_groq(base, cab):
    """Pergunta ao Groq quais modelos existem e escolhe o melhor para conversa."""
    ids = [m["id"] for m in _get_json(f"{base}/models", cab).get("data", []) if m.get("active", True)]
    for p in _GROQ_PREFERIDOS:
        if p in ids:
            return p
    uteis = sorted(i for i in ids if not any(x in i for x in _GROQ_EVITAR))
    if not uteis:
        raise RuntimeError("sua chave não tem nenhum modelo de chat disponível")
    return uteis[0]


def _groq(sistema, texto):
    global MODELO_GROQ
    base = "https://api.groq.com/openai/v1"
    cab = {"Authorization": f"Bearer {CHAVE_GROQ}", "content-type": "application/json",
           "User-Agent": "Jarvis/1.0"}
    extra = {"reasoning_effort": "low", "response_format": {"type": "json_object"}}
    trocou = False
    for _ in range(4):
        corpo = {"model": MODELO_GROQ, "temperature": 0.2, "max_tokens": 1500,
                 "messages": [{"role": "system", "content": sistema},
                              {"role": "user", "content": texto}], **extra}
        try:
            resp = _post_json(f"{base}/chat/completions", corpo, cab, timeout=20)
            return resp["choices"][0]["message"]["content"] or "{}"
        except urllib.error.HTTPError as e:
            raw = e.read()
            e.fp = io.BytesIO(raw)  # permite ler a mensagem de erro de novo mais adiante
            msg = raw.decode("utf-8", "ignore").lower()
            sumiu = "model" in msg and any(k in msg for k in ("not exist", "decommission", "not found", "no access"))
            if e.code in (400, 404) and sumiu and not trocou:
                MODELO_GROQ = _modelo_groq(base, cab)  # modelo antigo saiu do ar
                trocou = True
                continue
            if e.code == 400 and extra:  # modelo não aceita algum parâmetro opcional
                extra.pop("reasoning_effort" if "reasoning_effort" in extra else "response_format")
                continue
            raise
    raise RuntimeError("o Groq não respondeu")


def _claude(sistema, texto):
    resp = _post_json(
        "https://api.anthropic.com/v1/messages",
        {"model": MODELO_IA, "max_tokens": 500, "system": sistema,
         "messages": [{"role": "user", "content": texto}]},
        {"x-api-key": CHAVE_API, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    return "".join(b.get("text", "") for b in resp["content"])


def _ia_bruto(sistema, texto):
    if CHAVE_GROQ:
        return _groq(sistema, texto)
    if CHAVE_GEMINI:
        return _gemini(sistema, texto)
    return _claude(sistema, texto)


def _json(bruto):
    return json.loads(bruto[bruto.find("{"): bruto.rfind("}") + 1])


# ---------- Busca na web (para fatos atuais) ----------
def _groq_chat(modelo, sistema, texto):
    cab = {"Authorization": f"Bearer {CHAVE_GROQ}", "content-type": "application/json",
           "User-Agent": "Jarvis/1.0"}
    resp = _post_json("https://api.groq.com/openai/v1/chat/completions", {
        "model": modelo, "temperature": 0.2, "max_tokens": 800,
        "messages": [{"role": "system", "content": sistema}, {"role": "user", "content": texto}],
    }, cab, timeout=40)
    return resp["choices"][0]["message"]["content"].strip()


def _gemini_busca(sistema, texto):
    cab = {"x-goog-api-key": CHAVE_GEMINI, "content-type": "application/json"}
    resp = _post_json(
        f"https://generativelanguage.googleapis.com/v1beta/models/{MODELO_GEMINI}:generateContent",
        {"systemInstruction": {"parts": [{"text": sistema}]},
         "contents": [{"role": "user", "parts": [{"text": texto}]}],
         "tools": [{"google_search": {}}]}, cab, timeout=40)
    return "".join(p.get("text", "") for p in resp["candidates"][0]["content"]["parts"]).strip()


def _busca_ddg(pergunta, hoje):
    pagina = _requisitar("GET", "https://html.duckduckgo.com/html/?q=" + quote_plus(pergunta), None,
                         {"User-Agent": "Mozilla/5.0"}, 6).decode("utf-8", "ignore")
    limpa = lambda s: htmllib.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s))).strip()
    titulos = [limpa(x) for x in re.findall(r'class="result__a"[^>]*>(.*?)</a>', pagina, re.S)]
    trechos = [limpa(x) for x in re.findall(r'class="result__snippet"[^>]*>(.*?)</a>', pagina, re.S)]
    res = [f"- {t}: {s}" for t, s in zip(titulos, trechos)][:6]
    if not res:
        raise RuntimeError("a busca na web não retornou resultados")
    sis = (f'Hoje é {hoje}. Responda em JSON puro {{"fala": "..."}}, em português, curto e direto '
           "(máximo 3 frases), usando APENAS os resultados de busca abaixo.\n" + "\n".join(res))
    return _json(_ia_bruto(sis, pergunta)).get("fala", "")


def buscar_web(pergunta):
    hoje = datetime.date.today().strftime("%d/%m/%Y")
    try:  # 1º: DuckDuckGo + IA resumindo (~2 s)
        r = _busca_ddg(pergunta, hoje)
        if r.strip():
            return r
    except Exception as e:
        print(f"[busca rápida falhou: {type(e).__name__}] tentando a IA com busca embutida (mais lenta)")
    sis = (f"Hoje é {hoje}. Responda em português, curto e direto (no máximo 3 frases), "
           "usando busca na web para dados atuais. Cite o ano ou a data do fato quando souber.")
    if CHAVE_GROQ:  # 2º: modelos do Groq com busca embutida (5-15 s)
        for modelo in ("groq/compound-mini", "groq/compound"):
            try:
                return _groq_chat(modelo, sis, pergunta)
            except Exception:
                pass
    if CHAVE_GEMINI:  # 3º: Gemini com Google Search
        return _gemini_busca(sis, pergunta)
    raise RuntimeError("não consegui pesquisar na web agora")


RECUSAS = ("nao sei", "nao tenho acesso", "nao consigo saber", "nao tenho informac", "nao tenho dados",
           "tempo real", "meu conhecimento", "nao posso saber", "nao tenho como")


def cerebro(texto: str) -> str:
    hoje = datetime.date.today().strftime("%d/%m/%Y")
    sistema = (
        f"Você é o Jarvis, assistente de um PC Windows. Hoje é {hoje}. "
        'Responda SEMPRE e APENAS com JSON puro, sem markdown: {"comandos": [], "fala": "", "buscar": ""}. '
        "'comandos': lista (pode ser vazia) de comandos EXATOS da lista abaixo, executados em ordem. "
        "'fala': frase curta em português para o usuário. "
        "'buscar': se a pergunta depender de fatos atuais ou recentes (esportes, resultados, campeões, "
        "notícias, preços, cotações, quem ocupa um cargo hoje, lançamentos), escreva aqui a pergunta "
        "reescrita para busca na web e deixe 'fala' vazia. NUNCA diga que não sabe nem que não tem acesso "
        "à internet: use 'buscar'. Conhecimento estável (ciência, história antiga, definições) responda "
        "direto em 'fala'. Nunca invente comandos fora da lista.\n\n" + AJUDA
    )
    t0 = time.time()
    dados = _json(_ia_bruto(sistema, texto))
    print(f"[IA respondeu em {time.time() - t0:.1f}s]")

    fala = (dados.get("fala") or "").strip()
    cmds = dados.get("comandos") or []
    pergunta = (dados.get("buscar") or "").strip()
    if not pergunta and not cmds and any(k in sem_acento(fala).lower() for k in RECUSAS):
        pergunta = texto  # a IA se recusou: tenta pesquisar na web
    if pergunta:
        t0 = time.time()
        fala = buscar_web(pergunta)
        print(f"[busca na web em {time.time() - t0:.1f}s]")

    partes = [fala]
    for cmd in cmds:
        if sem_acento(cmd).lower().startswith(PERIGOSOS):
            partes.append(f"(ignorei '{cmd}' por segurança: peça direto)")
            continue
        r = executar(cmd, ia=False)
        if r:
            partes.append(r)
    return "\n".join(p for p in partes if p)


# ================= API PARA A INTERFACE =================
def api_status():
    precisa(psutil, "psutil")
    uso = {}
    for p in psutil.process_iter(["name", "memory_info"]):
        try:
            uso[p.info["name"]] = uso.get(p.info["name"], 0) + p.info["memory_info"].rss
        except Exception:
            pass
    top = sorted(uso.items(), key=lambda x: x[1], reverse=True)[:5]
    return {"cpu": psutil.cpu_percent(interval=0.3), "ram": psutil.virtual_memory().percent,
            "disco": psutil.disk_usage(os.path.abspath(os.sep)).percent,
            "procs": [{"n": n, "mb": round(b / 2**20)} for n, b in top]}


def api_clima():
    req = urllib.request.Request("https://wttr.in/?format=j1&lang=pt", headers={"User-Agent": "curl/8"})
    with urllib.request.urlopen(req, timeout=10) as r:
        d = json.load(r)
    cur = d["current_condition"][0]
    desc = (cur.get("lang_pt") or cur["weatherDesc"])[0]["value"]
    agora = datetime.datetime.now().hour
    prox = []
    for i, dia in enumerate(d["weather"][:2]):
        for x in dia["hourly"]:
            hh = int(x["time"]) // 100
            if i or hh >= agora:
                prox.append({"h": f"{hh:02d}h", "t": x["tempC"]})
    return {"temp": cur["temp_C"], "desc": desc, "horas": prox[:6]}


def api_noticias():
    import xml.etree.ElementTree as ET
    req = urllib.request.Request("https://news.google.com/rss?hl=pt-BR&gl=BR&ceid=BR:pt-419",
                                 headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=10) as r:
        raiz = ET.fromstring(r.read())
    out = []
    for it in raiz.iter("item"):
        t, fonte = it.findtext("title") or "", it.findtext("source") or ""
        if fonte and t.endswith(" - " + fonte):
            t = t[: -len(fonte) - 3]
        out.append({"t": t, "s": fonte})
        if len(out) >= 4:
            break
    return out


def api_notas():
    arq = DADOS / "notas.txt"
    if not arq.exists():
        return []
    return [{"t": ln} for ln in arq.read_text(encoding="utf-8").strip().splitlines()[-12:]]


def _mascara(k):
    return "" if not k else (k[:4] + "…" + k[-4:] if len(k) > 12 else "••••")


def api_chaves():
    """Estado das chaves para a tela de Configurações (nunca devolve a chave inteira)."""
    nome = "Groq" if CHAVE_GROQ else "Gemini" if CHAVE_GEMINI else "Claude" if CHAVE_API else None
    return {"groq": _mascara(CHAVE_GROQ), "gemini": _mascara(CHAVE_GEMINI), "claude": _mascara(CHAVE_API),
            "eleven": _mascara(CHAVE_ELEVEN), "voz_id": VOZ_ID, "ia_ativa": nome,
            "modelo": {"Groq": MODELO_GROQ, "Gemini": MODELO_GEMINI, "Claude": MODELO_IA}.get(nome, "")}


def salvar_chave(servico, valor):
    """Salva (testando) ou remove (valor vazio) a chave de um serviço."""
    global CHAVE_GROQ, CHAVE_GEMINI, CHAVE_API, CHAVE_ELEVEN, VOZ_ID, TEM_IA
    valor = (valor or "").strip().strip("\"'")
    arqs = {"groq": CHAVE_ARQ_GROQ, "gemini": CHAVE_ARQ, "claude": CHAVE_ARQ_CLAUDE, "eleven": CHAVE_ARQ_ELEVEN}
    if servico == "voz_id":
        if not valor:
            return {"ok": False, "msg": "Digite o ID da voz."}
        antigo, VOZ_ID = VOZ_ID, valor
        if CHAVE_ELEVEN:
            try:
                _eleven_tts("Pronto.")
            except Exception as e:
                VOZ_ID = antigo
                return {"ok": False, "msg": f"Voz recusada {e}"}
        VOZ_ARQ.write_text(valor, encoding="utf-8")
        return {"ok": True, "msg": "Voz trocada."}
    if servico not in arqs:
        return {"ok": False, "msg": "Serviço desconhecido."}
    if not valor:
        if servico == "groq":
            CHAVE_GROQ = ""
        elif servico == "gemini":
            CHAVE_GEMINI = ""
        elif servico == "claude":
            CHAVE_API = ""
        else:
            CHAVE_ELEVEN = ""
        if arqs[servico].exists():
            arqs[servico].unlink()
        TEM_IA = bool(CHAVE_GROQ or CHAVE_GEMINI or CHAVE_API)
        return {"ok": True, "msg": "Chave removida."}
    if servico == "groq" and not valor.startswith("gsk_"):
        return {"ok": False, "msg": "A chave do Groq começa com gsk_"}
    if servico == "gemini" and valor.startswith("gsk_"):
        return {"ok": False, "msg": "Essa chave é do Groq, não do Gemini."}
    msg = {"groq": definir_chave, "gemini": definir_chave,
           "claude": definir_chave_claude, "eleven": definir_chave_voz}[servico](valor)
    return {"ok": "recusada" not in msg and "Não consegui" not in msg, "msg": msg}


API = {"chaves": api_chaves, "status": api_status, "clima": api_clima, "noticias": api_noticias, "notas": api_notas}
TIPOS = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".js": "text/javascript; charset=utf-8"}


# ================= SERVIDOR WEB =================
class Handler(BaseHTTPRequestHandler):
    def _enviar(self, codigo, corpo, tipo):
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(corpo)

    def _json(self, dados, codigo=200):
        self._enviar(codigo, json.dumps(dados, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def do_GET(self):
        caminho = self.path.split("?")[0]
        if caminho.startswith("/api/"):
            if self.headers.get("X-Token", "").strip() != TOKEN:
                return self._json({"erro": "senha"}, 401)
            rota = API.get(caminho[5:])
            if not rota:
                return self._json({"erro": "rota"}, 404)
            try:
                return self._json(rota())
            except Exception as e:
                return self._json({"erro": f"{type(e).__name__}: {e}"}, 500)
        nome = "index.html" if caminho in ("/", "") else caminho.lstrip("/")
        arq = (WEB / nome).resolve()
        if arq.suffix.lower() not in TIPOS or WEB.resolve() not in arq.parents or not arq.is_file():
            arq = WEB / "interface.html"  # interface antiga como reserva
            if nome != "index.html" or not arq.is_file():
                return self._enviar(404, b"nao encontrado", "text/plain")
        self._enviar(200, arq.read_bytes(), TIPOS[arq.suffix.lower()])

    def do_POST(self):
        if self.path not in ("/comando", "/voz", "/api/chave"):
            self.send_response(404)
            self.end_headers()
            return
        try:
            tamanho = int(self.headers.get("Content-Length", 0))
            dados = json.loads(self.rfile.read(tamanho))
        except Exception:
            self.send_response(400)
            self.end_headers()
            return
        if str(dados.get("token", "")).strip() != TOKEN:
            self.send_response(401)
            self.end_headers()
            return
        if self.path == "/api/chave":
            return self._json(salvar_chave(str(dados.get("servico", "")), str(dados.get("valor", ""))))
        if self.path == "/voz":
            if not CHAVE_ELEVEN:
                return self._json({"erro": "sem chave de voz"}, 501)
            try:
                return self._enviar(200, _eleven_tts(str(dados.get("texto", ""))), "audio/mpeg")
            except Exception as e:
                print(f"[ElevenLabs] {e}")
                return self._json({"erro": str(e)}, 502)
        t0 = time.time()
        resposta = executar(dados.get("texto", ""))
        print(f"[celular/web] {dados.get('texto', '')!r} -> {time.time() - t0:.2f}s")
        corpo = json.dumps({"resposta": resposta}, ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.end_headers()
        self.wfile.write(corpo)

    def log_message(self, *args):
        pass


def iniciar_servidor():
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()


# ================= TERMINAL =================
def main():
    threading.Thread(target=iniciar_servidor, daemon=True).start()
    print("=== JARVIS ONLINE ===")
    print(f"Interface no PC:      http://localhost:{PORT}")
    print(f"Interface no celular: http://{ip_local()}:{PORT}  (mesmo Wi-Fi)")
    nome_ia = "Groq" if CHAVE_GROQ else "Gemini" if CHAVE_GEMINI else "Claude" if CHAVE_API else None
    print("Cérebro de IA:", f"ATIVO ({nome_ia})" if nome_ia else "desligado (sem chave)")
    print("Diga 'ajuda' para ver os comandos.\n")
    if EMBUTIDO:  # dentro do app do PC: só o servidor, sem terminal nem navegador
        threading.Event().wait()
        return
    webbrowser.open(f"http://localhost:{PORT}")

    while True:
        try:
            texto = input("Você > ")
        except (EOFError, KeyboardInterrupt):
            break
        if texto.strip().lower() in ("sair", "exit"):
            break
        resposta = executar(texto)
        if resposta:
            print(f"Jarvis > {resposta}\n")
    print("Até mais.")


if __name__ == "__main__":
    main()
