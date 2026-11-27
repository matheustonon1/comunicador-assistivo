"""
voz.py

Le as frases em voz alta, sem internet, em uma thread separada para a tela
nao travar enquanto o computador fala.

Formas de falar, na ordem em que sao tentadas:
  1. "sapi"       - Windows: voz do proprio sistema (SAPI), chamada direto
                    pelo Python. E a mais rapida.
  2. "pyttsx3"    - qualquer sistema: biblioteca pyttsx3, rodando em um
                    processo novo para cada frase.
  3. "powershell" - Windows: voz do sistema pelo PowerShell.

Por que nao usar um unico motor do pyttsx3? Reaproveitar o mesmo motor
dentro de uma thread faz o pyttsx3 falar so a primeira frase no Windows.
Com SAPI direto, ou um processo novo por frase, esse problema nao acontece.
"""

import importlib.util
import queue
import subprocess
import sys
import threading

SEM_JANELA = 0x08000000 if sys.platform == "win32" else 0   # sem janela preta

# Velocidade da fala em cada forma de falar
VELOCIDADES = {
    #          SAPI e PowerShell (-10 a 10), pyttsx3 (palavras por minuto)
    "lenta": (-3, 120),
    "normal": (0, 160),
    "rapida": (3, 210),
}

# Programa curto que fala UMA frase com o pyttsx3 e termina.
# Argumentos: frase, velocidade (palavras/min), volume (0 a 1).
FALAR_COM_PYTTSX3 = """
import sys, pyttsx3
motor = pyttsx3.init()
motor.setProperty("rate", int(sys.argv[2]))
motor.setProperty("volume", float(sys.argv[3]))
for voz in motor.getProperty("voices"):
    descricao = (str(voz.name) + " " + str(voz.id)).lower()
    if "brazil" in descricao or "portug" in descricao or "pt-br" in descricao:
        motor.setProperty("voice", voz.id)
        break
motor.say(sys.argv[1])
motor.runAndWait()
"""


class Voz:
    def __init__(self, velocidade="normal", volume=100):
        self.fila = queue.Queue()
        self.situacao = "iniciando"     # depois: "pronta" ou "indisponivel"
        self.metodos = []
        self.voz_sapi = None
        self.velocidade = velocidade
        self.volume = volume
        tarefa = threading.Thread(target=self.trabalhar, daemon=True)
        tarefa.start()

    def configurar(self, velocidade, volume):
        """Muda velocidade e volume; vale a partir da proxima frase."""
        self.velocidade = velocidade
        self.volume = volume

    def falar(self, texto, velocidade=None, volume=None):
        """
        Coloca a frase na fila para ser falada. Velocidade e volume
        opcionais valem so para esta frase (usado no "Testar a voz").
        """
        self.fila.put((texto, velocidade or self.velocidade,
                       self.volume if volume is None else volume))

    def calar(self):
        """Descarta as frases que ainda estao na fila."""
        while not self.fila.empty():
            try:
                self.fila.get_nowait()
            except queue.Empty:
                break

    # ----------------------------------------------------- preparacao
    def preparar_sapi(self):
        """
        Cria a voz SAPI do Windows. Precisa ser chamada dentro da thread
        que vai falar, porque o Windows liga o objeto de voz a essa thread.
        """
        try:
            import comtypes                     # instalado junto com pyttsx3
            import comtypes.client
            comtypes.CoInitialize()
            voz = comtypes.client.CreateObject("SAPI.SpVoice")
        except Exception:
            import pythoncom                    # alternativa: pywin32
            import win32com.client
            pythoncom.CoInitialize()
            voz = win32com.client.Dispatch("SAPI.SpVoice")

        # Escolhe uma voz em portugues, se estiver instalada
        vozes = voz.GetVoices()
        for indice in range(vozes.Count):
            item = vozes.Item(indice)
            descricao = item.GetDescription().lower()
            if ("portug" in descricao or "brazil" in descricao
                    or "brasil" in descricao):
                voz.Voice = item
                break

        return voz

    def descobrir_metodos(self):
        """Monta a lista de formas de falar disponiveis neste computador."""
        metodos = []

        if sys.platform == "win32":
            try:
                self.voz_sapi = self.preparar_sapi()
                metodos.append("sapi")
            except Exception:
                self.voz_sapi = None

        # No .exe (programa empacotado) sys.executable e o proprio
        # comunicador, entao nao da para abrir o pyttsx3 em outro processo
        empacotado = getattr(sys, "frozen", False)
        if not empacotado and importlib.util.find_spec("pyttsx3") is not None:
            metodos.append("pyttsx3")

        if sys.platform == "win32":
            metodos.append("powershell")

        return metodos

    # ------------------------------------------------------------ fala
    def falar_agora(self, metodo, texto, velocidade, volume):
        """Fala a frase com o metodo indicado. Gera erro se nao conseguir."""
        taxa_sapi, taxa_pyttsx3 = VELOCIDADES.get(velocidade,
                                                  VELOCIDADES["normal"])
        volume = int(volume)

        if metodo == "sapi":
            self.voz_sapi.Rate = taxa_sapi
            self.voz_sapi.Volume = volume
            self.voz_sapi.Speak(texto)          # espera terminar de falar

        elif metodo == "pyttsx3":
            subprocess.run([sys.executable, "-c", FALAR_COM_PYTTSX3, texto,
                            str(taxa_pyttsx3), str(volume / 100)],
                           check=True, timeout=60, creationflags=SEM_JANELA,
                           stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL)

        elif metodo == "powershell":
            comando = ("Add-Type -AssemblyName System.Speech; "
                       "$voz = New-Object System.Speech.Synthesis."
                       "SpeechSynthesizer; $voz.Rate = %d; $voz.Volume = %d; "
                       "$voz.Speak('%s')" % (taxa_sapi, volume,
                                              texto.replace("'", "''")))
            subprocess.run(["powershell", "-NoProfile", "-Command", comando],
                           check=True, timeout=60, creationflags=SEM_JANELA)

    def trabalhar(self):
        """Fica esperando frases na fila e fala uma de cada vez."""
        self.metodos = self.descobrir_metodos()
        self.situacao = "pronta" if self.metodos else "indisponivel"

        while True:
            texto, velocidade, volume = self.fila.get()

            # Tenta cada metodo; o que falhar sai da lista para as proximas
            while self.metodos:
                metodo = self.metodos[0]
                try:
                    self.falar_agora(metodo, texto, velocidade, volume)
                    break
                except Exception:
                    self.metodos.pop(0)

            if not self.metodos:
                self.situacao = "indisponivel"
