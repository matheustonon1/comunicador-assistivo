"""
preferencias.py

Preferencias da pessoa que usa o comunicador: tema, tamanho, voz e formas
de acesso. Ficam salvas em preferencias.json, na pasta do programa, e sao
carregadas na proxima vez que o comunicador abrir.
"""

import json
import os

ARQUIVO_PREFERENCIAS = "preferencias.json"

PADRAO = {
    # Aparencia
    "tema": "claro",                 # claro | escuro | alto_contraste
    "tamanho": "normal",             # normal | grande | muito_grande
    "mostrar_emoji": True,
    "colunas": "auto",               # colunas da grade: "auto" ou 5 a 10

    # Sugestoes
    "quantidade_sugestoes": 3,       # 1 a 3

    # Voz
    "voz_velocidade": "normal",      # lenta | normal | rapida
    "voz_volume": 100,               # 0 a 100
    "eco_simbolo": False,            # fala o nome do simbolo ao tocar

    # Acesso
    "varredura": False,              # destaca opcoes em sequencia
    "varredura_intervalo": 1.5,      # segundos em cada opcao
    "permanencia": False,            # aciona ao parar o mouse em cima
    "permanencia_tempo": 1.5,        # segundos parado para acionar

    # Privacidade
    "gravar_uso": False,             # grava frases confirmadas para retreinar
}

# Limites de cada valor numerico: (minimo, maximo)
LIMITES = {
    "colunas": (5, 10),
    "quantidade_sugestoes": (1, 3),
    "voz_volume": (0, 100),
    "varredura_intervalo": (0.5, 5.0),
    "permanencia_tempo": (0.5, 5.0),
}

OPCOES = {
    "tema": ["claro", "escuro", "alto_contraste"],
    "tamanho": ["normal", "grande", "muito_grande"],
    "voz_velocidade": ["lenta", "normal", "rapida"],
}


def validar(preferencias):
    """
    Devolve uma copia das preferencias com valores validos: chaves que
    faltam recebem o padrao; valores fora do esperado tambem.
    """
    resultado = dict(PADRAO)

    for chave, padrao in PADRAO.items():
        valor = preferencias.get(chave, padrao)

        if chave == "colunas":
            if valor == "auto":
                resultado[chave] = "auto"
            elif isinstance(valor, int) and not isinstance(valor, bool):
                resultado[chave] = min(max(valor, 5), 10)
            continue

        if isinstance(padrao, bool):
            resultado[chave] = valor if isinstance(valor, bool) else padrao
        elif chave in OPCOES:
            resultado[chave] = valor if valor in OPCOES[chave] else padrao
        elif chave in LIMITES:
            minimo, maximo = LIMITES[chave]
            try:
                valor = type(padrao)(valor)
            except (TypeError, ValueError):
                valor = padrao
            resultado[chave] = min(max(valor, minimo), maximo)

    return resultado


def carregar():
    """Le as preferencias salvas. Sem arquivo (ou arquivo com erro): padrao."""
    try:
        with open(ARQUIVO_PREFERENCIAS, encoding="utf-8") as arquivo:
            return validar(json.load(arquivo))
    except (OSError, ValueError):
        return dict(PADRAO)


def salvar(preferencias):
    """Grava as preferencias. Retorna True se deu certo."""
    temporario = ARQUIVO_PREFERENCIAS + ".tmp"
    try:
        with open(temporario, "w", encoding="utf-8") as arquivo:
            json.dump(validar(preferencias), arquivo, ensure_ascii=False,
                      indent=2)
        os.replace(temporario, ARQUIVO_PREFERENCIAS)   # troca de uma vez
        return True
    except OSError:
        return False
