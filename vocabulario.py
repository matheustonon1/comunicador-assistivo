"""
vocabulario.py

Vocabulario do comunicador assistivo: os SIMBOLOS que aparecem na tela
e as FRASES que o sistema pode sugerir.

Este arquivo e usado pelos tres programas do projeto:
  - gerar_dados.py      (cria o conjunto de dados)
  - treinar_modelo.py   (treina e avalia a arvore de decisao)
  - comunicador.py      (interface grafica)

Para acrescentar um simbolo ou uma frase, basta editar as listas abaixo
e executar novamente gerar_dados.py e treinar_modelo.py.
"""


# ---------------------------------------------------------------------------
# CATEGORIAS
# Cada categoria tem uma cor de fundo. A ideia de separar pessoas, acoes,
# coisas e sentimentos por cor e comum em pranchas de comunicacao alternativa.
# ---------------------------------------------------------------------------
CATEGORIAS = {
    "Pessoas":    "#FFE082",   # amarelo
    "Respostas":  "#F8BBD0",   # rosa
    "Ações":      "#A5D6A7",   # verde
    "Coisas":     "#FFCC80",   # laranja
    "Como estou": "#90CAF9",   # azul
    "Lugares":    "#CE93D8",   # roxo
}


# ---------------------------------------------------------------------------
# SIMBOLOS
# (identificador, texto mostrado no botao, emoji, categoria)
#
# O identificador vira o nome da coluna no arquivo CSV, por isso nao tem
# acento nem espaco.
# ---------------------------------------------------------------------------
SIMBOLOS = [
    # Pessoas
    ("eu",        "eu",        "🙋", "Pessoas"),
    ("mamae",     "mamãe",     "👩", "Pessoas"),
    ("papai",     "papai",     "👨", "Pessoas"),

    # Respostas
    ("sim",       "sim",       "✅", "Respostas"),
    ("nao",       "não",       "❌", "Respostas"),
    ("mais",      "mais",      "➕", "Respostas"),
    ("ajuda",     "ajuda",     "🆘", "Respostas"),
    ("parar",     "parar",     "✋", "Respostas"),

    # Acoes
    ("quero",     "quero",     "👉", "Ações"),
    ("comer",     "comer",     "🍴", "Ações"),
    ("beber",     "beber",     "🥤", "Ações"),
    ("dormir",    "dormir",    "😴", "Ações"),
    ("ir",        "ir",        "🚶", "Ações"),
    ("brincar",   "brincar",   "⚽", "Ações"),
    ("banho",     "banho",     "🚿", "Ações"),
    ("abraco",    "abraço",    "🤗", "Ações"),

    # Coisas
    ("agua",      "água",      "💧", "Coisas"),
    ("comida",    "comida",    "🍲", "Coisas"),
    ("fruta",     "fruta",     "🍎", "Coisas"),
    ("leite",     "leite",     "🥛", "Coisas"),
    ("remedio",   "remédio",   "💊", "Coisas"),
    ("roupa",     "roupa",     "👕", "Coisas"),
    ("celular",   "celular",   "📱", "Coisas"),
    ("televisao", "televisão", "📺", "Coisas"),
    ("musica",    "música",    "🎵", "Coisas"),
    ("livro",     "livro",     "📖", "Coisas"),

    # Como estou (sentimentos, sensacoes e partes do corpo)
    ("feliz",     "feliz",     "😀", "Como estou"),
    ("triste",    "triste",    "😢", "Como estou"),
    ("bravo",     "bravo",     "😠", "Como estou"),
    ("medo",      "medo",      "😨", "Como estou"),
    ("fome",      "fome",      "😋", "Como estou"),
    ("cansado",   "cansado",   "😫", "Como estou"),
    ("dor",       "dor",       "🤕", "Como estou"),
    ("doente",    "doente",    "🤒", "Como estou"),
    ("enjoado",   "enjoado",   "🤢", "Como estou"),
    ("frio",      "frio",      "🥶", "Como estou"),
    ("calor",     "calor",     "🥵", "Como estou"),
    ("cabeca",    "cabeça",    "🧠", "Como estou"),
    ("dente",     "dente",     "🦷", "Como estou"),

    # Lugares
    ("casa",      "casa",      "🏠", "Lugares"),
    ("escola",    "escola",    "🏫", "Lugares"),
    ("parque",    "parque",    "🌳", "Lugares"),
    ("hospital",  "hospital",  "🏥", "Lugares"),
    ("banheiro",  "banheiro",  "🚽", "Lugares"),
    ("carro",     "carro",     "🚗", "Lugares"),
]


# Classe especial: a combinacao ainda nao permite sugerir uma frase.
FRASE_INCOMPLETA = "(mensagem incompleta)"

# Simbolos genericos: combinam com qualquer frase ("eu quero...").
GENERICOS = ["eu", "quero"]

# Pessoas que podem ser chamadas no inicio da frase:
# "mamae" + "fome" -> "Mamae, estou com fome. Quero comer."
CHAMAMENTOS = {"mamae": "Mamãe", "papai": "Papai"}


