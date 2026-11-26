"""
gerar_dados.py

Cria o conjunto de dados do comunicador assistivo.

Cada linha do arquivo CSV e um EXEMPLO: uma combinacao de simbolos que a
pessoa tocou na tela.
  - ATRIBUTOS: uma coluna para cada simbolo (1 = tocou, 0 = nao tocou)
  - ROTULO   : a coluna "frase", com a frase que a pessoa queria dizer

Como nao existe uma base publica pronta para este problema, os exemplos
sao SIMULADOS a partir do vocabulario (arquivo vocabulario.py). Para o
modelo nao apenas decorar uma tabela, cada frase recebe varios exemplos
diferentes, imitando o uso real:
  - a pessoa pode pedir a mesma coisa de formas diferentes;
  - pode tocar ou nao nos simbolos opcionais ("eu", "quero", ...);
  - as vezes esquece um simbolo principal;
  - as vezes toca em um simbolo errado.

Uso:
    python gerar_dados.py
"""

import csv
import random

from vocabulario import FRASES, ids_dos_simbolos, conferir_vocabulario


ARQUIVO_DADOS = "dados_comunicador.csv"
ROTULO = "frase"

EXEMPLOS_POR_FRASE = 80        # quantos exemplos gerar para cada frase
PROB_OPCIONAL = 0.40           # chance de tocar em cada simbolo opcional
PROB_ESQUECER = 0.10           # chance de esquecer um simbolo principal
PROB_TOQUE_ERRADO = 0.12       # chance de tocar em um simbolo sem relacao
SEMENTE = 42                   # semente fixa: o arquivo sai sempre igual


def gerar_exemplo(frase, numero, todos_simbolos):
    """
    Gera uma combinacao de simbolos para a frase informada.
    Retorna um conjunto (set) com os identificadores dos simbolos tocados.
    """
    # 1. Escolhe uma das formas de pedir a frase. As formas se revezam
    #    (0, 1, 2, 0, 1, 2, ...) para todas terem a mesma quantidade.
    formas = frase["formas"]
    forma = formas[numero % len(formas)]
    tocados = set(forma)

    # 2. As vezes a pessoa esquece um dos simbolos principais
    #    (so quando a forma tem dois ou mais simbolos)
    if len(forma) >= 2 and random.random() < PROB_ESQUECER:
        tocados.discard(random.choice(forma))

    # 3. Simbolos opcionais: cada um pode ou nao ser tocado
    for simbolo in frase["opcionais"]:
        if random.random() < PROB_OPCIONAL:
            tocados.add(simbolo)

    # 4. As vezes a pessoa toca em um simbolo que nao tem relacao
    if random.random() < PROB_TOQUE_ERRADO:
        tocados.add(random.choice(todos_simbolos))

    return tocados


def gerar_conjunto_de_dados():
    """
    Gera todos os exemplos. Retorna uma lista de dicionarios, um por linha.
    """
    todos_simbolos = ids_dos_simbolos()
    linhas = []

    for frase in FRASES:
        for numero in range(EXEMPLOS_POR_FRASE):
            tocados = gerar_exemplo(frase, numero, todos_simbolos)

            linha = {}
            for simbolo in todos_simbolos:
                linha[simbolo] = 1 if simbolo in tocados else 0
            linha[ROTULO] = frase["texto"]

            linhas.append(linha)

    # Embaralha para as frases nao ficarem em blocos no arquivo
    random.shuffle(linhas)
    return linhas


def salvar_csv(linhas, nome_arquivo):
    """Grava os exemplos no arquivo CSV."""
    colunas = ids_dos_simbolos() + [ROTULO]

    # utf-8-sig: o Excel abre o arquivo com os acentos corretos
    with open(nome_arquivo, "w", encoding="utf-8-sig", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=colunas)
        escritor.writeheader()
        escritor.writerows(linhas)


def main():
    problemas = conferir_vocabulario()
    if problemas:
        print("Corrija o arquivo vocabulario.py antes de gerar os dados:")
        for problema in problemas:
            print(" -", problema)
        return

    random.seed(SEMENTE)
    linhas = gerar_conjunto_de_dados()
    salvar_csv(linhas, ARQUIVO_DADOS)

    simbolos = ids_dos_simbolos()
    combinacoes = set()
    total_tocados = 0
    for linha in linhas:
        tocados = tuple(s for s in simbolos if linha[s] == 1)
        combinacoes.add(tocados)
        total_tocados += len(tocados)

    print("=" * 60)
    print("CONJUNTO DE DADOS GERADO")
    print("=" * 60)
    print("Arquivo                     :", ARQUIVO_DADOS)
    print("Exemplos (linhas)           :", len(linhas))
    print("Atributos (simbolos)        :", len(simbolos))
    print("Classes (frases)            :", len(FRASES))
    print("Exemplos por frase          :", EXEMPLOS_POR_FRASE)
    print("Combinacoes diferentes      :", len(combinacoes))
    print("Media de simbolos por linha :",
          round(total_tocados / len(linhas), 2))


if __name__ == "__main__":
    main()
