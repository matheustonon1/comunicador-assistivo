"""
sugestoes.py

Transforma os simbolos tocados em frases sugeridas, usando a arvore de
decisao treinada. Usado pelo comunicador (comunicador.py) e pela avaliacao
(treinar_modelo.py).

Etapas, a cada toque:
  1. CONSULTA: a arvore e consultada com todos os simbolos tocados e,
     para tolerar um toque errado, tambem sem cada um deles.
  2. CONFERENCIA: para cada frase candidata, verifica quais simbolos
     tocados ela NAO explica. Ex.: "Quero a mamae." nao explica "fome".
     Uma negacao ("Nao quero comer.") so vale se a pessoa tocou em "nao".
  3. CHAMAMENTO: se o que sobrou e so "mamae" ou "papai", a pessoa esta
     chamando alguem: "Mamae, estou com fome. Quero comer."
  4. ORDEM: primeiro as frases que explicam todos os simbolos; depois as
     que vieram da consulta com todos os simbolos; depois a maior certeza.

Se nem a melhor frase explica todos os simbolos, ela vem marcada como
"incoerente" e o comunicador avisa a pessoa em vez de falar sozinho.
"""

import joblib
import pandas as pd

from vocabulario import (CHAMAMENTOS, FRASE_INCOMPLETA, exige_nao,
                         simbolos_da_frase)


ARQUIVO_MODELO = "modelo_arvore.joblib"
QUANTIDADE_SUGESTOES = 3
CERTEZA_MINIMA = 0.15       # frases abaixo disso nao entram como candidatas


def carregar_modelo():
    """Le o modelo treinado. Retorna (arvore, lista de simbolos)."""
    pacote = joblib.load(ARQUIVO_MODELO)
    return pacote["arvore"], pacote["simbolos"]


def montar_entrada(selecionados, simbolos):
    """
    Transforma os simbolos escolhidos em uma linha de atributos, igual as
    linhas do conjunto de dados: 1 = tocou, 0 = nao tocou.
    """
    linha = [1 if simbolo in selecionados else 0 for simbolo in simbolos]
    return pd.DataFrame([linha], columns=simbolos)


def consultar_arvore(arvore, simbolos, selecionados):
    """
    Pergunta para a arvore quais frases combinam com os simbolos.
    Retorna uma lista de pares (frase, certeza), da mais provavel para a
    menos provavel. A "certeza" e a proporcao de exemplos de treinamento
    daquela frase na folha da arvore em que a combinacao caiu.
    """
    if not selecionados:
        return []

    proporcoes = arvore.predict_proba(montar_entrada(selecionados, simbolos))[0]
    pares = [(frase, float(certeza))
             for frase, certeza in zip(arvore.classes_, proporcoes)
             if certeza >= CERTEZA_MINIMA]
    pares.sort(key=lambda par: par[1], reverse=True)
    return pares


def montar_chamamento(pessoas, frase):
    """'Mamae' + 'Estou com fome.' -> 'Mamae, estou com fome.'"""
    nomes = [CHAMAMENTOS[p] for p in pessoas]
    if len(nomes) == 1:
        vocativo = nomes[0]
    else:
        vocativo = ", ".join(nomes[:-1]) + " e " + nomes[-1].lower()
    return vocativo + ", " + frase[0].lower() + frase[1:]


def avaliar_candidata(frase, certeza, selecionados, consulta, ignorado):
    """
    Confere uma frase candidata contra os simbolos tocados e monta o
    dicionario da sugestao.
    """
    combinam = simbolos_da_frase(frase)
    sobram = [s for s in selecionados if s not in combinam]
    pessoas = [s for s in sobram if s in CHAMAMENTOS]
    outros = [s for s in sobram if s not in CHAMAMENTOS]

    texto = frase
    if pessoas and not outros and frase != FRASE_INCOMPLETA:
        texto = montar_chamamento(pessoas, frase)    # pessoas viram chamamento
        pessoas_chamadas = pessoas
    else:
        pessoas_chamadas = []
        outros = sobram                              # nada foi aproveitado

    # Negacao sem o simbolo "nao": o sentido seria o oposto
    faltam = ["nao"] if exige_nao(frase) and "nao" not in selecionados else []

    return {
        "texto": texto,              # frase mostrada e falada
        "frase": frase,              # frase da arvore (classe)
        "certeza": certeza,
        "coerente": len(outros) == 0 and len(faltam) == 0,
        "nao_usados": outros,        # simbolos tocados que a frase nao usa
        "faltam": faltam,            # simbolo exigido que nao foi tocado
        "chamados": pessoas_chamadas,
        "consulta": consulta,        # simbolos enviados para a arvore
        "ignorado": ignorado,        # simbolo retirado na consulta (ou None)
    }