# ---------------------------------------------------------------------------
# FRASES
# Cada frase e uma CLASSE do problema de classificacao.
#
#   "texto"     -> frase sugerida (e falada) pelo comunicador
#   "formas"    -> maneiras diferentes de pedir a mesma frase; cada forma e
#                  uma lista de simbolos principais
#   "opcionais" -> simbolos que a pessoa pode ou nao tocar junto
#
# Exemplo: para dizer "Estou com fome", a pessoa pode tocar so em "fome",
# ou em "comer" + "comida", ou em "quero" + "comer". Alem disso, pode ou
# nao tocar em "eu".
# ---------------------------------------------------------------------------
FRASES = [
    # ----- Necessidades do dia a dia -----
    {"texto": "Estou com fome. Quero comer.",
     "formas": [["fome"], ["comer", "comida"], ["quero", "comer"]],
     "opcionais": ["eu", "quero", "comer", "comida"]},

    {"texto": "Quero comer uma fruta.",
     "formas": [["fruta"]],
     "opcionais": ["eu", "quero", "comer", "fome"]},

    {"texto": "Estou com sede. Quero beber água.",
     "formas": [["agua"], ["beber"]],
     "opcionais": ["eu", "quero", "beber", "agua"]},

    {"texto": "Quero beber leite.",
     "formas": [["leite"]],
     "opcionais": ["eu", "quero", "beber"]},

    {"texto": "Preciso ir ao banheiro.",
     "formas": [["banheiro"]],
     "opcionais": ["eu", "quero", "ir"]},

    {"texto": "Quero tomar banho.",
     "formas": [["banho"]],
     "opcionais": ["eu", "quero"]},

    {"texto": "Estou com sono. Quero dormir.",
     "formas": [["dormir"]],
     "opcionais": ["eu", "quero", "cansado"]},

    {"texto": "Estou cansado. Quero descansar.",
     "formas": [["cansado"], ["cansado", "parar"]],
     "opcionais": ["eu", "quero"]},

    {"texto": "Quero trocar de roupa.",
     "formas": [["roupa"]],
     "opcionais": ["eu", "quero"]},

    {"texto": "Estou com frio.",
     "formas": [["frio"]],
     "opcionais": ["eu"]},

    {"texto": "Estou com frio. Quero um agasalho.",
     "formas": [["frio", "roupa"]],
     "opcionais": ["eu", "quero"]},

    {"texto": "Estou com calor.",
     "formas": [["calor"]],
     "opcionais": ["eu"]},

    # ----- Saude -----
    {"texto": "Estou com dor.",
     "formas": [["dor"]],
     "opcionais": ["eu"]},

    {"texto": "Estou com dor de cabeça.",
     "formas": [["dor", "cabeca"], ["cabeca"]],
     "opcionais": ["eu"]},

    {"texto": "Estou com dor de dente.",
     "formas": [["dor", "dente"], ["dente"]],
     "opcionais": ["eu"]},

    {"texto": "Estou enjoado.",
     "formas": [["enjoado"]],
     "opcionais": ["eu", "dor"]},

    {"texto": "Estou doente.",
     "formas": [["doente"]],
     "opcionais": ["eu"]},

    {"texto": "Preciso tomar remédio.",
     "formas": [["remedio"]],
     "opcionais": ["eu", "quero", "doente", "dor"]},

    {"texto": "Preciso ir ao hospital.",
     "formas": [["hospital"]],
     "opcionais": ["eu", "quero", "ir", "doente", "dor"]},

    {"texto": "Preciso de ajuda.",
     "formas": [["ajuda"]],
     "opcionais": ["eu", "quero"]},

    # ----- Sentimentos e pessoas -----
    {"texto": "Estou feliz.",
     "formas": [["feliz"]],
     "opcionais": ["eu"]},

    {"texto": "Estou triste.",
     "formas": [["triste"]],
     "opcionais": ["eu"]},

    {"texto": "Estou bravo.",
     "formas": [["bravo"]],
     "opcionais": ["eu"]},

    {"texto": "Estou com medo.",
     "formas": [["medo"]],
     "opcionais": ["eu"]},

    {"texto": "Quero um abraço.",
     "formas": [["abraco"]],
     "opcionais": ["eu", "quero", "triste", "medo"]},

    {"texto": "Quero a mamãe.",
     "formas": [["mamae"]],
     "opcionais": ["eu", "quero", "triste", "medo"]},

    {"texto": "Quero o papai.",
     "formas": [["papai"]],
     "opcionais": ["eu", "quero", "triste", "medo"]},

    {"texto": "Quero a mamãe e o papai.",
     "formas": [["mamae", "papai"]],
     "opcionais": ["eu", "quero", "triste", "medo"]},

    # ----- Atividades e lugares -----
    {"texto": "Quero brincar.",
     "formas": [["brincar"]],
     "opcionais": ["eu", "quero"]},

    {"texto": "Quero brincar no parque.",
     "formas": [["brincar", "parque"]],
     "opcionais": ["eu", "quero", "ir"]},

    {"texto": "Quero passear no parque.",
     "formas": [["parque"]],
     "opcionais": ["eu", "quero", "ir"]},

    {"texto": "Quero passear de carro.",
     "formas": [["carro"]],
     "opcionais": ["eu", "quero", "ir"]},

    {"texto": "Quero ir para casa.",
     "formas": [["casa"]],
     "opcionais": ["eu", "quero", "ir"]},

    {"texto": "Quero ir para a escola.",
     "formas": [["escola"]],
     "opcionais": ["eu", "quero", "ir"]},

    {"texto": "Quero assistir televisão.",
     "formas": [["televisao"]],
     "opcionais": ["eu", "quero"]},

    {"texto": "Quero ouvir música.",
     "formas": [["musica"]],
     "opcionais": ["eu", "quero"]},

    {"texto": "Quero usar o celular.",
     "formas": [["celular"]],
     "opcionais": ["eu", "quero"]},

    {"texto": "Quero ler um livro.",
     "formas": [["livro"]],
     "opcionais": ["eu", "quero"]},

    # ----- Respostas e recusas -----
    {"texto": "Sim.",
     "formas": [["sim"]],
     "opcionais": []},

    {"texto": "Não.",
     "formas": [["nao"]],
     "opcionais": []},

    {"texto": "Quero mais.",
     "formas": [["mais"]],
     "opcionais": ["eu", "quero"]},

    {"texto": "Pare, por favor.",
     "formas": [["parar"]],
     "opcionais": ["nao"]},

    {"texto": "Não quero comer.",
     "formas": [["nao", "comer"], ["nao", "comida"], ["nao", "fome"]],
     "opcionais": ["eu", "quero"]},

    {"texto": "Não quero dormir.",
     "formas": [["nao", "dormir"]],
     "opcionais": ["eu", "quero"]},

    {"texto": "Não quero tomar banho.",
     "formas": [["nao", "banho"]],
     "opcionais": ["eu", "quero"]},

    {"texto": "Não quero ir para a escola.",
     "formas": [["nao", "escola"]],
     "opcionais": ["eu", "quero", "ir"]},

    # ----- Mensagem incompleta -----
    # Quando a pessoa tocou apenas em simbolos genericos ("eu", "quero",
    # "ir"), ainda nao da para saber o que ela quer. Em vez de arriscar uma
    # frase, o comunicador pede mais um simbolo.
    {"texto": FRASE_INCOMPLETA,
     "formas": [["eu"], ["quero"], ["ir"], ["eu", "quero"], ["eu", "ir"],
                ["quero", "ir"], ["eu", "quero", "ir"]],
     "opcionais": []},
]


