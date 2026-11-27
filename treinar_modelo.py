"""
treinar_modelo.py

Treina e avalia a ARVORE DE DECISAO do comunicador assistivo.

Segue o ciclo de aprendizado supervisionado visto na disciplina:
  1. ler e compreender os dados
  2. definir atributos (simbolos) e rotulo (frase)
  3. separar treinamento e teste
  4. treinar o modelo
  5. avaliar com os dados de teste
  6. interpretar o modelo e suas limitacoes

Saidas:
  - modelo_arvore.joblib            modelo treinado (usado por comunicador.py)
  - resultados/relatorio.txt        numeros da avaliacao
  - resultados/*.png                graficos para a apresentacao
  - resultados/regras_arvore.txt    a arvore inteira em forma de regras

Uso:
    python gerar_dados.py       (apenas na primeira vez)
    python treinar_modelo.py
"""

import os
import textwrap

import joblib
import matplotlib
matplotlib.use("Agg")           # apenas grava os graficos em arquivo
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from sklearn.metrics import (accuracy_score, classification_report,
                             confusion_matrix, top_k_accuracy_score)
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier, export_text

from sugestoes import (ARQUIVO_MODELO_LEVE, consultar_arvore,
                       exportar_arvore, sugerir_frases)
from vocabulario import FRASE_INCOMPLETA, simbolos_da_frase


ARQUIVO_DADOS = "dados_comunicador.csv"
ARQUIVO_USO = "exemplos_uso.csv"        # exemplos gravados pelo comunicador
ARQUIVO_MODELO = "modelo_arvore.joblib"
PASTA_RESULTADOS = "resultados"
ROTULO = "frase"

# ----- Configuracao do experimento -----
PROPORCAO_TESTE = 0.30      # 30% dos exemplos ficam reservados para teste
SEMENTE = 42

# ----- Configuracao da arvore de decisao -----
CRITERIO = "entropy"        # escolhe a pergunta com maior ganho de informacao
PROFUNDIDADE_MAXIMA = None  # None = sem limite (ver grafico de profundidade)
MINIMO_POR_FOLHA = 3        # cada folha precisa de pelo menos 3 exemplos


def ler_dados():
    """
    Le o conjunto de dados. Se existirem exemplos gravados durante o uso do
    comunicador (exemplos_uso.csv), eles sao acrescentados.
    """
    dados = pd.read_csv(ARQUIVO_DADOS, encoding="utf-8-sig")
    exemplos_de_uso = 0

    if os.path.exists(ARQUIVO_USO):
        uso = pd.read_csv(ARQUIVO_USO, encoding="utf-8-sig")
        uso = uso[dados.columns]            # mesma ordem de colunas
        exemplos_de_uso = len(uso)
        dados = pd.concat([dados, uso], ignore_index=True)

    return dados, exemplos_de_uso


def criar_arvore(profundidade=PROFUNDIDADE_MAXIMA):
    """Cria uma arvore de decisao com a configuracao do projeto."""
    return DecisionTreeClassifier(
        criterion=CRITERIO,
        max_depth=profundidade,
        min_samples_leaf=MINIMO_POR_FOLHA,
        random_state=SEMENTE,
    )


def marcar_combinacoes_ineditas(x_treino, x_teste):
    """
    Indica, para cada exemplo de teste, se aquela combinacao de simbolos
    NAO apareceu nenhuma vez no treinamento. Essas sao as situacoes em que
    o modelo realmente precisa generalizar.
    """
    vistas = set(tuple(linha) for linha in x_treino.values)
    return np.array([tuple(linha) not in vistas for linha in x_teste.values])


