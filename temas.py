"""
temas.py

Cores e tamanhos da interface do comunicador.

Tres temas: "claro", "escuro" e "alto contraste". Todas as combinacoes de
texto e fundo seguem a WCAG 2.1 (diretriz de acessibilidade da web):
  - texto: contraste de pelo menos 4,5:1 com o fundo (criterio 1.4.3)
  - contorno de foco e da varredura: pelo menos 3:1 (criterio 1.4.11)
Execute `python temas.py` para conferir os contrastes.

As categorias de simbolos tambem tem cor, mas a cor nunca e o unico sinal:
cada categoria tem um titulo escrito na tela.
"""

TEMAS = {
    "claro": {
        "nome": "Claro",
        "fundo": "#F4F1EA",
        "painel": "#FFFFFF",
        "texto": "#1C2733",
        "texto_suave": "#4A5260",
        "borda": "#6B7079",
        "foco": "#0040A8",
        "selecionado_fundo": "#1C2733",
        "selecionado_texto": "#FFFFFF",
        "botao_fundo": "#E7E2D6",
        "botao_texto": "#1C2733",
        "falar_fundo": "#1E6B3A",
        "falar_texto": "#FFFFFF",
        "desligado_fundo": "#D5D0C4",
        "desligado_texto": "#4A5260",
        "aviso_fundo": "#FDECE3",
        "aviso_texto": "#8A2D0B",
        "ok_texto": "#1E6B3A",
        "varredura_fundo": "#FFE45C",
        "varredura_texto": "#1C2733",
        "categorias": {
            "Pessoas": ("#FFE082", "#1C2733"),
            "Respostas": ("#F8BBD0", "#1C2733"),
            "Ações": ("#A5D6A7", "#1C2733"),
            "Coisas": ("#FFCC80", "#1C2733"),
            "Como estou": ("#90CAF9", "#1C2733"),
            "Lugares": ("#CE93D8", "#1C2733"),
        },
    },
    "escuro": {
        "nome": "Escuro",
        "fundo": "#12161C",
        "painel": "#1C222B",
        "texto": "#F2F2F2",
        "texto_suave": "#B8C0CC",
        "borda": "#8A94A3",
        "foco": "#FFC857",
        "selecionado_fundo": "#FFC857",
        "selecionado_texto": "#12161C",
        "botao_fundo": "#2A323E",
        "botao_texto": "#F2F2F2",
        "falar_fundo": "#23734A",
        "falar_texto": "#FFFFFF",
        "desligado_fundo": "#2A323E",
        "desligado_texto": "#9AA3AF",
        "aviso_fundo": "#3A1E17",
        "aviso_texto": "#FFB4A0",
        "ok_texto": "#8FE3AE",
        "varredura_fundo": "#FFC857",
        "varredura_texto": "#12161C",
        "categorias": {
            "Pessoas": ("#5A4A16", "#F2F2F2"),
            "Respostas": ("#5B2A40", "#F2F2F2"),
            "Ações": ("#234D2B", "#F2F2F2"),
            "Coisas": ("#5C3A14", "#F2F2F2"),
            "Como estou": ("#1D3F63", "#F2F2F2"),
            "Lugares": ("#47285A", "#F2F2F2"),
        },
    },
    "alto_contraste": {
        "nome": "Alto contraste",
        "fundo": "#000000",
        "painel": "#000000",
        "texto": "#FFFFFF",
        "texto_suave": "#FFFFFF",
        "borda": "#FFFFFF",
        "foco": "#00FFFF",
        "selecionado_fundo": "#FFFF00",
        "selecionado_texto": "#000000",
        "botao_fundo": "#000000",
        "botao_texto": "#FFFFFF",
        "falar_fundo": "#00E000",
        "falar_texto": "#000000",
        "desligado_fundo": "#000000",
        "desligado_texto": "#BDBDBD",
        "aviso_fundo": "#000000",
        "aviso_texto": "#FFFF00",
        "ok_texto": "#00FF00",
        "varredura_fundo": "#00FFFF",
        "varredura_texto": "#000000",
        # No alto contraste a categoria aparece na cor do texto
        "categorias": {
            "Pessoas": ("#000000", "#FFE082"),
            "Respostas": ("#000000", "#F8BBD0"),
            "Ações": ("#000000", "#A5D6A7"),
            "Coisas": ("#000000", "#FFCC80"),
            "Como estou": ("#000000", "#90CAF9"),
            "Lugares": ("#000000", "#CE93D8"),
        },
    },
}

# Fator de escala de letras, emojis e botoes
TAMANHOS = {
    "normal": ("Normal", 1.0),
    "grande": ("Grande", 1.25),
    "muito_grande": ("Muito grande", 1.5),
}


# ---------------------------------------------------------------------------
# Conferencia de contraste (formula da WCAG 2.1)
# ---------------------------------------------------------------------------
def luminancia(cor):
    """Luminancia relativa de uma cor '#RRGGBB'."""
    canais = []
    for i in (1, 3, 5):
        c = int(cor[i:i + 2], 16) / 255
        canais.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
    r, g, b = canais
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contraste(cor1, cor2):
    """Razao de contraste entre duas cores, de 1 a 21."""
    l1, l2 = sorted([luminancia(cor1), luminancia(cor2)], reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)


def conferir_temas():
    """Retorna a lista de pares de cores abaixo do minimo da WCAG."""
    problemas = []
    for chave, t in TEMAS.items():
        texto = [
            ("texto", "fundo"), ("texto", "painel"), ("texto_suave", "fundo"),
            ("texto_suave", "painel"), ("selecionado_texto", "selecionado_fundo"),
            ("botao_texto", "botao_fundo"), ("falar_texto", "falar_fundo"),
            ("desligado_texto", "desligado_fundo"), ("aviso_texto", "aviso_fundo"),
            ("aviso_texto", "painel"), ("ok_texto", "painel"),
            ("varredura_texto", "varredura_fundo"),
        ]
        for frente, fundo in texto:
            r = contraste(t[frente], t[fundo])
            if r < 4.5:
                problemas.append("%s: %s/%s = %.2f" % (chave, frente, fundo, r))

        # Contornos (foco e varredura) contra os fundos onde aparecem
        fundos = [t["fundo"], t["painel"], t["botao_fundo"]]
        fundos += [c[0] for c in t["categorias"].values()]
        for fundo in fundos:
            r = contraste(t["foco"], fundo)
            if r < 3:
                problemas.append("%s: foco/%s = %.2f" % (chave, fundo, r))

        for categoria, (fundo, frente) in t["categorias"].items():
            r = contraste(frente, fundo)
            if r < 4.5:
                problemas.append("%s: %s = %.2f" % (chave, categoria, r))
    return problemas


if __name__ == "__main__":
    for chave, t in TEMAS.items():
        print("%-15s texto/fundo %.1f:1" % (t["nome"],
                                           contraste(t["texto"], t["fundo"])))
    problemas = conferir_temas()
    print("\nTodas as combinacoes atendem a WCAG 2.1 AA." if not problemas
          else "\nAbaixo do minimo:\n  " + "\n  ".join(problemas))