def sugerir_frases(arvore, simbolos, selecionados):
    """
    Retorna as sugestoes (dicionarios, ver avaliar_candidata), da melhor
    para a pior. No maximo QUANTIDADE_SUGESTOES.
    """
    if not selecionados:
        return []

    # 1. Consulta com todos os simbolos e, se houver 2 ou mais, sem cada um
    consultas = [(list(selecionados), None)]
    if len(selecionados) >= 2:
        for retirado in selecionados:
            resto = [s for s in selecionados if s != retirado]
            consultas.append((resto, retirado))

    candidatas = {}
    for ordem, (consulta, retirado) in enumerate(consultas):
        for frase, certeza in consultar_arvore(arvore, simbolos, consulta):
            sugestao = avaliar_candidata(frase, certeza, selecionados,
                                         consulta, retirado)
            sugestao["ordem"] = 0 if ordem == 0 else 1
            chave = sugestao["texto"]
            if chave not in candidatas or \
                    melhor_que(sugestao, candidatas[chave]):
                candidatas[chave] = sugestao

    # 2. Coerentes primeiro, depois consulta completa, depois certeza
    lista = sorted(candidatas.values(), key=chave_de_ordem)
    return lista[:QUANTIDADE_SUGESTOES]


def chave_de_ordem(sugestao):
    return (not sugestao["coerente"], sugestao["ordem"], -sugestao["certeza"])


def melhor_que(a, b):
    return chave_de_ordem(a) < chave_de_ordem(b)


def explicar_decisao(arvore, simbolos, sugestao, nomes):
    """
    Percorre a arvore com os simbolos da consulta que gerou a sugestao e
    devolve um texto com as perguntas respondidas ate a folha.
    `nomes` traduz identificador -> texto do botao (ex.: cabeca -> cabeca).
    """
    consulta = sugestao["consulta"]
    estrutura = arvore.tree_
    no = 0
    respondidas_sim = []
    respondidas_nao = []

    # Enquanto o no atual for uma pergunta (tiver filhos)...
    while estrutura.children_left[no] != -1:
        simbolo = simbolos[estrutura.feature[no]]
        if simbolo in consulta:
            respondidas_sim.append(simbolo)
            no = estrutura.children_right[no]      # ramo "tocou"
        else:
            respondidas_nao.append(simbolo)
            no = estrutura.children_left[no]       # ramo "nao tocou"

    valores = estrutura.value[no][0]
    proporcoes = valores / valores.sum()

    linhas = []
    linhas.append("Símbolos usados na consulta: " +
                  ", ".join(nomes[s] for s in consulta))
    if sugestao["ignorado"]:
        linhas.append("(o símbolo '" + nomes[sugestao["ignorado"]] +
                      "' foi deixado de fora, como possível toque errado)")
    linhas.append("")
    linhas.append("A árvore fez " +
                  str(len(respondidas_sim) + len(respondidas_nao)) +
                  " perguntas do tipo \"a pessoa tocou no símbolo X?\"")
    linhas.append("")
    linhas.append("Respostas SIM (símbolos que decidiram o caminho):")
    for simbolo in respondidas_sim or []:
        linhas.append("   - tocou em '" + nomes[simbolo] + "'")
    if not respondidas_sim:
        linhas.append("   - nenhuma")
    linhas.append("")
    linhas.append("Respostas NÃO (" + str(len(respondidas_nao)) +
                  " símbolos conferidos e não tocados):")
    linhas.append("   " + (", ".join(nomes[s] for s in respondidas_nao)
                           or "nenhuma"))
    linhas.append("")
    linhas.append("Folha alcançada: " + str(int(estrutura.n_node_samples[no])) +
                  " exemplos de treinamento terminaram neste ponto.")
    for indice in proporcoes.argsort()[::-1]:
        if proporcoes[indice] > 0:
            linhas.append("   %3.0f%%  %s" % (100 * proporcoes[indice],
                                             arvore.classes_[indice]))

    linhas.append("")
    linhas.append("Conferência da frase:")
    if sugestao["chamados"]:
        linhas.append("   - '" + "', '".join(nomes[s] for s in
                                              sugestao["chamados"]) +
                      "' virou chamamento no início da frase")
    if sugestao["nao_usados"]:
        linhas.append("   - a frase NÃO usa: " +
                      ", ".join(nomes[s] for s in sugestao["nao_usados"]))
    if sugestao["faltam"]:
        linhas.append("   - a frase é uma negação, mas 'não' não foi tocado")
    if sugestao["coerente"]:
        linhas.append("   - a frase usa todos os símbolos tocados")

    return "\n".join(linhas)
