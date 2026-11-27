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

import json
import os
from types import SimpleNamespace

from vocabulario import (CHAMAMENTOS, FRASE_INCOMPLETA, exige_nao,
                         simbolos_da_frase)


ARQUIVO_MODELO = "modelo_arvore.joblib"       # modelo completo (scikit-learn)
ARQUIVO_MODELO_LEVE = "modelo_arvore.json"    # so a estrutura da arvore
QUANTIDADE_SUGESTOES = 3
CERTEZA_MINIMA = 0.15       # frases abaixo disso nao entram como candidatas


def exportar_arvore(arvore, simbolos, caminho=ARQUIVO_MODELO_LEVE):
    """
    Grava a estrutura da arvore treinada em JSON: para cada no, a pergunta
    (qual simbolo), os dois filhos e, nas folhas, a proporcao de cada frase.
    E tudo o que o comunicador precisa para sugerir frases, sem carregar o
    scikit-learn (que deixaria o programa mais pesado e lento para abrir).
    """
    t = arvore.tree_
    valores = []
    for no in range(t.node_count):
        linha = t.value[no][0]
        total = float(linha.sum())
        # guarda so as frases com proporcao maior que zero: [indice, proporcao]
        valores.append([[int(i), round(float(v) / total, 6)]
                        for i, v in enumerate(linha) if v > 0])

    dados = {
        "simbolos": list(simbolos),
        "classes": [str(c) for c in arvore.classes_],
        "esquerda": [int(x) for x in t.children_left],
        "direita": [int(x) for x in t.children_right],
        "pergunta": [int(x) for x in t.feature],
        "exemplos": [int(x) for x in t.n_node_samples],
        "valores": valores,
    }
    with open(caminho, "w", encoding="utf-8") as arquivo:
        json.dump(dados, arquivo, ensure_ascii=False, separators=(",", ":"))


class ArvoreExportada:
    """
    Arvore lida do JSON, com os mesmos nomes usados pelo scikit-learn
    (classes_ e tree_), para o resto do codigo funcionar igual.
    """

    def __init__(self, dados):
        quantidade = len(dados["classes"])
        valores = []
        for pares in dados["valores"]:
            linha = [0.0] * quantidade
            for indice, proporcao in pares:
                linha[indice] = proporcao
            valores.append([linha])

        self.classes_ = dados["classes"]
        self.tree_ = SimpleNamespace(
            children_left=dados["esquerda"],
            children_right=dados["direita"],
            feature=dados["pergunta"],
            n_node_samples=dados["exemplos"],
            value=valores,
            node_count=len(dados["esquerda"]),
        )


def carregar_modelo(pasta="."):
    """
    Le o modelo treinado. Retorna (arvore, lista de simbolos).
    Usa o JSON leve quando existe; senao, o modelo completo do scikit-learn.
    """
    leve = os.path.join(pasta, ARQUIVO_MODELO_LEVE)
    if os.path.exists(leve):
        with open(leve, encoding="utf-8") as arquivo:
            dados = json.load(arquivo)
        return ArvoreExportada(dados), dados["simbolos"]

    import joblib                       # so quando precisa do modelo completo
    pacote = joblib.load(os.path.join(pasta, ARQUIVO_MODELO))
    return pacote["arvore"], pacote["simbolos"]


def modelo_existe(pasta="."):
    return (os.path.exists(os.path.join(pasta, ARQUIVO_MODELO_LEVE)) or
            os.path.exists(os.path.join(pasta, ARQUIVO_MODELO)))


def chegar_na_folha(arvore, simbolos, selecionados):
    """
    Percorre a arvore do mesmo jeito que o scikit-learn faz no predict:
    em cada no, pergunta "a pessoa tocou no simbolo X?" e segue para a
    direita (tocou) ou para a esquerda (nao tocou), ate chegar numa folha.
    Retorna o numero da folha e a lista de perguntas feitas.

    Percorrer a estrutura direto (em vez de chamar predict_proba com uma
    tabela do pandas) deixa cada consulta muito mais rapida.
    """
    estrutura = arvore.tree_
    escolhidos = set(selecionados)
    no = 0
    perguntas = []               # (simbolo, tocou?)

    while estrutura.children_left[no] != -1:
        simbolo = simbolos[estrutura.feature[no]]
        tocou = simbolo in escolhidos
        perguntas.append((simbolo, tocou))
        no = estrutura.children_right[no] if tocou else estrutura.children_left[no]

    return no, perguntas


def consultar_arvore(arvore, simbolos, selecionados):
    """
    Pergunta para a arvore quais frases combinam com os simbolos.
    Retorna uma lista de pares (frase, certeza), da mais provavel para a
    menos provavel. A "certeza" e a proporcao de exemplos de treinamento
    daquela frase na folha da arvore em que a combinacao caiu (o mesmo
    valor que o predict_proba do scikit-learn devolve).
    """
    if not selecionados:
        return []

    folha, _ = chegar_na_folha(arvore, simbolos, selecionados)
    valores = arvore.tree_.value[folha][0]
    total = float(sum(valores))

    pares = [(frase, float(valor) / total)
             for frase, valor in zip(arvore.classes_, valores)
             if valor / total >= CERTEZA_MINIMA]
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
    no, perguntas = chegar_na_folha(arvore, simbolos, consulta)
    respondidas_sim = [simbolo for simbolo, tocou in perguntas if tocou]
    respondidas_nao = [simbolo for simbolo, tocou in perguntas if not tocou]

    valores = estrutura.value[no][0]
    total = float(sum(valores))
    proporcoes = [float(v) / total for v in valores]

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
    for indice in sorted(range(len(proporcoes)), key=lambda i: -proporcoes[i]):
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