def experimento_profundidade(x_treino, y_treino, x_teste, y_teste):
    """
    Treina arvores com profundidades diferentes para observar underfitting
    (arvore rasa demais) e escolher a profundidade. Grava o grafico.
    """
    profundidades = [2, 5, 10, 15, 20, 25, 30, 35, 40, 45]
    acertos_treino = []
    acertos_teste = []

    for profundidade in profundidades:
        arvore = criar_arvore(profundidade)
        arvore.fit(x_treino, y_treino)
        acertos_treino.append(arvore.score(x_treino, y_treino))
        acertos_teste.append(arvore.score(x_teste, y_teste))

    plt.figure(figsize=(8, 4.5))
    plt.plot(profundidades, acertos_treino, marker="o", label="Treinamento")
    plt.plot(profundidades, acertos_teste, marker="s", label="Teste")
    plt.xlabel("Profundidade máxima da árvore")
    plt.ylabel("Acurácia")
    plt.ylim(0, 1.05)
    plt.title("Acurácia conforme a profundidade da árvore")
    plt.grid(alpha=0.3)
    plt.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(PASTA_RESULTADOS, "acuracia_por_profundidade.png"),
                dpi=150)
    plt.close()

    return profundidades, acertos_treino, acertos_teste


def grafico_matriz_confusao(y_teste, previsoes, classes):
    """Grava a matriz de confusao (linhas = frase correta)."""
    matriz = confusion_matrix(y_teste, previsoes, labels=classes)
    nomes = [c if len(c) <= 30 else c[:28] + "..." for c in classes]

    plt.figure(figsize=(15, 13))
    plt.imshow(matriz, cmap="Blues")
    plt.colorbar(fraction=0.03, label="Quantidade de exemplos de teste")
    plt.xticks(range(len(classes)), nomes, rotation=90, fontsize=7)
    plt.yticks(range(len(classes)), nomes, fontsize=7)
    plt.xlabel("Frase sugerida pela árvore")
    plt.ylabel("Frase correta")
    plt.title("Matriz de confusão (dados de teste)")
    plt.tight_layout()
    plt.savefig(os.path.join(PASTA_RESULTADOS, "matriz_confusao.png"), dpi=150)
    plt.close()

    return matriz


def listar_principais_confusoes(matriz, classes, quantidade=10):
    """Retorna as trocas de frase mais frequentes nos dados de teste."""
    trocas = []

    for i in range(len(classes)):
        for j in range(len(classes)):
            if i != j and matriz[i, j] > 0:
                trocas.append((int(matriz[i, j]), classes[i], classes[j]))

    trocas.sort(reverse=True)
    return trocas[:quantidade]


def grafico_importancia(arvore, simbolos, quantidade=15):
    """Grava o grafico com os simbolos mais importantes para a arvore."""
    importancias = pd.Series(arvore.feature_importances_, index=simbolos)
    importancias = importancias.sort_values(ascending=False)
    maiores = importancias.head(quantidade)[::-1]

    plt.figure(figsize=(8, 5))
    plt.barh(maiores.index, maiores.values, color="#4C8BF5")
    plt.xlabel("Importância (redução da entropia)")
    plt.title("Símbolos mais importantes para a árvore de decisão")
    plt.tight_layout()
    plt.savefig(os.path.join(PASTA_RESULTADOS, "importancia_simbolos.png"),
                dpi=150)
    plt.close()

    return importancias


