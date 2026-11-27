"""
comunicador.py

Interface grafica do COMUNICADOR ASSISTIVO POR SIMBOLOS.

A pessoa toca nos simbolos; a arvore de decisao (sugestoes.py) sugere as
frases mais provaveis; ao confirmar, o computador le a frase em voz alta
(voz.py).

Recursos de acessibilidade:
  - teclado completo: setas na grade, Enter ou Espaco acionam, atalhos
    (F1 mostra todos);
  - contorno de foco visivel e cores com contraste conferido (temas.py);
  - tres temas (claro, escuro, alto contraste) e tres tamanhos;
  - varredura: as opcoes sao destacadas em sequencia e a pessoa aciona com
    uma unica tecla (Espaco ou Enter), para quem usa um acionador;
  - acionamento por permanencia: parar o mouse sobre um botao o aciona;
  - eco: o computador fala o nome do simbolo tocado;
  - frases recentes, para repetir sem montar de novo.

Tudo e configurado na tela de Preferencias (F2) e fica salvo em
preferencias.json.

Antes de usar, execute uma vez:
    python gerar_dados.py
    python treinar_modelo.py

Uso:
    python comunicador.py
"""

import base64
import csv
import io
import os
import sys
import tkinter as tk
from tkinter import font as tkfont
from tkinter import messagebox

import preferencias
from sugestoes import (carregar_modelo, explicar_decisao, modelo_existe,
                       sugerir_frases)
from temas import TAMANHOS, TEMAS
from vocabulario import CATEGORIAS, FRASE_INCOMPLETA, SIMBOLOS
from voz import Voz

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:                     # sem Pillow: botoes so com texto
    Image = None


ARQUIVO_USO = "exemplos_uso.csv"
CERTEZA_BAIXA = 0.50        # abaixo disso o programa avisa a pessoa
MAXIMO_RECENTES = 4
FONTE = "Segoe UI" if sys.platform == "win32" else "DejaVu Sans"

ATALHOS = [
    ("Setas", "Andar pela grade de símbolos"),
    ("Enter ou Espaço", "Acionar o botão em foco"),
    ("1, 2, 3", "Falar a 1ª, 2ª ou 3ª sugestão"),
    ("Ctrl + Enter", "Falar a melhor sugestão"),
    ("Backspace", "Apagar o último símbolo"),
    ("Esc", "Limpar tudo (ou fechar uma janela)"),
    ("F6", "Pular entre a barra, a grade e as sugestões"),
    ("F1", "Esta ajuda"),
    ("F2", "Preferências"),
    ("Espaço ou Enter", "Na varredura: escolher a opção destacada"),
]


# ===========================================================================
# PARTE 1 - USO: grava as frases confirmadas (opcional, nas preferencias)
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
# PARTE 2 - IMAGENS: desenha os emojis coloridos dos botoes
# ===========================================================================
class Emojis:
    """
    Desenha cada emoji uma unica vez e guarda o resultado. Ao trocar de
    tamanho ou de tema, as imagens ja prontas sao reaproveitadas.
    """

    def __init__(self):
        self.fonte = self.carregar_fonte()
        self.desenhos = {}       # emoji -> imagem grande (Pillow)
        self.prontas = {}        # (emoji, lado) -> imagem para o Tkinter

    def carregar_fonte(self):
        """Procura a fonte de emojis coloridos do sistema operacional."""
        if Image is None:
            return None

        candidatas = [
            (os.path.join(os.environ.get("WINDIR", "C:\\Windows"),
                          "Fonts", "seguiemj.ttf"), 64),                # Windows
            ("/System/Library/Fonts/Apple Color Emoji.ttc", 64),       # macOS
            ("/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf", 109),  # Linux
        ]
        for caminho, tamanho in candidatas:
            if os.path.exists(caminho):
                try:
                    return ImageFont.truetype(caminho, tamanho)
                except Exception:
                    pass
        return None

    def imagem(self, emoji, lado):
        """Devolve o emoji como imagem do Tkinter, ou None se nao der."""
        if self.fonte is None:
            return None

        chave = (emoji, lado)
        if chave in self.prontas:
            return self.prontas[chave]

        try:
            if emoji not in self.desenhos:
                tela = Image.new("RGBA", (220, 220), (0, 0, 0, 0))
                ImageDraw.Draw(tela).text((20, 20), emoji, font=self.fonte,
                                          fill="black", embedded_color=True)
                caixa = tela.getbbox()
                self.desenhos[emoji] = tela.crop(caixa) if caixa else None

            desenho = self.desenhos[emoji]
            if desenho is None:
                return None

            copia = desenho.copy()
            copia.thumbnail((lado, lado), Image.LANCZOS)
            memoria = io.BytesIO()
            copia.save(memoria, format="PNG")
            pronta = tk.PhotoImage(data=base64.b64encode(memoria.getvalue()))
        except Exception:
            pronta = None

        self.prontas[chave] = pronta
        return pronta


