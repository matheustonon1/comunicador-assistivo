"""
comunicador.py

Interface grafica do COMUNICADOR ASSISTIVO POR SIMBOLOS.

A pessoa toca nos simbolos; a arvore de decisao analisa a combinacao e
sugere as frases mais provaveis; ao tocar em uma sugestao (ou em "Falar"),
o programa le a frase em voz alta.

Antes de usar, execute uma vez:
    python gerar_dados.py
    python treinar_modelo.py

Uso:
    python comunicador.py
"""

import base64
import csv
import importlib.util
import io
import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import messagebox

from sugestoes import (ARQUIVO_MODELO, QUANTIDADE_SUGESTOES, carregar_modelo,
                       explicar_decisao, sugerir_frases)
from vocabulario import CATEGORIAS, FRASE_INCOMPLETA, SIMBOLOS

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:                     # sem Pillow: botoes so com texto
    Image = None


ARQUIVO_USO = "exemplos_uso.csv"

CERTEZA_BAIXA = 0.50        # abaixo disso o programa avisa a pessoa
COLUNAS_DA_GRADE = 8

# Se True, cada frase confirmada e gravada em exemplos_uso.csv. Na proxima
# execucao de treinar_modelo.py esses exemplos reais entram no treinamento.
# Os dados ficam apenas neste computador.
GRAVAR_USO = False

COR_FUNDO = "#F5F5F5"
COR_SELECIONADO = "#263238"
FONTE = "Segoe UI"
SEM_JANELA = 0x08000000 if sys.platform == "win32" else 0   # sem janela preta


# ===========================================================================
# PARTE 1 - USO: grava as frases confirmadas (opcional, ver GRAVAR_USO)
# ===========================================================================
def gravar_exemplo_de_uso(simbolos, selecionados, frase):
    """Acrescenta ao arquivo de uso a combinacao e a frase confirmada."""
    arquivo_novo = not os.path.exists(ARQUIVO_USO)

    with open(ARQUIVO_USO, "a", encoding="utf-8-sig", newline="") as arquivo:
        escritor = csv.writer(arquivo)
        if arquivo_novo:
            escritor.writerow(simbolos + ["frase"])
        linha = [1 if simbolo in selecionados else 0 for simbolo in simbolos]
        escritor.writerow(linha + [frase])


# ===========================================================================
# PARTE 2 - VOZ: leitura da frase em voz alta
# ===========================================================================
# Programa curto que fala UMA frase com o pyttsx3 e termina. Roda em um
# processo novo a cada frase (ver a classe Voz).
FALAR_COM_PYTTSX3 = """
import sys, pyttsx3
motor = pyttsx3.init()
motor.setProperty("rate", 160)
for voz in motor.getProperty("voices"):
    descricao = (str(voz.name) + " " + str(voz.id)).lower()
    if "brazil" in descricao or "portug" in descricao or "pt-br" in descricao:
        motor.setProperty("voice", voz.id)
        break
motor.say(sys.argv[1])
motor.runAndWait()
"""


