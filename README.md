# Comunicador Assistivo por Símbolos com Árvore de Decisão

Trabalho final de Inteligência Artificial (Engenharia de Computação, UNIPINHAL).
Alunos: Matheus Tonon dos Reis e Pablo Aragão Amaral Almeida.

A pessoa toca em símbolos na tela. Uma árvore de decisão analisa a combinação
e sugere a frase mais provável. O programa confere se a frase faz sentido com
os símbolos tocados e lê a frase em voz alta.

## Como abrir sem o VS Code

**Versão pronta (não precisa de Python).** Baixe o
[Comunicador-Windows.zip](https://github.com/matheustonon1/comunicador-assistivo/releases/latest/download/Comunicador-Windows.zip),
descompacte e dê dois cliques em `Comunicador.exe`. Se o Windows avisar que
"protegeu o computador", clique em "Mais informações" e em "Executar assim
mesmo": o aviso aparece porque o programa não tem assinatura digital paga.

Esse .zip é gerado sozinho pelo GitHub Actions
(`.github/workflows/gerar-windows.yml`) a cada atualização do código: ele
treina a árvore, empacota o programa com o PyInstaller, testa o `.exe` com
`Comunicador.exe --verificar` (modelo, sugestão, interface e voz) e publica
na página de Releases.

**Pelo código, com dois cliques.** Com o Python instalado, dê dois cliques em
`Abrir comunicador.bat`. Na primeira vez ele cria um ambiente só para o
projeto (`.venv`) e instala as bibliotecas; depois, abre direto.

## Como executar pelo terminal

Precisa de Python 3.9 ou mais novo. No terminal do VS Code, dentro desta pasta:

```
pip install -r requirements.txt
python gerar_dados.py
python treinar_modelo.py
python comunicador.py
```

Os dois primeiros programas só precisam ser executados de novo quando o
vocabulário mudar.

## Arquivos

| Arquivo | O que faz |
|---|---|
| `vocabulario.py` | Lista dos 45 símbolos e das 46 frases. É o único arquivo a editar para mudar o vocabulário. |
| `gerar_dados.py` | Cria `dados_comunicador.csv`: 3.760 exemplos, 80 por classe. |
| `treinar_modelo.py` | Separa treino e teste, treina a árvore, avalia e grava o modelo e os gráficos. |
| `sugestoes.py` | Consulta a árvore e confere se cada frase sugerida faz sentido. |
| `comunicador.py` | Interface gráfica (Tkinter): grade de símbolos, sugestões, explicação, ajuda e tela de preferências. |
| `voz.py` | Lê as frases em voz alta, numa thread separada, sem internet. |
| `temas.py` | Cores dos temas claro, escuro e alto contraste, com a conferência de contraste da WCAG. |
| `preferencias.py` | Valores padrão, leitura e gravação de `preferencias.json`. |
| `modelo_arvore.json` | A árvore treinada, exportada só com a estrutura (perguntas, filhos e proporções das folhas). O comunicador usa este arquivo e não precisa carregar o scikit-learn. |
| `Abrir comunicador.bat` | Abre o programa com dois cliques no Windows. |
| `.github/workflows/gerar-windows.yml` | Gera, testa e publica o `.exe` para Windows. |
| `dados_comunicador.csv` | Conjunto de dados. Uma coluna 0/1 por símbolo e a coluna `frase` (rótulo). |
| `resultados/` | `relatorio.txt`, gráficos e `regras_arvore.txt` (a árvore inteira em texto). |

## Acessibilidade

A interface segue as diretrizes da WCAG 2.1 (nível AA) no que se aplica a um
programa de computador:

| Recurso | Para quem ajuda | Critério WCAG |
|---|---|---|
| Teclado completo: setas na grade, Enter ou Espaço acionam, atalhos (F1 lista todos) | Quem não usa mouse | 2.1.1 Teclado |
| Contorno de foco grosso e colorido no botão atual | Quem navega pelo teclado | 2.4.7 Foco visível |
| Contraste de no mínimo 4,5:1 no texto e 3:1 nos contornos, nos três temas (`python temas.py` confere) | Baixa visão | 1.4.3 e 1.4.11 |
| Temas claro, escuro e alto contraste | Baixa visão, sensibilidade à luz | 1.4.3 e 1.4.6 |
| Três tamanhos de letra e botões; a grade escolhe as colunas sozinha para tudo caber na tela | Baixa visão, coordenação motora fina | 1.4.4 e 2.5.5 |
| Símbolo escolhido muda de cor **e** fica afundado com borda grossa; categorias também aparecem escritas | Daltonismo | 1.4.1 Uso de cor |
| Varredura: as opções são destacadas em sequência e a pessoa escolhe com uma única tecla (Espaço ou Enter) | Quem usa um acionador (um botão só) | 2.1.1 Teclado |
| Acionamento por permanência: parar o mouse sobre o botão o aciona | Quem usa mouse de cabeça ou de olhar, ou tem tremor | 2.5.1 e 2.5.2 |
| Eco: o computador fala o nome do símbolo tocado | Quem não lê ou tem baixa visão | — |
| Frases recentes para repetir com um toque | Todos, menos esforço | — |
| FALAR bloqueado em combinação incomum; a pessoa sempre confirma | Evita falar uma frase errada | 3.3.4 Prevenção de erros |

**Atalhos de teclado**

| Tecla | Ação |
|---|---|
| Setas | Andar pela grade de símbolos |
| Enter ou Espaço | Acionar o botão em foco |
| 1, 2, 3 | Falar a 1ª, 2ª ou 3ª sugestão |
| Ctrl + Enter | Falar a melhor sugestão |
| Backspace | Apagar o último símbolo |
| Esc | Limpar tudo (ou fechar uma janela) |
| F6 | Pular entre a barra, a grade e as sugestões |
| F1 | Ajuda |
| F2 | Preferências |

**Preferências (F2).** Tema, tamanho, figuras, colunas, quantidade de
sugestões, velocidade e volume da voz, eco, varredura (e o tempo em cada
opção), permanência (e o tempo parado) e a gravação do uso para retreinar.
Ficam salvas em `preferencias.json`, na pasta do programa. Para voltar ao
padrão, use "Restaurar padrões" ou apague esse arquivo.

**Limitação conhecida.** O Tkinter tem suporte fraco a leitores de tela como
o NVDA. Por isso o programa fala o que é tocado (eco) e as frases, mas não
substitui um leitor de tela. Em telas pequenas (1366 × 768), o tamanho "Muito
grande" deixa as letras dos símbolos menores para tudo caber; nesse caso,
desligar as figuras nas preferências ajuda.

## Desempenho

- A sugestão percorre a árvore direto na estrutura do scikit-learn, sem
  montar uma tabela do pandas a cada toque: caiu de cerca de 3 ms para
  0,1 ms por toque, com o mesmo resultado do `predict_proba` (conferido nos
  3.760 exemplos).
- O comunicador lê a árvore de `modelo_arvore.json` (30 KB) em vez do modelo
  completo do scikit-learn: o programa abre sem importar o scikit-learn e o
  `.exe` fica bem menor. As sugestões são idênticas (conferido nos 3.760
  exemplos e nas 990 combinações de dois símbolos).
- Cada emoji é desenhado uma vez só e reaproveitado ao trocar de tema ou de
  tamanho.
- Todos os símbolos usam uma única fonte compartilhada: ajustar o tamanho
  da letra muda todos os botões de uma vez.
- A voz roda numa thread separada, com fila: a tela nunca trava enquanto o
  computador fala.

## Como o problema foi modelado

- **Exemplo (linha):** uma combinação de símbolos tocados.
- **Atributos:** 45 colunas, uma por símbolo (1 = tocou, 0 = não tocou).
- **Rótulo:** a frase que a pessoa queria dizer. São 47 classes: 46 frases e
  a classe "mensagem incompleta".
- **Modelo:** `DecisionTreeClassifier` do scikit-learn, critério de entropia
  (ganho de informação), mínimo de 3 exemplos por folha.
- **Avaliação:** 70% treino e 30% teste, divisão estratificada.

Os dados são **simulados**. Para cada frase, `gerar_dados.py` cria exemplos
variados: formas diferentes de pedir a mesma coisa, símbolos opcionais
("eu", "quero"), 10% de chance de esquecer um símbolo principal e 12% de
chance de um toque errado. A semente é fixa, então o arquivo sai sempre igual.

## Conferência das frases (`sugestoes.py`)

A árvore de decisão sempre escolhe alguma frase, mesmo para combinações sem
sentido, porque só olha os símbolos das perguntas que fez. Por exemplo, em
"eu + papai + mamãe" ela olhava só "mamãe" e respondia "Quero a mamãe". Por
isso, a cada toque o programa:

1. Consulta a árvore com todos os símbolos e também sem cada um deles, para
   tolerar um toque errado.
2. Confere se a frase usa todos os símbolos tocados, com base na lista de
   símbolos de cada frase em `vocabulario.py`.
3. Transforma "mamãe" ou "papai" que sobraram em chamamento:
   "mamãe + fome" vira "Mamãe, estou com fome. Quero comer."
4. Só sugere uma negação ("Não quero comer.") se o símbolo "não" foi tocado.

Se nenhuma frase usa todos os símbolos, aparece o aviso "Combinação incomum" e
o botão FALAR fica bloqueado. A pessoa ainda pode tocar numa sugestão para
confirmar. Também foi criada a frase "Quero a mamãe e o papai."

## Resultados obtidos

| Medida | Valor |
|---|---|
| Acurácia no treinamento | 95,0% |
| Acurácia no teste (1.128 exemplos) | 95,3% |
| Frase correta entre as 3 sugestões | 95,8% |
| Teste, combinações que também estão no treino (1.008) | 98,2% |
| Teste, combinações inéditas (120) | 70,8% |
| Sistema completo (árvore + conferência), teste | 95,2% |
| Profundidade da árvore | 43 |
| Folhas | 170 |

Combinações de 2 símbolos (todas as 990):

| | Resultado |
|---|---|
| Árvore sozinha | em 868 a frase ignora um dos símbolos, sem avisar |
| Com a conferência | 201 recebem uma frase que usa os dois; 789 recebem aviso |

A conferência não aumenta a acurácia, mas impede que o programa fale sozinho
uma frase que não combina com o que foi tocado. Os números completos estão em
`resultados/relatorio.txt`.

## Pontos para explicar na apresentação

**Por que a árvore é tão profunda (43 níveis)?**
Cada pergunta da árvore é do tipo "tocou no símbolo X?", com resposta sim ou
não. Quase toda frase é identificada por um símbolo principal, então a árvore
precisa conferir os símbolos um por um. O gráfico
`acuracia_por_profundidade.png` mostra isso: limitar a profundidade derruba a
acurácia (underfitting).

**Por que a acurácia cai nas combinações inéditas (70,8%)?**
Essa é a medida mais honesta de generalização. Dos 53 erros no teste, 38 têm
um símbolo tocado por engano e 15 têm um símbolo esquecido. Uma árvore segue
um único caminho, então um toque errado no começo desvia a resposta.

**Por que árvore de decisão?**
É leve e explicável. O botão "Por que essa sugestão?" mostra as perguntas que
a árvore respondeu até chegar na frase e o resultado da conferência.

**Limitações a declarar**
- Os dados são simulados pelos autores e não vêm de usuários reais. O
  desempenho real pode ser diferente.
- O vocabulário é fixo e pequeno (46 frases).
- As frases estão no masculino ("cansado", "enjoado").
- A ordem dos toques não é considerada, só o conjunto de símbolos.
- Não foi testado com o público-alvo nem com fonoaudiólogos.

**Privacidade**
Tudo roda no computador, sem internet. Há uma opção desligada por padrão
("Guardar frases confirmadas", nas preferências) que grava as frases confirmadas em
`exemplos_uso.csv` para entrarem no próximo treinamento. Se for ligada, vale
discutir consentimento, porque são dados sobre saúde e rotina de uma pessoa.

## Voz

Velocidade (lenta, normal, rápida) e volume ficam nas preferências.

O programa tenta três formas de falar, nesta ordem:

1. **Windows:** a voz do próprio sistema (SAPI), chamada direto pelo Python.
2. **Qualquer sistema:** a biblioteca `pyttsx3`, em um processo novo para cada
   frase.
3. **Windows:** a voz do sistema pelo PowerShell.

A versão anterior usava um único motor do `pyttsx3` dentro de uma thread, e
no Windows isso fazia o programa falar só a primeira frase. Se a voz sair em
inglês, instale a voz "Português (Brasil)" em Configurações > Hora e idioma >
Fala.

## Como mudar o vocabulário

Edite as listas `SIMBOLOS` e `FRASES` em `vocabulario.py` e execute de novo
`gerar_dados.py` e `treinar_modelo.py`. Para conferir se há erro de digitação:

```
python vocabulario.py
```