# ===========================================================================
# PARTE 3 - TELA PRINCIPAL
# ===========================================================================
class Comunicador:
    def __init__(self, janela, arvore, simbolos):
        self.janela = janela
        self.arvore = arvore
        self.simbolos = simbolos            # ordem das colunas do modelo
        self.prefs = preferencias.carregar()
        self.voz = Voz(self.prefs["voz_velocidade"], self.prefs["voz_volume"])
        self.emojis = Emojis()

        self.selecionados = []              # simbolos tocados, em ordem
        self.sugestoes = []                 # ver sugestoes.py
        self.recentes = []                  # ultimas frases faladas
        self.textos = {s[0]: s[1] for s in SIMBOLOS}
        self.categoria = {s[0]: s[3] for s in SIMBOLOS}

        # Varredura e permanencia (temporizadores do Tkinter)
        self.relogio_varredura = None
        self.relogio_permanencia = None
        self.destacados = []

        janela.title("Comunicador Assistivo por Símbolos")
        janela.protocol("WM_DELETE_WINDOW", self.fechar)
        self.ligar_atalhos()
        self.construir()

    # ------------------------------------------------------------ medidas
    def t(self, chave):
        """Cor do tema atual."""
        return TEMAS[self.prefs["tema"]][chave]

    def tam(self, valor):
        """Aplica o fator de tamanho escolhido nas preferencias."""
        return int(round(valor * TAMANHOS[self.prefs["tamanho"]][1]))

    def fonte(self, tamanho, peso="normal"):
        return (FONTE, self.tam(tamanho), peso)

    def botao(self, pai, texto, comando, tamanho=12, peso="normal", **extra):
        """Botao padrao: contorno de foco visivel e acionado pelo Enter."""
        b = tk.Button(pai, text=texto, command=comando,
                      font=self.fonte(tamanho, peso), cursor="hand2",
                      bd=2, relief="raised", padx=self.tam(10),
                      pady=self.tam(6), highlightthickness=self.tam(4),
                      highlightcolor=self.t("foco"),
                      highlightbackground=pai.cget("bg"), **extra)
        self.pintar(b, self.t("botao_fundo"), self.t("botao_texto"))
        return b

    def pintar(self, widget, fundo, texto):
        """Muda as cores de um botao e guarda como cores normais dele."""
        widget.configure(bg=fundo, fg=texto, activebackground=fundo,
                         activeforeground=texto,
                         disabledforeground=self.t("desligado_texto"))
        widget.cores_normais = (fundo, texto)

    # ------------------------------------------------------- construcao
    def construir(self):
        """(Re)cria a tela inteira com o tema e o tamanho atuais."""
        self.parar_varredura()
        for filho in self.janela.winfo_children():
            if not isinstance(filho, tk.Toplevel):
                filho.destroy()

        self.janela.configure(bg=self.t("fundo"))
        # Tamanho minimo, sem nunca passar do tamanho da tela
        self.janela.minsize(min(self.tam(900), self.janela.winfo_screenwidth() - 100),
                            min(self.tam(560), self.janela.winfo_screenheight() - 120))

        self.montar_barra()
        self.montar_painel()
        self.montar_grade()
        self.atualizar_tela()
        self.montar_recentes()

        if self.prefs["varredura"]:
            # Na varredura so o acionador comanda; botoes nao pegam o foco
            for b in (self.botoes_simbolo + self.botoes_sugestao +
                      [self.botao_falar, self.botao_porque, self.botao_apagar,
                       self.botao_limpar, self.botao_prefs, self.botao_ajuda]):
                b.configure(takefocus=0)
            self.iniciar_varredura()
        else:
            self.botoes_simbolo[0].focus_set()

    def montar_barra(self):
        """Barra do topo: mensagem montada e botoes de edicao."""
        barra = tk.Frame(self.janela, bg=self.t("painel"),
                         highlightthickness=1,
                         highlightbackground=self.t("borda"))
        barra.pack(side="top", fill="x", padx=10, pady=(10, 5))
        self.barra = barra

        tk.Label(barra, text="Mensagem:", bg=self.t("painel"),
                 fg=self.t("texto_suave"), font=self.fonte(11)
                 ).pack(side="left", padx=(12, 6), pady=10)

        # Botoes primeiro, para a mensagem longa nunca escondê-los. Sao
        # criados na ordem em que aparecem (e a ordem do Tab) e encaixados
        # da direita para a esquerda.
        self.botao_apagar = self.botao(barra, "Apagar último (⌫)",
                                       self.apagar_ultimo, 11)
        self.botao_limpar = self.botao(barra, "Limpar (Esc)", self.limpar, 11)
        self.botao_prefs = self.botao(barra, "Preferências (F2)",
                                      self.abrir_preferencias, 11)
        self.botao_ajuda = self.botao(barra, "Ajuda (F1)", self.mostrar_ajuda,
                                      11)
        self.botao_ajuda.pack(side="right", padx=(4, 10), pady=6)
        for b in (self.botao_prefs, self.botao_limpar, self.botao_apagar):
            b.pack(side="right", padx=4, pady=6)

        self.rotulo_mensagem = tk.Label(barra, text="", anchor="w",
                                        bg=self.t("painel"),
                                        font=self.fonte(16, "bold"))
        self.rotulo_mensagem.pack(side="left", fill="x", expand=True)

    def montar_painel(self):
        """Painel da direita: sugestoes, falar, explicacao e recentes."""
        # No maximo um terco da tela, para sobrar espaco para os simbolos
        largura = min(self.tam(380), self.janela.winfo_screenwidth() // 3)
        self.texto_painel = largura - self.tam(40)   # largura util do texto
        painel = tk.Frame(self.janela, bg=self.t("fundo"), width=largura)
        painel.pack(side="right", fill="y", padx=(5, 10), pady=(5, 10))
        painel.pack_propagate(False)
        self.painel = painel

        tk.Label(painel, text="Você quis dizer:", bg=self.t("fundo"),
                 fg=self.t("texto"), font=self.fonte(14, "bold")
                 ).pack(anchor="w", pady=(0, 4))

        self.botoes_sugestao = []
        for posicao in range(self.prefs["quantidade_sugestoes"]):
            b = self.botao(painel, "", lambda p=posicao: self.escolher(p, True),
                           13,
                           "bold", wraplength=self.texto_painel, justify="left",
                           anchor="w")
            b.pack(fill="x", pady=3)
            self.botoes_sugestao.append(b)

        self.rotulo_aviso = tk.Label(painel, text="", bg=self.t("fundo"),
                                     fg=self.t("aviso_texto"), anchor="w",
                                     justify="left", wraplength=self.texto_painel,
                                     font=self.fonte(11, "bold"))
        self.rotulo_aviso.pack(fill="x", pady=(4, 6))

        self.botao_falar = self.botao(painel, "FALAR  (Ctrl + Enter)",
                                      lambda: self.escolher(0, False), 16,
                                      "bold")
        self.botao_falar.pack(fill="x", pady=4, ipady=self.tam(8))

        self.botao_porque = self.botao(painel, "Por que essa sugestão?",
                                       self.mostrar_explicacao, 11)
        self.botao_porque.pack(fill="x", pady=4)

        self.rotulo_falado = tk.Label(painel, text="", bg=self.t("fundo"),
                                      fg=self.t("ok_texto"), anchor="w",
                                      justify="left", wraplength=self.texto_painel,
                                      font=self.fonte(11))
        self.rotulo_falado.pack(fill="x", pady=(6, 4))

        tk.Label(painel, text="Frases recentes:", bg=self.t("fundo"),
                 fg=self.t("texto"), font=self.fonte(12, "bold")
                 ).pack(anchor="w", pady=(10, 2))
        self.caixa_recentes = tk.Frame(painel, bg=self.t("fundo"))
        self.caixa_recentes.pack(fill="x")
        self.botoes_recentes = []

    def montar_grade(self):
        """Grade com um botao para cada simbolo, mais a legenda de cores."""
        area = tk.Frame(self.janela, bg=self.t("fundo"))
        area.pack(side="left", fill="both", expand=True, padx=(10, 5),
                  pady=(5, 10))
        # Legenda: a categoria tambem aparece escrita, nao so pela cor
        legenda = tk.Frame(area, bg=self.t("fundo"))
        legenda.pack(side="bottom", fill="x", pady=(6, 0))
        self.legenda = legenda
        tk.Label(legenda, text="Cores:", bg=self.t("fundo"),
                 fg=self.t("texto_suave"), font=self.fonte(10)
                 ).pack(side="left", padx=(0, 6))
        for categoria in CATEGORIAS:
            fundo, texto = self.t("categorias")[categoria]
            tk.Label(legenda, text=categoria, bg=fundo, fg=texto,
                     font=self.fonte(10, "bold"), padx=8, pady=2,
                     highlightthickness=1,
                     highlightbackground=self.t("borda")
                     ).pack(side="left", padx=3)

        grade = tk.Frame(area, bg=self.t("fundo"))
        grade.pack(fill="both", expand=True)
        self.grade = grade

        colunas = self.prefs["colunas"]
        if colunas == "auto":
            colunas = 8                     # ajustado em reorganizar()
        self.colunas_atual = colunas
        lado_emoji = self.tam(42)
        self.lado_emoji = lado_emoji        # pode diminuir em reorganizar()
        # Uma fonte so para todos os simbolos: mudar o tamanho dela muda
        # todos os botoes de uma vez (ver ajustar_rotulos)
        self.fonte_simbolo = tkfont.Font(family=FONTE, weight="bold",
                                         size=self.tam(12 if self.prefs[
                                             "mostrar_emoji"] else 15))
        self.botoes_simbolo = []
        self.botao_do_simbolo = {}

        for posicao, (ident, texto, emoji, categoria) in enumerate(SIMBOLOS):
            imagem = None
            if self.prefs["mostrar_emoji"]:
                imagem = self.emojis.imagem(emoji, lado_emoji)

            b = self.botao(grade, texto, lambda i=ident: self.alternar(i))
            b.emoji = emoji
            b.configure(padx=self.tam(2), font=self.fonte_simbolo)
            if imagem is not None:
                b.configure(image=imagem, compound="top")
            b.indice = posicao
            for tecla, direcao in (("<Left>", "esquerda"), ("<Right>", "direita"),
                                   ("<Up>", "cima"), ("<Down>", "baixo")):
                b.bind(tecla, lambda e, d=direcao: self.mover_foco(e, d))
            self.botoes_simbolo.append(b)
            self.botao_do_simbolo[ident] = b

        self.posicionar_grade(colunas)
        area.bind("<Configure>", self.reorganizar)

        # Permanencia: botoes que podem ser acionados parando o mouse
        if self.prefs["permanencia"]:
            alvos = (self.botoes_simbolo + self.botoes_sugestao +
                     [self.botao_falar, self.botao_apagar, self.botao_limpar])
            for b in alvos:
                b.bind("<Enter>", lambda e, w=b: self.comecar_permanencia(w))
                b.bind("<Leave>", lambda e, w=b: self.cancelar_permanencia(w))

    def posicionar_grade(self, colunas):
        """Distribui os botoes de simbolo em `colunas` colunas."""
        self.colunas_atual = colunas
        for posicao, b in enumerate(self.botoes_simbolo):
            b.grid(row=posicao // colunas, column=posicao % colunas,
                   padx=2, pady=2, sticky="nsew")
        linhas = (len(self.botoes_simbolo) - 1) // colunas + 1
        for c in range(12):
            self.grade.columnconfigure(c, weight=1 if c < colunas else 0,
                                       uniform="simbolo" if c < colunas else "")
        for l in range(12):
            self.grade.rowconfigure(l, weight=1 if l < linhas else 0,
                                    uniform="simbolo" if l < linhas else "")

    def reorganizar(self, evento):
        """
        Quando a janela muda de tamanho: no modo "auto", escolhe o menor
        numero de colunas em que todas as linhas cabem na altura (botoes
        mais largos e letras maiores); depois ajusta a letra dos rotulos.
        """
        largura = evento.width
        altura = evento.height - self.legenda.winfo_reqheight() - 6
        total = len(self.botoes_simbolo)
        com_emoji = self.prefs["mostrar_emoji"] and \
            self.emojis.fonte is not None
        # Altura de um botao sem a figura (texto, bordas e espacos)
        base = self.botoes_simbolo[0].winfo_reqheight() + 4 - \
            (self.lado_emoji if com_emoji else 0)
        ideal = self.tam(42) if com_emoji else 0

        if self.prefs["colunas"] == "auto":
            escolhida = 10                  # tela pequena: o maximo
            for n in range(5, 11):
                if ((total - 1) // n + 1) * (base + ideal) <= altura:
                    escolhida = n
                    break
            if escolhida != self.colunas_atual:
                self.posicionar_grade(escolhida)

        self.ajustar_rotulos(largura)

        # Se ainda nao couber, as figuras diminuem (ate 20 px)
        if com_emoji:
            linhas = (total - 1) // self.colunas_atual + 1
            cabe_altura = altura / linhas - base
            cabe_largura = largura / self.colunas_atual - 24
            lado = int(max(20, min(ideal, cabe_altura, cabe_largura)))
            if abs(lado - self.lado_emoji) >= 3:
                self.lado_emoji = lado
                for b in self.botoes_simbolo:
                    imagem = self.emojis.imagem(b.emoji, lado)
                    if imagem is not None:
                        b.configure(image=imagem)

    def ajustar_rotulos(self, largura_grade):
        """
        Diminui a letra dos simbolos se a palavra mais longa nao couber na
        largura de cada botao (janela pequena ou tamanho "Muito grande").
        """
        b = self.botoes_simbolo[0]
        sobra = 2 * (int(b.cget("bd")) + int(b.cget("highlightthickness")) +
                     int(b.cget("padx")) + 2)
        largura = largura_grade / self.colunas_atual - sobra
        ideal = self.tam(12 if self.prefs["mostrar_emoji"] else 15)

        tamanho = ideal
        teste = tkfont.Font(family=FONTE, weight="bold", size=tamanho)
        while tamanho > 8 and max(teste.measure(s[1]) for s in SIMBOLOS) > largura:
            tamanho -= 1
            teste.configure(size=tamanho)
        if tamanho != self.fonte_simbolo.cget("size"):
            self.fonte_simbolo.configure(size=tamanho)

    # ------------------------------------------------------------ teclado
    def ligar_atalhos(self):
        j = self.janela
        j.bind("<F1>", lambda e: self.mostrar_ajuda())
        j.bind("<F2>", lambda e: self.abrir_preferencias())
        j.bind("<F6>", self.pular_regiao)
        j.bind("<Escape>", lambda e: self.limpar())
        j.bind("<BackSpace>", lambda e: self.apagar_ultimo())
        j.bind("<Control-Return>", lambda e: self.escolher(0, False) or "break")
        for numero in (1, 2, 3):
            j.bind("<Key-%d>" % numero,
                   lambda e, n=numero: self.escolher(n - 1, True))
            j.bind("<KP_%d>" % numero,
                   lambda e, n=numero: self.escolher(n - 1, True))
        j.bind("<space>", self.acionador)
        j.bind("<Return>", self.acionador)
        j.bind("<KP_Enter>", self.acionador)
        # Enter tambem aciona o botao em foco (o Tkinter so faz com Espaco)
        j.bind_class("Button", "<Return>", self.enter_no_botao)
        j.bind_class("Button", "<KP_Enter>", self.enter_no_botao)

    def enter_no_botao(self, evento):
        if self.prefs["varredura"] or evento.state & 0x4:
            return None     # varredura: Enter e acionador; Ctrl+Enter: FALAR
        if str(evento.widget.cget("state")) != "disabled":
            evento.widget.invoke()
        return "break"

    def mover_foco(self, evento, direcao):
        passo = {"esquerda": -1, "direita": 1, "cima": -self.colunas_atual,
                 "baixo": self.colunas_atual}[direcao]
        destino = evento.widget.indice + passo
        if 0 <= destino < len(self.botoes_simbolo):
            self.botoes_simbolo[destino].focus_set()
        return "break"

    def pular_regiao(self, evento=None):
        """F6: barra -> grade -> sugestoes -> barra."""
        foco = self.janela.focus_get()
        regioes = [[self.botao_apagar], self.botoes_simbolo,
                   [b for b in self.botoes_sugestao + [self.botao_falar]
                    if str(b.cget("state")) != "disabled"] or
                   [self.botao_porque]]
        atual = 0
        for i, regiao in enumerate(regioes):
            if foco in regiao or (i == 0 and foco in (
                    self.botao_limpar, self.botao_prefs, self.botao_ajuda)):
                atual = i
        proxima = regioes[(atual + 1) % len(regioes)]
        if proxima:
            proxima[0].focus_set()
        return "break"

    # ---------------------------------------------------------- acoes
    def alternar(self, ident):
        """Toque em um simbolo: escolhe ou desfaz a escolha."""
        if ident in self.selecionados:
            self.selecionados.remove(ident)
        else:
            self.selecionados.append(ident)
            if self.prefs["eco_simbolo"]:
                self.voz.calar()
                self.voz.falar(self.textos[ident])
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
        """Repinta os botoes e consulta a arvore de decisao."""
        for ident, b in self.botao_do_simbolo.items():
            if ident in self.selecionados:
                # Escolhido: cor invertida E botao afundado de borda grossa,
                # para nao depender so da cor
                b.configure(relief="sunken", bd=self.tam(5))
                b.relevo = "sunken"
                self.pintar(b, self.t("selecionado_fundo"),
                            self.t("selecionado_texto"))
            else:
                fundo, texto = self.t("categorias")[self.categoria[ident]]
                b.configure(relief="raised", bd=2)
                b.relevo = "raised"
                self.pintar(b, fundo, texto)

        if self.selecionados:
            nomes = [self.textos[s] for s in self.selecionados]
            self.rotulo_mensagem.config(text="  +  ".join(nomes),
                                        fg=self.t("texto"))
        else:
            self.rotulo_mensagem.config(
                text="Toque nos símbolos para montar a mensagem",
                fg=self.t("texto_suave"))

        # Consulta a arvore (ver sugestoes.py)
        sugestoes = sugerir_frases(self.arvore, self.simbolos,
                                   self.selecionados)
        melhor = sugestoes[0] if sugestoes else None
        self.sugestoes = [s for s in sugestoes
                          if s["frase"] != FRASE_INCOMPLETA]

        for posicao, b in enumerate(self.botoes_sugestao):
            if posicao < len(self.sugestoes):
                s = self.sugestoes[posicao]
                if s["coerente"]:
                    detalhe = "certeza: %.0f%%" % (100 * s["certeza"])
                elif s["nao_usados"]:
                    detalhe = "não usa: " + self.listar(s["nao_usados"])
                else:
                    detalhe = "falta: " + self.listar(s["faltam"])
                b.configure(text="%d.  %s\n      (%s)" % (posicao + 1,
                                                        s["texto"], detalhe),
                            state="normal", relief="raised", bd=2)
                if posicao == 0 and s["coerente"]:
                    self.pintar(b, self.t("selecionado_fundo"),
                                self.t("selecionado_texto"))
                else:
                    self.pintar(b, self.t("botao_fundo"),
                                self.t("botao_texto"))
            else:
                b.configure(text="", state="disabled", relief="flat", bd=0)
                self.pintar(b, self.t("fundo"), self.t("texto"))

        incompleta = (melhor is not None and melhor["coerente"] and
                      melhor["frase"] == FRASE_INCOMPLETA)
        pode_falar = (len(self.sugestoes) > 0 and not incompleta and
                      self.sugestoes[0]["coerente"])
        self.pode_falar = pode_falar

        self.botao_falar.configure(state="normal" if pode_falar else "disabled")
        if pode_falar:
            self.pintar(self.botao_falar, self.t("falar_fundo"),
                        self.t("falar_texto"))
        else:
            self.pintar(self.botao_falar, self.t("desligado_fundo"),
                        self.t("desligado_texto"))
        self.botao_porque.configure(
            state="normal" if self.sugestoes else "disabled")

        if incompleta:
            aviso = "Mensagem incompleta. Toque em mais um símbolo."
        elif self.sugestoes and not self.sugestoes[0]["coerente"]:
            aviso = ("Combinação incomum: nenhuma frase usa todos os "
                     "símbolos. Apague um símbolo ou escolha uma sugestão "
                     "para confirmar.")
        elif self.sugestoes and self.sugestoes[0]["certeza"] < CERTEZA_BAIXA:
            aviso = "Pouca certeza. Tente acrescentar outro símbolo."
        else:
            aviso = ""
        self.rotulo_aviso.config(
            text=aviso, bg=self.t("aviso_fundo") if aviso else self.t("fundo"),
            padx=8 if aviso else 0, pady=6 if aviso else 0)

    def listar(self, identificadores):
        """['agua', 'escola'] -> '“água” e “escola”'"""
        nomes = ["“" + self.textos[i] + "”" for i in identificadores]
        if len(nomes) <= 1:
            return "".join(nomes)
        return ", ".join(nomes[:-1]) + " e " + nomes[-1]

    def escolher(self, posicao, confirmada):
        """
        Fala a sugestao da posicao indicada (0 = a melhor).
        confirmada=True: a pessoa escolheu ESTA frase (botao ou tecla 1-3).
        confirmada=False: botao FALAR ou Ctrl+Enter, que so falam sozinhos
        quando a combinacao faz sentido.
        """
        if posicao >= len(self.sugestoes) or posicao >= len(self.botoes_sugestao):
            return
        if not confirmada and not self.pode_falar:
            return
        sugestao = self.sugestoes[posicao]
        self.falar_frase(sugestao["texto"])

        if self.prefs["gravar_uso"]:
            gravar_exemplo_de_uso(self.simbolos, self.selecionados,
                                  sugestao["frase"])

    def falar_frase(self, texto):
        self.voz.calar()
        self.voz.falar(texto)
        if self.voz.situacao == "indisponivel":
            self.rotulo_falado.config(
                text="Frase: " + texto + "\n(voz indisponível neste "
                "computador; veja o README)", fg=self.t("aviso_texto"))
        else:
            self.rotulo_falado.config(text="Falando: " + texto,
                                      fg=self.t("ok_texto"))

        if texto in self.recentes:
            self.recentes.remove(texto)
        self.recentes.insert(0, texto)
        del self.recentes[MAXIMO_RECENTES:]
        self.montar_recentes()

    def montar_recentes(self):
        for b in self.botoes_recentes:
            b.destroy()
        self.botoes_recentes = []
        for texto in self.recentes:
            b = self.botao(self.caixa_recentes, "↻  " + texto,
                           lambda t=texto: self.falar_frase(t), 10,
                           anchor="w", justify="left",
                           wraplength=self.texto_painel)
            b.pack(fill="x", pady=2)
            if self.prefs["varredura"]:
                b.configure(takefocus=0)
            self.botoes_recentes.append(b)

    # ------------------------------------------------------- varredura
    def grupos_varredura(self):
        """Linha de acoes primeiro, depois as linhas da grade."""
        acoes = [b for b in self.botoes_sugestao + [self.botao_falar]
                 if str(b.cget("state")) != "disabled"]
        acoes += [self.botao_apagar, self.botao_limpar]
        colunas = self.colunas_atual
        linhas = [self.botoes_simbolo[i:i + colunas]
                  for i in range(0, len(self.botoes_simbolo), colunas)]
        return [acoes] + linhas

    def iniciar_varredura(self):
        self.janela.focus_set()             # Espaco e Enter vao para a janela
        self.modo_varredura = "linhas"
        self.grupo_atual = -1
        self.item_atual = -1
        self.voltas = 0
        self.passo_varredura()

    def parar_varredura(self):
        if self.relogio_varredura is not None:
            self.janela.after_cancel(self.relogio_varredura)
            self.relogio_varredura = None
        self.apagar_destaque()

    def destacar(self, widgets):
        self.apagar_destaque()
        for w in widgets:
            w.configure(bg=self.t("varredura_fundo"),
                        fg=self.t("varredura_texto"),
                        activebackground=self.t("varredura_fundo"),
                        relief="solid")
        self.destacados = list(widgets)

    def apagar_destaque(self):
        for w in self.destacados:
            if w.winfo_exists():
                fundo, texto = w.cores_normais
                w.configure(bg=fundo, fg=texto, activebackground=fundo,
                            relief=getattr(w, "relevo", "raised"))
        self.destacados = []

    def passo_varredura(self):
        grupos = self.grupos_varredura()
        if self.modo_varredura == "linhas":
            self.grupo_atual = (self.grupo_atual + 1) % len(grupos)
            self.destacar(grupos[self.grupo_atual])
        else:
            itens = grupos[self.grupo_atual]
            self.item_atual += 1
            if self.item_atual >= len(itens):
                self.item_atual = 0
                self.voltas += 1
            if self.voltas >= 2 or not itens:       # ninguem escolheu: volta
                self.modo_varredura = "linhas"
                self.grupo_atual = -1
                self.passo_varredura()
                return
            self.destacar([itens[self.item_atual]])

        intervalo = int(self.prefs["varredura_intervalo"] * 1000)
        self.relogio_varredura = self.janela.after(intervalo,
                                                   self.passo_varredura)

    def acionador(self, evento=None):
        """Espaco ou Enter: na varredura, escolhe a opcao destacada."""
        if not self.prefs["varredura"]:
            return None
        if self.relogio_varredura is not None:
            self.janela.after_cancel(self.relogio_varredura)
            self.relogio_varredura = None

        grupos = self.grupos_varredura()
        if self.modo_varredura == "linhas":
            self.modo_varredura = "itens"
            self.item_atual = -1
            self.voltas = 0
        else:
            itens = grupos[self.grupo_atual]
            alvo = itens[self.item_atual] if self.item_atual < len(itens) \
                else None
            self.apagar_destaque()
            if alvo is not None:
                alvo.invoke()
            self.modo_varredura = "linhas"
            self.grupo_atual = -1
        self.passo_varredura()
        return "break"

    # ----------------------------------------------------- permanencia
    def comecar_permanencia(self, widget):
        self.cancelar_permanencia(widget)
        if str(widget.cget("state")) == "disabled":
            return
        widget.configure(highlightbackground=self.t("foco"))
        tempo = int(self.prefs["permanencia_tempo"] * 1000)
        self.relogio_permanencia = self.janela.after(
            tempo, lambda: self.acionar_permanencia(widget))

    def cancelar_permanencia(self, widget):
        if self.relogio_permanencia is not None:
            self.janela.after_cancel(self.relogio_permanencia)
            self.relogio_permanencia = None
        if widget.winfo_exists():
            widget.configure(highlightbackground=widget.master.cget("bg"))

    def acionar_permanencia(self, widget):
        self.relogio_permanencia = None
        if widget.winfo_exists():
            widget.configure(highlightbackground=widget.master.cget("bg"))
            if str(widget.cget("state")) != "disabled":
                widget.invoke()

    # --------------------------------------------------------- janelas
    def nova_janela(self, titulo, largura, altura):
        """Janela secundaria com o tema atual; Esc fecha."""
        j = tk.Toplevel(self.janela)
        j.title(titulo)
        j.configure(bg=self.t("fundo"))
        largura = min(self.tam(largura), self.janela.winfo_screenwidth() - 40)
        altura = min(self.tam(altura), self.janela.winfo_screenheight() - 100)
        j.geometry("%dx%d" % (largura, altura))
        j.transient(self.janela)
        j.bind("<Escape>", lambda e: j.destroy())
        j.bind_class("Button", "<Return>", self.enter_no_botao)
        return j

    def mostrar_explicacao(self):
        """Mostra o caminho percorrido na arvore ate a sugestao."""
        if not self.sugestoes:
            return
        texto = explicar_decisao(self.arvore, self.simbolos,
                                 self.sugestoes[0], self.textos)
        j = self.nova_janela("Por que essa sugestão?", 680, 560)
        tk.Label(j, text="Sugestão: " + self.sugestoes[0]["texto"],
                 bg=self.t("fundo"), fg=self.t("texto"),
                 font=self.fonte(14, "bold"), wraplength=self.tam(640),
                 justify="left").pack(anchor="w", padx=12, pady=(12, 6))
        caixa = tk.Text(j, wrap="word", font=self.fonte(11), padx=10, pady=10,
                        bg=self.t("painel"), fg=self.t("texto"),
                        highlightthickness=self.tam(3),
                        highlightcolor=self.t("foco"))
        caixa.insert("1.0", texto)
        caixa.config(state="disabled")
        caixa.pack(fill="both", expand=True, padx=12)
        fechar = self.botao(j, "Fechar (Esc)", j.destroy, 11)
        fechar.pack(pady=10)
        fechar.focus_set()

    def mostrar_ajuda(self):
        j = self.nova_janela("Ajuda: atalhos de teclado", 620, 520)
        tk.Label(j, text="Atalhos de teclado", bg=self.t("fundo"),
                 fg=self.t("texto"), font=self.fonte(15, "bold")
                 ).pack(anchor="w", padx=16, pady=(14, 8))
        tabela = tk.Frame(j, bg=self.t("fundo"))
        tabela.pack(fill="both", expand=True, padx=16)
        for linha, (tecla, acao) in enumerate(ATALHOS):
            tk.Label(tabela, text=tecla, bg=self.t("fundo"),
                     fg=self.t("texto"), font=self.fonte(11, "bold"),
                     anchor="w").grid(row=linha, column=0, sticky="w",
                                      pady=3, padx=(0, 16))
            tk.Label(tabela, text=acao, bg=self.t("fundo"),
                     fg=self.t("texto"), font=self.fonte(11), anchor="w",
                     justify="left").grid(row=linha, column=1, sticky="w")
        fechar = self.botao(j, "Fechar (Esc)", j.destroy, 11)
        fechar.pack(pady=12)
        fechar.focus_set()

    def abrir_preferencias(self):
        TelaPreferencias(self)

    def aplicar_preferencias(self, novas):
        """Chamado pela tela de preferencias ao salvar."""
        self.prefs = preferencias.validar(novas)
        preferencias.salvar(self.prefs)
        self.voz.configurar(self.prefs["voz_velocidade"],
                            self.prefs["voz_volume"])
        self.construir()

    def fechar(self):
        self.parar_varredura()
        if self.relogio_permanencia is not None:
            self.janela.after_cancel(self.relogio_permanencia)
        self.janela.destroy()


# ===========================================================================
# PARTE 4 - TELA DE PREFERENCIAS
# ===========================================================================
class TelaPreferencias:
    """
    Todas as opcoes sao botoes grandes (nada de caixas pequenas), usaveis
    pelo teclado: Tab muda de botao, Enter ou Espaco escolhe, Enter no
    Salvar grava, Esc cancela. A opcao escolhida aparece com "●" alem da
    cor, para nao depender so da cor.
    """

    def __init__(self, app):
        self.app = app
        self.valores = dict(app.prefs)
        self.grupos = {}                    # chave -> [(valor, botao)]

        j = app.nova_janela("Preferências", 1000, 700)
        j.minsize(app.tam(820), app.tam(560))
        j.grab_set()                        # bloqueia a tela de tras
        self.janela = j

        tk.Label(j, text="Preferências", bg=app.t("fundo"),
                 fg=app.t("texto"), font=app.fonte(16, "bold")
                 ).pack(anchor="w", padx=16, pady=(12, 4))

        # ----- Botoes finais (ficam sempre visiveis, embaixo)
        rodape = tk.Frame(j, bg=app.t("fundo"))
        rodape.pack(side="bottom", fill="x", padx=16, pady=12)
        app.botao(rodape, "Restaurar padrões", self.restaurar, 11
                  ).pack(side="left")
        salvar = app.botao(rodape, "Salvar", self.salvar, 12, "bold")
        app.pintar(salvar, app.t("falar_fundo"), app.t("falar_texto"))
        salvar.pack(side="right")
        app.botao(rodape, "Cancelar (Esc)", j.destroy, 11
                  ).pack(side="right", padx=8)

        # Area com rolagem: com letras grandes, cabe em qualquer tela
        self.tela = tk.Canvas(j, bg=app.t("fundo"), highlightthickness=0)
        barra = tk.Scrollbar(j, orient="vertical", command=self.tela.yview)
        self.tela.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        self.tela.pack(side="left", fill="both", expand=True)
        colunas = tk.Frame(self.tela, bg=app.t("fundo"))
        item = self.tela.create_window((16, 0), window=colunas, anchor="nw")
        colunas.bind("<Configure>", lambda e: self.tela.configure(
            scrollregion=self.tela.bbox("all")))
        self.tela.bind("<Configure>", lambda e: self.tela.itemconfigure(
            item, width=e.width - 32))
        j.bind("<MouseWheel>", lambda e: self.tela.yview_scroll(
            -1 if e.delta > 0 else 1, "units"))
        j.bind("<Button-4>", lambda e: self.tela.yview_scroll(-1, "units"))
        j.bind("<Button-5>", lambda e: self.tela.yview_scroll(1, "units"))
        esquerda = tk.Frame(colunas, bg=app.t("fundo"))
        esquerda.pack(side="left", fill="both", expand=True, padx=(0, 12))
        direita = tk.Frame(colunas, bg=app.t("fundo"))
        direita.pack(side="left", fill="both", expand=True)

        # ----- Aparencia
        caixa = self.secao(esquerda, "Aparência")
        self.escolha(caixa, "Tema", "tema",
                     [(c, TEMAS[c]["nome"]) for c in preferencias.OPCOES["tema"]])
        self.escolha(caixa, "Tamanho do texto e dos botões", "tamanho",
                     [(c, TAMANHOS[c][0]) for c in preferencias.OPCOES["tamanho"]])
        self.escolha(caixa, "Mostrar figuras (emojis)", "mostrar_emoji",
                     [(True, "Sim"), (False, "Não")])
        self.escolha(caixa, "Colunas da grade", "colunas",
                     [("auto", "Automático")] +
                     [(n, str(n)) for n in (6, 7, 8, 9, 10)])

        caixa = self.secao(esquerda, "Sugestões")
        self.escolha(caixa, "Quantas sugestões mostrar", "quantidade_sugestoes",
                     [(1, "1"), (2, "2"), (3, "3")])

        caixa = self.secao(esquerda, "Privacidade")
        self.escolha(caixa, "Guardar frases confirmadas para melhorar o modelo",
                     "gravar_uso", [(False, "Não"), (True, "Sim")])
        tk.Label(caixa, text="Ficam só neste computador, em exemplos_uso.csv. "
                 "São dados de saúde e rotina: ligue apenas com o "
                 "consentimento da pessoa.", bg=app.t("painel"),
                 fg=app.t("texto_suave"), font=app.fonte(10),
                 wraplength=app.tam(440), justify="left"
                 ).pack(anchor="w", pady=(0, 4))

        # ----- Voz
        caixa = self.secao(direita, "Voz")
        self.escolha(caixa, "Velocidade", "voz_velocidade",
                     [("lenta", "Lenta"), ("normal", "Normal"),
                      ("rapida", "Rápida")])
        self.escolha(caixa, "Volume", "voz_volume",
                     [(25, "25%"), (50, "50%"), (75, "75%"), (100, "100%")])
        self.escolha(caixa, "Falar o nome do símbolo ao tocar", "eco_simbolo",
                     [(False, "Não"), (True, "Sim")])
        testar = app.botao(caixa, "Testar a voz", self.testar_voz, 11)
        testar.pack(anchor="w", pady=(2, 6))

        # ----- Acesso
        caixa = self.secao(direita, "Formas de acesso")
        self.escolha(caixa, "Varredura (um único botão: Espaço ou Enter)",
                     "varredura", [(False, "Desligada"), (True, "Ligada")])
        self.escolha(caixa, "Tempo em cada opção da varredura",
                     "varredura_intervalo",
                     [(1.0, "1 s"), (1.5, "1,5 s"), (2.0, "2 s"), (3.0, "3 s")])
        self.escolha(caixa, "Acionar ao parar o mouse em cima", "permanencia",
                     [(False, "Não"), (True, "Sim")])
        self.escolha(caixa, "Tempo parado para acionar", "permanencia_tempo",
                     [(1.0, "1 s"), (1.5, "1,5 s"), (2.0, "2 s"), (3.0, "3 s")])

        self.repintar()
        primeiro = self.grupos["tema"][0][1]
        primeiro.focus_set()

    def secao(self, pai, titulo):
        app = self.app
        quadro = tk.LabelFrame(pai, text="  " + titulo + "  ",
                               bg=app.t("painel"), fg=app.t("texto"),
                               font=app.fonte(12, "bold"), bd=1,
                               relief="solid", padx=12, pady=6)
        quadro.pack(fill="x", pady=6)
        return quadro

    def escolha(self, pai, rotulo, chave, opcoes):
        """Uma pergunta com botoes de escolha unica."""
        app = self.app
        tk.Label(pai, text=rotulo, bg=app.t("painel"), fg=app.t("texto"),
                 font=app.fonte(11), anchor="w").pack(anchor="w", pady=(4, 2))
        linha = tk.Frame(pai, bg=app.t("painel"))
        linha.pack(anchor="w", pady=(0, 4))
        self.grupos[chave] = []
        for valor, texto in opcoes:
            b = app.botao(linha, texto, lambda c=chave, v=valor:
                          self.marcar(c, v), 11)
            b.texto_base = texto
            b.pack(side="left", padx=(0, 6))
            b.bind("<FocusIn>", self.mostrar_em_foco, add="+")
            self.grupos[chave].append((valor, b))

    def mostrar_em_foco(self, evento):
        """Rola a tela para o botao que recebeu foco pelo teclado ficar visivel."""
        w = evento.widget
        topo = w.winfo_rooty() - self.tela.winfo_rooty()
        if topo < 0 or topo + w.winfo_height() > self.tela.winfo_height():
            total = max(1, self.tela.bbox("all")[3])
            y = w.winfo_rooty() - self.tela.winfo_rooty() + \
                self.tela.canvasy(0) - 40
            self.tela.yview_moveto(max(0, y) / total)

    def marcar(self, chave, valor):
        self.valores[chave] = valor
        self.repintar()

    def repintar(self):
        app = self.app
        for chave, botoes in self.grupos.items():
            for valor, b in botoes:
                if self.valores[chave] == valor:
                    b.configure(text="● " + b.texto_base, relief="sunken")
                    app.pintar(b, app.t("selecionado_fundo"),
                               app.t("selecionado_texto"))
                else:
                    b.configure(text="○ " + b.texto_base, relief="raised")
                    app.pintar(b, app.t("botao_fundo"), app.t("botao_texto"))

    def testar_voz(self):
        # Usa a velocidade e o volume escolhidos so nesta frase de teste
        self.app.voz.calar()
        self.app.voz.falar("Olá. Esta é a voz do comunicador.",
                           self.valores["voz_velocidade"],
                           self.valores["voz_volume"])

    def restaurar(self):
        self.valores = dict(preferencias.PADRAO)
        self.repintar()

    def salvar(self):
        valores = self.valores
        self.janela.destroy()
        self.app.aplicar_preferencias(valores)


# ===========================================================================
# PARTE 5 - INICIO
# ===========================================================================
def ajustar_janela(janela):
    """Janela grande desde o inicio (maximizada no Windows)."""
    largura = min(1400, janela.winfo_screenwidth() - 40)
    altura = min(860, janela.winfo_screenheight() - 80)
    janela.geometry("%dx%d+10+10" % (largura, altura))
    if sys.platform == "win32":
        try:
            janela.state("zoomed")
        except tk.TclError:
            pass


def pastas():
    """
    Retorna (pasta do programa, pasta dos recursos).
    - Rodando o .py: as duas sao a pasta deste arquivo.
    - Rodando o .exe: preferencias e uso ficam ao lado do .exe; o modelo
      vem junto, dentro do pacote (sys._MEIPASS).
    """
    if getattr(sys, "frozen", False):
        programa = os.path.dirname(sys.executable)
        return programa, getattr(sys, "_MEIPASS", programa)
    programa = os.path.dirname(os.path.abspath(__file__))
    return programa, programa


def avisar(titulo, texto):
    """Mostra uma mensagem mesmo sem console (o .exe e o .bat nao tem)."""
    print(titulo + ": " + texto)
    try:
        raiz = tk.Tk()
        raiz.withdraw()
        messagebox.showerror(titulo, texto)
        raiz.destroy()
    except tk.TclError:
        pass


def carregar(programa, recursos):
    """Carrega o modelo da pasta do programa ou, no .exe, do pacote."""
    pasta = programa if modelo_existe(programa) else recursos
    if not modelo_existe(pasta):
        avisar("Modelo não encontrado",
               "Execute antes:\n  python gerar_dados.py\n"
               "  python treinar_modelo.py")
        return None, None

    arvore, simbolos = carregar_modelo(pasta)
    # O vocabulario da tela precisa ser o mesmo usado no treinamento
    if set(simbolos) != set(s[0] for s in SIMBOLOS):
        avisar("Vocabulário mudou",
               "O vocabulário mudou depois do treinamento. Execute de novo "
               "gerar_dados.py e treinar_modelo.py.")
        return None, None
    return arvore, simbolos


def verificar(programa, recursos):
    """
    Teste rapido usado no build automatico do GitHub (python comunicador.py
    --verificar). Grava o resultado em verificacao.txt. Retorna 0 se tudo
    que e essencial funcionou.
    """
    import time
    linhas, ok = [], True

    arvore, simbolos = carregar(programa, recursos)
    linhas.append("modelo: %s" % ("ok, %d simbolos" % len(simbolos)
                                  if arvore else "FALHOU"))
    ok = ok and arvore is not None

    if arvore is not None:
        frase = sugerir_frases(arvore, simbolos, ["eu", "dor", "cabeca"])[0]
        certo = frase["texto"] == "Estou com dor de cabeça."
        linhas.append("sugestao eu+dor+cabeca: %s (%s)" % (
            frase["texto"], "ok" if certo else "ERRADA"))
        ok = ok and certo

        try:
            janela = tk.Tk()
            app = Comunicador(janela, arvore, simbolos)
            app.alternar("agua")
            janela.update()
            app.voz.calar()
            janela.destroy()
            linhas.append("interface: ok")
        except Exception as erro:
            linhas.append("interface: FALHOU (%s)" % erro)
            ok = False

    voz = Voz()
    limite = time.time() + 15
    while voz.situacao == "iniciando" and time.time() < limite:
        time.sleep(0.2)
    linhas.append("voz: %s, metodos: %s" % (voz.situacao,
                                           ", ".join(voz.metodos) or "nenhum"))
    if sys.platform == "win32":
        ok = ok and "sapi" in voz.metodos

        # Sintetiza uma frase num arquivo .wav para provar que a SAPI fala
        try:
            import comtypes
            import comtypes.client
            comtypes.CoInitialize()
            sapi = comtypes.client.CreateObject("SAPI.SpVoice")
            arquivo = comtypes.client.CreateObject("SAPI.SpFileStream")
            caminho = os.path.join(programa, "verificacao.wav")
            arquivo.Open(caminho, 3)            # 3 = criar para gravar
            sapi.AudioOutputStream = arquivo
            sapi.Speak("Estou com dor de cabeça.")
            arquivo.Close()
            linhas.append("fala em arquivo: %d bytes" % os.path.getsize(caminho))
        except Exception as erro:
            linhas.append("fala em arquivo: nao testada (%s)" % erro)

    linhas.append("RESULTADO: " + ("OK" if ok else "FALHOU"))
    with open(os.path.join(programa, "verificacao.txt"), "w",
              encoding="utf-8") as saida:
        saida.write("\n".join(linhas) + "\n")
    return 0 if ok else 1


def main():
    programa, recursos = pastas()
    # Preferencias e uso ficam na pasta do programa, de onde quer que abra
    os.chdir(programa)

    if sys.platform == "win32":
        try:                                # letras nitidas em telas com zoom
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass

    if "--verificar" in sys.argv:
        sys.exit(verificar(programa, recursos))

    arvore, simbolos = carregar(programa, recursos)
    if arvore is None:
        return

    janela = tk.Tk()
    ajustar_janela(janela)
    try:
        Comunicador(janela, arvore, simbolos)
    except Exception as erro:
        messagebox.showerror("Erro ao abrir o comunicador", str(erro))
        raise
    janela.mainloop()


if __name__ == "__main__":
    main()