class Voz:
    """
    Fala as frases em segundo plano, para a tela nao travar enquanto o
    computador esta falando. Tudo funciona sem internet.

    Formas de falar, na ordem em que sao tentadas:
      1. "sapi"       - Windows: voz do proprio sistema (SAPI), chamada
                        direto pelo Python. E a mais rapida.
      2. "pyttsx3"    - qualquer sistema: biblioteca pyttsx3, rodando em um
                        processo novo para cada frase.
      3. "powershell" - Windows: voz do sistema pelo PowerShell.

    Por que nao usar um unico motor do pyttsx3? Reaproveitar o mesmo motor
    dentro de uma thread faz o pyttsx3 falar so a primeira frase no
    Windows. Com SAPI direto, ou um processo novo por frase, esse problema
    nao acontece.
    """

    def __init__(self):
        self.fila = queue.Queue()
        self.situacao = "iniciando"     # depois: "pronta" ou "indisponivel"
        self.metodos = []
        self.voz_sapi = None
        tarefa = threading.Thread(target=self.trabalhar, daemon=True)
        tarefa.start()

    def falar(self, texto):
        """Coloca a frase na fila para ser falada."""
        self.fila.put(texto)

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

        if importlib.util.find_spec("pyttsx3") is not None:
            metodos.append("pyttsx3")

        if sys.platform == "win32":
            metodos.append("powershell")

        return metodos

    # ------------------------------------------------------------ fala
    def falar_agora(self, metodo, texto):
        """Fala a frase com o metodo indicado. Gera erro se nao conseguir."""
        if metodo == "sapi":
            self.voz_sapi.Speak(texto)          # espera terminar de falar

        elif metodo == "pyttsx3":
            subprocess.run([sys.executable, "-c", FALAR_COM_PYTTSX3, texto],
                           check=True, timeout=60, creationflags=SEM_JANELA,
                           stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL)

        elif metodo == "powershell":
            comando = ("Add-Type -AssemblyName System.Speech; "
                       "$voz = New-Object System.Speech.Synthesis."
                       "SpeechSynthesizer; $voz.Speak('" +
                       texto.replace("'", "''") + "')")
            subprocess.run(["powershell", "-NoProfile", "-Command", comando],
                           check=True, timeout=60, creationflags=SEM_JANELA)

    def trabalhar(self):
        """Fica esperando frases na fila e fala uma de cada vez."""
        self.metodos = self.descobrir_metodos()
        self.situacao = "pronta" if self.metodos else "indisponivel"

        while True:
            texto = self.fila.get()

            # Tenta cada metodo; o que falhar sai da lista para as proximas
            while self.metodos:
                metodo = self.metodos[0]
                try:
                    self.falar_agora(metodo, texto)
                    break
                except Exception:
                    self.metodos.pop(0)

            if not self.metodos:
                self.situacao = "indisponivel"


# ===========================================================================
# PARTE 3 - IMAGENS: desenha os emojis coloridos dos botoes
# ===========================================================================
def carregar_fonte_emoji():
    """Procura a fonte de emojis coloridos do sistema operacional."""
    if Image is None:
        return None

    candidatas = [
        # Windows
        (os.path.join(os.environ.get("WINDIR", "C:\\Windows"),
                      "Fonts", "seguiemj.ttf"), 64),
        # macOS
        ("/System/Library/Fonts/Apple Color Emoji.ttc", 64),
        # Linux
        ("/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf", 109),
    ]

    for caminho, tamanho in candidatas:
        if os.path.exists(caminho):
            try:
                return ImageFont.truetype(caminho, tamanho)
            except Exception:
                pass

    return None


def criar_imagem_emoji(fonte, emoji, lado):
    """Desenha o emoji e devolve uma imagem pronta para o botao."""
    try:
        tela = Image.new("RGBA", (220, 220), (0, 0, 0, 0))
        ImageDraw.Draw(tela).text((20, 20), emoji, font=fonte,
                                  fill="black", embedded_color=True)
        caixa = tela.getbbox()
        if caixa is None:
            return None

        recorte = tela.crop(caixa)
        recorte.thumbnail((lado, lado), Image.LANCZOS)

        memoria = io.BytesIO()
        recorte.save(memoria, format="PNG")
        return tk.PhotoImage(data=base64.b64encode(memoria.getvalue()))
    except Exception:
        return None