def gravar_arvore(arvore, simbolos, niveis=4):
    """
    Grava a arvore em duas formas:
      - regras_arvore.txt : a arvore inteira, em texto
      - arvore_inicio.png : desenho das primeiras perguntas (a arvore
                            inteira nao cabe de forma legivel em uma imagem)
    """
    regras = export_text(arvore, feature_names=list(simbolos), max_depth=100)
    caminho = os.path.join(PASTA_RESULTADOS, "regras_arvore.txt")
    with open(caminho, "w", encoding="utf-8") as arquivo:
        arquivo.write("Leitura: 'simbolo <= 0.50' significa NAO tocou;\n")
        arquivo.write("         'simbolo >  0.50' significa tocou.\n\n")
        arquivo.write(regras)

    estrutura = arvore.tree_
    figura, eixo = plt.subplots(figsize=(18, 8.5))
    eixo.axis("off")
    eixo.set_xlim(0, 1)
    eixo.set_ylim(-0.08, 1.05)

    def desenhar_no(no, nivel, x_min, x_max):
        """Desenha um no e, se for uma pergunta, os dois ramos abaixo."""
        x = (x_min + x_max) / 2
        y = 1 - nivel / niveis
        eh_folha = estrutura.children_left[no] == -1

        if eh_folha:
            frase = arvore.classes_[np.argmax(estrutura.value[no][0])]
            texto = textwrap.fill(frase, 15)
            cor = "#C8E6C9"                      # verde: frase sugerida
        elif nivel == niveis:
            texto = "continua...\n(" + str(estrutura.n_node_samples[no]) + \
                    " exemplos)"
            cor = "#E0E0E0"                      # cinza: arvore continua
        else:
            texto = "Tocou em\n'" + simbolos[estrutura.feature[no]] + "'?"
            cor = "#BBDEFB"                      # azul: pergunta

        eixo.text(x, y, texto, ha="center", va="center", fontsize=8,
                  bbox=dict(boxstyle="round,pad=0.4", facecolor=cor,
                            edgecolor="#455A64"), zorder=3)

        if eh_folha or nivel == niveis:
            return

        # Ramo da esquerda = NAO tocou; ramo da direita = tocou (SIM)
        ramos = [(estrutura.children_left[no], x_min, x, "não"),
                 (estrutura.children_right[no], x, x_max, "sim")]

        for filho, filho_min, filho_max, resposta in ramos:
            x_filho = (filho_min + filho_max) / 2
            y_filho = 1 - (nivel + 1) / niveis
            eixo.plot([x, x_filho], [y, y_filho], color="#455A64",
                      linewidth=1, zorder=1)
            eixo.text((x + x_filho) / 2, (y + y_filho) / 2, resposta,
                      ha="center", va="center", fontsize=8, color="#B71C1C",
                      bbox=dict(facecolor="white", edgecolor="none", pad=1),
                      zorder=2)
            desenhar_no(filho, nivel + 1, filho_min, filho_max)

    desenhar_no(0, 0, 0, 1)
    eixo.set_title("Primeiras perguntas da árvore de decisão "
                   "(azul = pergunta, verde = frase sugerida)")
    figura.tight_layout()
    figura.savefig(os.path.join(PASTA_RESULTADOS, "arvore_inicio.png"),
                   dpi=150)
    plt.close(figura)


def avaliar_sistema(arvore, simbolos, x_teste, y_teste):
    """
    Avalia o SISTEMA COMPLETO (arvore + conferencia de sugestoes.py) nos
    mesmos dados de teste. Retorna a lista de frases previstas.
    """
    previstas = []
    for linha in x_teste.values:
        selecionados = [s for s, v in zip(simbolos, linha) if v == 1]
        sugestoes = sugerir_frases(arvore, simbolos, selecionados)
        previstas.append(sugestoes[0]["frase"] if sugestoes
                         else FRASE_INCOMPLETA)
    return np.array(previstas)


def avaliar_pares(arvore, simbolos):
    """
    Testa TODAS as combinacoes de 2 simbolos (inclusive as sem sentido) e
    conta em quantas a primeira frase deixa de usar um simbolo tocado.
      - arvore sozinha: sugere a frase mesmo assim, sem avisar
      - sistema completo: so fala sozinho se a frase usar todos os
        simbolos; se nao, avisa a pessoa
    """
    pares = 0
    ignora_sem_aviso = 0       # arvore sozinha
    sistema_coerente = 0
    sistema_avisa = 0

    for i in range(len(simbolos)):
        for j in range(i + 1, len(simbolos)):
            selecionados = [simbolos[i], simbolos[j]]
            pares += 1

            frase = consultar_arvore(arvore, simbolos, selecionados)[0][0]
            if set(selecionados) - simbolos_da_frase(frase):
                ignora_sem_aviso += 1

            if sugerir_frases(arvore, simbolos, selecionados)[0]["coerente"]:
                sistema_coerente += 1
            else:
                sistema_avisa += 1

    return pares, ignora_sem_aviso, sistema_coerente, sistema_avisa