# ---------------------------------------------------------------------------
# Funcoes auxiliares
# ---------------------------------------------------------------------------
def ids_dos_simbolos():
    """Retorna a lista com os identificadores de todos os simbolos."""
    return [simbolo[0] for simbolo in SIMBOLOS]


def simbolos_da_frase(texto):
    """
    Retorna o conjunto de simbolos que fazem sentido junto com a frase:
    os simbolos de todas as suas formas, os opcionais e os genericos.
    Usado para conferir se uma sugestao "explica" os simbolos tocados.
    """
    for frase in FRASES:
        if frase["texto"] == texto:
            simbolos = set(GENERICOS) | set(frase["opcionais"])
            for forma in frase["formas"]:
                simbolos = simbolos | set(forma)
            return simbolos
    return set(GENERICOS)


def exige_nao(texto):
    """
    True se a frase e uma negacao: todas as suas formas usam o simbolo
    "nao". Ex.: "Nao quero comer." So pode ser sugerida se a pessoa tocou
    em "nao", porque sem ele o sentido se inverte.
    """
    for frase in FRASES:
        if frase["texto"] == texto:
            return all("nao" in forma for forma in frase["formas"])
    return False


def conferir_vocabulario():
    """
    Confere se as frases usam apenas simbolos que existem e se todo simbolo
    e usado em pelo menos uma frase. Retorna uma lista de problemas.
    """
    problemas = []
    existentes = set(ids_dos_simbolos())
    usados = set()

    if len(existentes) != len(SIMBOLOS):
        problemas.append("Existem simbolos com identificador repetido.")

    textos = [frase["texto"] for frase in FRASES]
    if len(set(textos)) != len(textos):
        problemas.append("Existem frases com texto repetido.")

    for frase in FRASES:
        citados = list(frase["opcionais"])
        for forma in frase["formas"]:
            citados = citados + forma

        for simbolo in citados:
            usados.add(simbolo)
            if simbolo not in existentes:
                problemas.append(
                    "Frase '" + frase["texto"] +
                    "' usa simbolo inexistente: " + simbolo
                )

    for simbolo in sorted(existentes - usados):
        problemas.append("Simbolo sem nenhuma frase: " + simbolo)

    return problemas


if __name__ == "__main__":
    print("Simbolos:", len(SIMBOLOS))
    print("Frases  :", len(FRASES))

    problemas = conferir_vocabulario()
    if problemas:
        print("\nProblemas encontrados:")
        for problema in problemas:
            print(" -", problema)
    else:
        print("Vocabulario conferido: nenhum problema.")