# ===========================================================================
# PARTE 4 - INTERFACE GRAFICA
# ===========================================================================
class Comunicador:
    def __init__(self, janela, arvore, simbolos):
        self.janela = janela
        self.arvore = arvore
        self.simbolos = simbolos            # ordem das colunas do modelo
        self.selecionados = []              # simbolos tocados, em ordem
        self.sugestoes = []                 # ver sugestoes.py
        self.botoes = {}                    # identificador -> botao
        self.imagens = {}                   # identificador -> imagem
        self.voz = Voz()

        self.textos = {s[0]: s[1] for s in SIMBOLOS}
        self.cores = {s[0]: CATEGORIAS[s[3]] for s in SIMBOLOS}

        janela.title("Comunicador Assistivo por Símbolos")
        janela.geometry("1280x700")
        janela.minsize(1000, 600)
        janela.configure(bg=COR_FUNDO)

        self.montar_faixa_da_mensagem()
        self.montar_painel_de_sugestoes()
        self.montar_grade_de_simbolos()
        self.atualizar_tela()

    # ----------------------------------------------------------------- tela
    def montar_faixa_da_mensagem(self):
        """Faixa do topo: mostra os simbolos escolhidos."""
        faixa = tk.Frame(self.janela, bg="white", bd=1, relief="solid")
        faixa.pack(side="top", fill="x", padx=10, pady=(10, 5))

        tk.Label(faixa, text="Símbolos escolhidos:", bg="white",
                 font=(FONTE, 11)).pack(side="left", padx=(10, 5), pady=10)

        self.rotulo_mensagem = tk.Label(faixa, text="", bg="white",
                                        anchor="w", font=(FONTE, 16, "bold"))
        self.rotulo_mensagem.pack(side="left", fill="x", expand=True)

        tk.Button(faixa, text="Limpar tudo", font=(FONTE, 11),
                  command=self.limpar).pack(side="right", padx=(5, 10))
        tk.Button(faixa, text="Apagar último", font=(FONTE, 11),
                  command=self.apagar_ultimo).pack(side="right", padx=5)

    def montar_painel_de_sugestoes(self):
        """Painel da direita: frases sugeridas, falar e explicar."""
        painel = tk.Frame(self.janela, bg=COR_FUNDO, width=350)
        painel.pack(side="right", fill="y", padx=(5, 10), pady=(5, 10))
        painel.pack_propagate(False)

        tk.Label(painel, text="Você quis dizer:", bg=COR_FUNDO,
                 font=(FONTE, 14, "bold")).pack(anchor="w", pady=(0, 5))

        self.botoes_sugestao = []
        for posicao in range(QUANTIDADE_SUGESTOES):
            botao = tk.Button(
                painel, text="", font=(FONTE, 13, "bold"), wraplength=320,
                justify="center", height=3, bg="white",
                command=lambda p=posicao: self.escolher_sugestao(p))
            botao.pack(fill="x", pady=4)
            self.botoes_sugestao.append(botao)

        self.rotulo_aviso = tk.Label(painel, text="", bg=COR_FUNDO,
                                     fg="#B71C1C", wraplength=330,
                                     justify="left", font=(FONTE, 10))
        self.rotulo_aviso.pack(anchor="w", pady=(4, 8))

        self.botao_falar = tk.Button(
            painel, text="FALAR", font=(FONTE, 18, "bold"), bg="#2E7D32",
            fg="white", activebackground="#1B5E20", activeforeground="white",
            height=2, command=lambda: self.escolher_sugestao(0))
        self.botao_falar.pack(fill="x", pady=4)

        self.botao_porque = tk.Button(
            painel, text="Por que essa sugestão?", font=(FONTE, 11),
            command=self.mostrar_explicacao)
        self.botao_porque.pack(fill="x", pady=4)

        self.rotulo_falado = tk.Label(painel, text="", bg=COR_FUNDO,
                                      fg="#1B5E20", wraplength=330,
                                      justify="left", font=(FONTE, 11))
        self.rotulo_falado.pack(anchor="w", pady=(10, 0))

        # Legenda das cores das categorias
        legenda = tk.Frame(painel, bg=COR_FUNDO)
        legenda.pack(side="bottom", fill="x")
        for posicao, (categoria, cor) in enumerate(CATEGORIAS.items()):
            tk.Label(legenda, text=categoria, bg=cor, font=(FONTE, 9),
                     width=13).grid(row=posicao // 3, column=posicao % 3,
                                    padx=2, pady=2, sticky="ew")

    def montar_grade_de_simbolos(self):
        """Grade com um botao para cada simbolo do vocabulario."""
        grade = tk.Frame(self.janela, bg=COR_FUNDO)
        grade.pack(side="left", fill="both", expand=True, padx=(10, 5),
                   pady=(5, 10))

        fonte_emoji = carregar_fonte_emoji()

        for posicao, (identificador, texto, emoji, _) in enumerate(SIMBOLOS):
            imagem = None
            if fonte_emoji is not None:
                imagem = criar_imagem_emoji(fonte_emoji, emoji, 42)

            opcoes = dict(font=(FONTE, 11, "bold"), bd=2, relief="raised",
                          cursor="hand2",
                          command=lambda i=identificador: self.alternar(i))

            if imagem is not None:
                self.imagens[identificador] = imagem    # manter referencia
                botao = tk.Button(grade, text=texto, image=imagem,
                                  compound="top", **opcoes)
            elif sys.platform == "win32":
                # Sem Pillow: o proprio Tkinter desenha o emoji como texto
                botao = tk.Button(grade, text=emoji + "\n" + texto, **opcoes)
            else:
                botao = tk.Button(grade, text=texto, **opcoes)

            linha = posicao // COLUNAS_DA_GRADE
            coluna = posicao % COLUNAS_DA_GRADE
            botao.grid(row=linha, column=coluna, padx=3, pady=3,
                       sticky="nsew")
            self.botoes[identificador] = botao

        # Todas as linhas e colunas crescem por igual com a janela
        total_linhas = (len(SIMBOLOS) - 1) // COLUNAS_DA_GRADE + 1
        for coluna in range(COLUNAS_DA_GRADE):
            grade.columnconfigure(coluna, weight=1, uniform="simbolo")
        for linha in range(total_linhas):
            grade.rowconfigure(linha, weight=1, uniform="simbolo")

    # ---------------------------------------------------------------- acoes
    def alternar(self, identificador):
        """Toque em um simbolo: escolhe ou desfaz a escolha."""
        if identificador in self.selecionados:
            self.selecionados.remove(identificador)
        else:
            self.selecionados.append(identificador)

        self.rotulo_falado.config(text="")
        self.atualizar_tela()

    def apagar_ultimo(self):
        if self.selecionados:
            self.selecionados.pop()
        self.rotulo_falado.config(text="")
        self.atualizar_tela()

    def limpar(self):
        self.selecionados = []
        self.rotulo_falado.config(text="")
        self.atualizar_tela()

    def atualizar_tela(self):
        """Redesenha os botoes e pede novas sugestoes para a arvore."""
        # Botoes dos simbolos: escuro quando escolhido
        for identificador, botao in self.botoes.items():
            if identificador in self.selecionados:
                botao.config(bg=COR_SELECIONADO, fg="white", relief="sunken",
                             activebackground=COR_SELECIONADO,
                             activeforeground="white")
            else:
                cor = self.cores[identificador]
                botao.config(bg=cor, fg="black", relief="raised",
                             activebackground=cor, activeforeground="black")

        # Faixa com os simbolos escolhidos
        if self.selecionados:
            nomes = [self.textos[s] for s in self.selecionados]
            self.rotulo_mensagem.config(text="  +  ".join(nomes), fg="black")
        else:
            self.rotulo_mensagem.config(
                text="Toque nos símbolos para montar a mensagem",
                fg="#9E9E9E")

        # Consulta a arvore de decisao (ver sugestoes.py)
        sugestoes = sugerir_frases(self.arvore, self.simbolos,
                                   self.selecionados)
        melhor = sugestoes[0] if sugestoes else None

        # "Mensagem incompleta" vira um aviso, nunca uma frase para falar
        self.sugestoes = [s for s in sugestoes
                          if s["frase"] != FRASE_INCOMPLETA]

        for posicao, botao in enumerate(self.botoes_sugestao):
            if posicao < len(self.sugestoes):
                sugestao = self.sugestoes[posicao]
                if sugestao["coerente"]:
                    detalhe = "(certeza: %.0f%%)" % (100 * sugestao["certeza"])
                    cor = "#C8E6C9" if posicao == 0 else "white"
                elif sugestao["nao_usados"]:
                    detalhe = "(não usa: " + self.listar(
                        sugestao["nao_usados"]) + ")"
                    cor = "#FFF3E0"
                else:
                    detalhe = "(falta: " + self.listar(sugestao["faltam"]) + ")"
                    cor = "#FFF3E0"
                botao.config(text=sugestao["texto"] + "\n" + detalhe,
                             state="normal", bg=cor)
            else:
                botao.config(text="", state="disabled", bg=COR_FUNDO)

        incompleta = (melhor is not None and melhor["coerente"] and
                      melhor["frase"] == FRASE_INCOMPLETA)

        # FALAR so fala sozinho quando a melhor frase usa todos os simbolos
        pode_falar = (len(self.sugestoes) > 0 and not incompleta and
                      self.sugestoes[0]["coerente"])
        self.botao_falar.config(state="normal" if pode_falar else "disabled",
                                bg="#2E7D32" if pode_falar else "#BDBDBD")
        self.botao_porque.config(
            state="normal" if self.sugestoes else "disabled")

        if incompleta:
            aviso = "Mensagem incompleta. Toque em mais um símbolo."
        elif self.sugestoes and not self.sugestoes[0]["coerente"]:
            aviso = ("Combinação incomum: nenhuma frase reconhecida usa " +
                     "todos os símbolos. Apague um símbolo ou toque na "
                     "frase para confirmar.")
        elif self.sugestoes and self.sugestoes[0]["certeza"] < CERTEZA_BAIXA:
            aviso = "Pouca certeza. Tente acrescentar outro símbolo."
        else:
            aviso = ""
        self.rotulo_aviso.config(text=aviso)

    def listar(self, identificadores):
        """['agua', 'escola'] -> '“água” e “escola”'"""
        nomes = ["“" + self.textos[i] + "”" for i in identificadores]
        if len(nomes) <= 1:
            return "".join(nomes)
        return ", ".join(nomes[:-1]) + " e " + nomes[-1]

    def escolher_sugestao(self, posicao):
        """A pessoa confirmou uma frase: fala em voz alta."""
        if posicao >= len(self.sugestoes):
            return

        sugestao = self.sugestoes[posicao]
        self.voz.falar(sugestao["texto"])

        if self.voz.situacao == "indisponivel":
            self.rotulo_falado.config(
                text="Frase: " + sugestao["texto"] + "\n(voz indisponível "
                "neste computador; veja o README)", fg="#B71C1C")
        else:
            self.rotulo_falado.config(text="Falando: " + sugestao["texto"],
                                      fg="#1B5E20")

        if GRAVAR_USO:
            gravar_exemplo_de_uso(self.simbolos, self.selecionados,
                                  sugestao["frase"])

    def mostrar_explicacao(self):
        """Abre uma janela mostrando o caminho percorrido na arvore."""
        if not self.sugestoes:
            return

        texto = explicar_decisao(self.arvore, self.simbolos,
                                 self.sugestoes[0], self.textos)

        janela = tk.Toplevel(self.janela)
        janela.title("Por que essa sugestão?")
        janela.geometry("640x520")

        tk.Label(janela, text="Sugestão: " + self.sugestoes[0]["texto"],
                 font=(FONTE, 14, "bold"), wraplength=600,
                 justify="left").pack(anchor="w", padx=12, pady=(12, 6))

        caixa = tk.Text(janela, wrap="word", font=(FONTE, 11), padx=10,
                        pady=10)
        caixa.insert("1.0", texto)
        caixa.config(state="disabled")
        caixa.pack(fill="both", expand=True, padx=12, pady=(0, 12))


def main():
    if not os.path.exists(ARQUIVO_MODELO):
        print("Arquivo", ARQUIVO_MODELO, "nao encontrado.")
        print("Execute antes:  python gerar_dados.py")
        print("                python treinar_modelo.py")
        return

    arvore, simbolos = carregar_modelo()

    # O vocabulario da tela precisa ser o mesmo usado no treinamento
    if set(simbolos) != set(s[0] for s in SIMBOLOS):
        print("O vocabulario mudou depois do treinamento.")
        print("Execute novamente gerar_dados.py e treinar_modelo.py.")
        return

    janela = tk.Tk()
    try:
        Comunicador(janela, arvore, simbolos)
    except Exception as erro:
        messagebox.showerror("Erro ao abrir o comunicador", str(erro))
        raise
    janela.mainloop()


if __name__ == "__main__":
    main()