def main():
    os.makedirs(PASTA_RESULTADOS, exist_ok=True)
    relatorio = []

    def registrar(texto=""):
        """Mostra na tela e guarda para o arquivo de relatorio."""
        print(texto)
        relatorio.append(texto)

    # ------------------------------------------------------------------
    # 1 e 2. Ler os dados, definir atributos e rotulo
    # ------------------------------------------------------------------
    dados, exemplos_de_uso = ler_dados()
    simbolos = [coluna for coluna in dados.columns if coluna != ROTULO]
    x = dados[simbolos]
    y = dados[ROTULO]

    registrar("=" * 64)
    registrar("1. CONJUNTO DE DADOS")
    registrar("=" * 64)
    registrar("Exemplos (linhas)        : " + str(len(dados)))
    registrar("  vindos do uso real     : " + str(exemplos_de_uso))
    registrar("Atributos (simbolos)     : " + str(len(simbolos)))
    registrar("Rotulo                   : " + ROTULO)
    registrar("Classes (frases)         : " + str(y.nunique()))
    registrar("Valores ausentes         : " + str(int(dados.isna().sum().sum())))
    registrar("Exemplos por classe      : de " + str(y.value_counts().min()) +
              " a " + str(y.value_counts().max()))

    # ------------------------------------------------------------------
    # 3. Separar treinamento e teste
    #    stratify=y mantem a mesma proporcao de cada frase nas duas partes
    # ------------------------------------------------------------------
    x_treino, x_teste, y_treino, y_teste = train_test_split(
        x, y, test_size=PROPORCAO_TESTE, random_state=SEMENTE, stratify=y)

    registrar()
    registrar("=" * 64)
    registrar("2. SEPARACAO TREINAMENTO / TESTE")
    registrar("=" * 64)
    registrar("Exemplos de treinamento  : " + str(len(x_treino)))
    registrar("Exemplos de teste        : " + str(len(x_teste)))

    # ------------------------------------------------------------------
    # Experimento: qual profundidade a arvore precisa ter?
    # ------------------------------------------------------------------
    profundidades, acertos_treino, acertos_teste = experimento_profundidade(
        x_treino, y_treino, x_teste, y_teste)

    registrar()
    registrar("=" * 64)
    registrar("3. EXPERIMENTO: PROFUNDIDADE DA ARVORE")
    registrar("=" * 64)
    registrar("Profundidade   Acuracia treino   Acuracia teste")
    for profundidade, treino, teste in zip(profundidades, acertos_treino,
                                           acertos_teste):
        registrar(str(profundidade).rjust(12) +
                  ("%.1f%%" % (100 * treino)).rjust(18) +
                  ("%.1f%%" % (100 * teste)).rjust(17))

    # ------------------------------------------------------------------
    # 4. Treinar o modelo final
    # ------------------------------------------------------------------
    arvore = criar_arvore()
    arvore.fit(x_treino, y_treino)
    classes = list(arvore.classes_)

    registrar()
    registrar("=" * 64)
    registrar("4. ARVORE TREINADA")
    registrar("=" * 64)
    registrar("Criterio                 : " + CRITERIO)
    registrar("Minimo de exemplos/folha : " + str(MINIMO_POR_FOLHA))
    registrar("Profundidade             : " + str(arvore.get_depth()))
    registrar("Numero de folhas         : " + str(arvore.get_n_leaves()))
    registrar("Numero de nos            : " + str(arvore.tree_.node_count))

    # ------------------------------------------------------------------
    # 5. Avaliar com os dados de teste
    # ------------------------------------------------------------------
    previsoes = arvore.predict(x_teste)
    probabilidades = arvore.predict_proba(x_teste)

    acuracia_treino = arvore.score(x_treino, y_treino)
    acuracia_teste = accuracy_score(y_teste, previsoes)
    acuracia_top3 = top_k_accuracy_score(y_teste, probabilidades, k=3,
                                         labels=classes)

    ineditas = marcar_combinacoes_ineditas(x_treino, x_teste)
    acuracia_ineditas = accuracy_score(y_teste[ineditas], previsoes[ineditas])
    acuracia_vistas = accuracy_score(y_teste[~ineditas], previsoes[~ineditas])

    registrar()
    registrar("=" * 64)
    registrar("5. AVALIACAO")
    registrar("=" * 64)
    registrar("Acuracia no treinamento              : %.1f%%"
              % (100 * acuracia_treino))
    registrar("Acuracia no teste                    : %.1f%%"
              % (100 * acuracia_teste))
    registrar("Frase correta entre as 3 sugestoes   : %.1f%%"
              % (100 * acuracia_top3))
    registrar()
    registrar("Dos " + str(len(x_teste)) + " exemplos de teste:")
    registrar("  " + str(int((~ineditas).sum())).rjust(4) +
              " sao combinacoes que tambem aparecem no treinamento"
              " -> acuracia %.1f%%" % (100 * acuracia_vistas))
    registrar("  " + str(int(ineditas.sum())).rjust(4) +
              " sao combinacoes INEDITAS (nunca vistas no treino) "
              " -> acuracia %.1f%%" % (100 * acuracia_ineditas))

    matriz = grafico_matriz_confusao(y_teste, previsoes, classes)

    registrar()
    registrar("Principais confusoes no teste (frase correta -> sugerida):")
    for quantidade, correta, sugerida in listar_principais_confusoes(
            matriz, classes):
        registrar("  " + str(quantidade).rjust(2) + "x  " + correta +
                  "  ->  " + sugerida)

    # ------------------------------------------------------------------
    # 6. Interpretar o modelo
    # ------------------------------------------------------------------
    importancias = grafico_importancia(arvore, simbolos)
    gravar_arvore(arvore, simbolos)

    registrar()
    registrar("=" * 64)
    registrar("6. INTERPRETACAO")
    registrar("=" * 64)
    registrar("Primeira pergunta da arvore (raiz): a pessoa tocou em '" +
              simbolos[arvore.tree_.feature[0]] + "'?")
    registrar("Simbolos mais importantes:")
    for simbolo, valor in importancias.head(8).items():
        registrar("  " + simbolo.ljust(12) + "%.3f" % valor)
    sem_uso = [s for s, v in importancias.items() if v == 0]
    registrar("Simbolos que a arvore nunca consulta: " +
              (", ".join(sem_uso) if sem_uso else "nenhum"))

    # ------------------------------------------------------------------
    # 7. Sistema completo: arvore + conferencia das sugestoes
    # ------------------------------------------------------------------
    previstas_sistema = avaliar_sistema(arvore, simbolos, x_teste, y_teste)
    acuracia_sistema = accuracy_score(y_teste, previstas_sistema)
    acuracia_sistema_ineditas = accuracy_score(y_teste[ineditas],
                                               previstas_sistema[ineditas])
    pares, ignora, coerente, avisa = avaliar_pares(arvore, simbolos)

    registrar()
    registrar("=" * 64)
    registrar("7. SISTEMA COMPLETO (arvore + conferencia das frases)")
    registrar("=" * 64)
    registrar("Acuracia no teste                    : %.1f%%"
              % (100 * acuracia_sistema))
    registrar("Acuracia nas combinacoes ineditas    : %.1f%%"
              % (100 * acuracia_sistema_ineditas))
    registrar()
    registrar("Todas as " + str(pares) + " combinacoes de 2 simbolos:")
    registrar("  Arvore sozinha: em " + str(ignora) + " a frase ignora um "
              "simbolo tocado, sem avisar")
    registrar("  Sistema       : " + str(coerente) + " com frase que usa os "
              "dois simbolos; " + str(avisa) + " com aviso de combinacao "
              "incomum")

    registrar()
    registrar("=" * 64)
    registrar("DESEMPENHO POR FRASE (dados de teste)")
    registrar("=" * 64)
    registrar(classification_report(y_teste, previsoes, zero_division=0,
                                    digits=2))

    # ------------------------------------------------------------------
    # Gravar o modelo e o relatorio
    # ------------------------------------------------------------------
    joblib.dump({"arvore": arvore, "simbolos": simbolos}, ARQUIVO_MODELO)
    exportar_arvore(arvore, simbolos)       # versao leve usada pelo comunicador

    caminho_relatorio = os.path.join(PASTA_RESULTADOS, "relatorio.txt")
    with open(caminho_relatorio, "w", encoding="utf-8") as arquivo:
        arquivo.write("\n".join(relatorio))

    print("Modelo gravado em   :", ARQUIVO_MODELO, "e", ARQUIVO_MODELO_LEVE)
    print("Relatorio e graficos:", PASTA_RESULTADOS + os.sep)


if __name__ == "__main__":
    main()
