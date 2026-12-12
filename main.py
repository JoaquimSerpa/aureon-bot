"""
Aureon Bot — bot do Telegram que divulga ofertas da Shopee.

O que ele faz, em poucas palavras:
1. Busca ofertas na Shopee (pela API de afiliados), mas NÃO publica direto.
2. Tudo que ele acha vai para "Para aprovar" no painel (pendentes.json).
3. Você confirma os itens que gostar — eles vão para "Em divulgação"
   (aprovados.json). O que você cancelar some da lista.
4. O bot normal só publica itens aprovados, em rodízio, sem apagá-los.
5. Filtra só a categoria que você escolheu, com o desconto mínimo e as
   vendas mínimas que você escolheu no painel.
6. Monta a mensagem da oferta e envia no grupo do Telegram.

Tudo que você muda no painel fica salvo em config.json, pendentes.json,
aprovados.json e posted.json. Você não precisa mexer neste código para mudar nada.

NOVO FLUXO DE APROVAÇÃO (desde 2026-12-08):
1. O bot busca ofertas na Shopee com `py main.py --buscar` — mas NÃO publica.
   Tudo que ele acha e passa no filtro vai para pendentes.json ("Para aprovar").
2. No painel você vê cada item pendente com foto, nome, preços, desconto e
   vendidos, e clica em Confirmar ou Cancelar.
3. Confirmar move o item para aprovados.json ("Em divulgação").
   Cancelar apaga o item da lista de pendentes.
4. O bot normal (`py main.py`) só publica itens aprovados, em rodízio:
   publica 1 por rodada (config ofertas_por_rodada), depois o próximo,
   e quando acaba a lista volta ao primeiro. O item aprovado NÃO sai do
   catálogo depois de publicar — ele volta a ser publicado no rodízio.
5. Itens manuais do painel também vão para "Para aprovar", não direto
   para divulgação.

Segurança: nenhum token ou senha fica neste código.
Tudo vem das variáveis de ambiente, que você coloca no arquivo .env
(veja o arquivo .env.example). O .env nunca vai para o GitHub.
"""

import hashlib
import json
import os
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request

# ---------------------------------------------------------------------------
# Arquivos de configuração — são eles que o painel muda para você
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Grupos — um bot, vários grupos, tudo separado por grupo
# ---------------------------------------------------------------------------
# Casa e Cozinha usa os arquivos antigos (config.json, pendentes.json,
# aprovados.json, posted.json) para não perder nada do que já existe.
# Os outros grupos usam arquivos próprios, ex.: config-eletronicos.json.
GRUPOS = {
    "casa": {
        "nome": "Casa e Cozinha",
        "icone": "🏠",
        "categoria": "Casa, Cozinha e Decoração",
        "palavras": ["cozinha", "casa", "panela"],
    },
    "eletrodomesticos": {
        "nome": "Eletrodomésticos",
        "icone": "🔌",
        "categoria": "Eletrodomésticos",
        "palavras": ["geladeira", "fogão", "micro-ondas", "liquidificador", "air fryer"],
    },
    "eletronicos": {
        "nome": "Eletrônicos",
        "icone": "💻",
        "categoria": "Eletrônicos",
        # Peças de PC e eletrônicos: placa de vídeo, RAM, gabinete,
        # headset, SSD, teclado, mouse, monitor, CPU...
        # "processador" e "tv" NÃO podem ser palavras de busca:
        # a Shopee devolve "mini processador" de cozinha e "rack
        # para TV" — produto de casa no grupo de eletrônicos.
        # Por isso: "cpu"/"ryzen" para processador de PC e
        # "smart tv" para televisão.
        "palavras": ["fone", "headset", "celular", "notebook",
                     "placa de video", "memoria ram", "ssd", "gabinete",
                     "teclado", "mouse", "monitor", "cpu", "ryzen",
                     "smart tv", "tablet"],
        # Mesmo com as palavras certas, a busca da Shopee devolve
        # produto parecido de outra categoria (ex.: buscando "cpu"
        # pode vir "mini processador" de cozinha). Tudo que tiver
        # uma destas palavras no nome é barrado na hora de filtrar
        # e também é tirado dos pendentes na próxima busca.
        # Palavras sem acento, em minúsculo.
        "excluir": ["triturador", "ralador", "fatiador", "moedor",
                    "liquidificador", "air fryer", "panela", "fogao",
                    "geladeira", "micro-ondas", "microondas",
                    "cafeteira", "batedeira", "sanduicheira",
                    "aspirador", "ventilador", "chaleira", "frigideira",
                    "prato", "copo", "copinho", "talher", "cozinha",
                    "processador de alimentos", "mini processador",
                    "cortina", "lencol", "toalha", "tapete", "vaso",
                    "quadro", "rack", "suporte para tv",
                    "suporte universal fixo", "gravidez", "termometro",
                    "sabonete", "shampoo", "perfume", "maquiagem",
                    "roupa", "camiseta", "vestido", "sapato", "bolsa",
                    "brinquedo", "boneca", "carrinho", "chaveiro",
                    "lousa"],
    },
    "roupas": {
        "nome": "Roupas",
        "icone": "👕",
        "categoria": "Roupas",
        "palavras": ["camiseta", "calça", "vestido", "tênis", "roupa"],
    },
}

# Grupo ativo nesta execução (muda com --grupo). Padrão: casa.
GRUPO_ATUAL = "casa"


def _arquivos_grupo(grupo):
    """Devolve os caminhos dos arquivos de um grupo."""
    if grupo == "casa":
        return {
            "config": os.path.join(PASTA, "config.json"),
            "fila": os.path.join(PASTA, "fila.json"),
            "postados": os.path.join(PASTA, "posted.json"),
            "pendentes": os.path.join(PASTA, "pendentes.json"),
            "aprovados": os.path.join(PASTA, "aprovados.json"),
            "pausados": os.path.join(PASTA, "pausados.json"),
            "cancelados": os.path.join(PASTA, "cancelados.json"),
            "historico_precos": os.path.join(PASTA, "historico-precos.json"),
            "cliques": os.path.join(PASTA, "cliques.json"),
        }
    return {
        "config": os.path.join(PASTA, f"config-{grupo}.json"),
        "fila": os.path.join(PASTA, f"fila-{grupo}.json"),
        "postados": os.path.join(PASTA, f"posted-{grupo}.json"),
        "pendentes": os.path.join(PASTA, f"pendentes-{grupo}.json"),
        "aprovados": os.path.join(PASTA, f"aprovados-{grupo}.json"),
        "pausados": os.path.join(PASTA, f"pausados-{grupo}.json"),
        "cancelados": os.path.join(PASTA, f"cancelados-{grupo}.json"),
        "historico_precos": os.path.join(PASTA, f"historico-precos-{grupo}.json"),
        "cliques": os.path.join(PASTA, f"cliques-{grupo}.json"),
    }


def _aplicar_grupo(grupo):
    """Troca os arquivos globais para o grupo dado. Devolve o slug válido."""
    global GRUPO_ATUAL, ARQUIVO_CONFIG, ARQUIVO_FILA, ARQUIVO_POSTADOS
    global ARQUIVO_PENDENTES, ARQUIVO_APROVADOS, ARQUIVO_PAUSADOS
    global ARQUIVO_CANCELADOS, ARQUIVO_HISTORICO_PRECOS, ARQUIVO_CLIQUES
    global CONFIG, CATEGORIA, DESCONTO_MINIMO, VENDAS_MINIMAS, OFERTAS_POR_RODADA
    if grupo not in GRUPOS:
        print(f"Grupo desconhecido: {grupo}. Grupos: {', '.join(GRUPOS)}")
        grupo = "casa"
    GRUPO_ATUAL = grupo
    arqs = _arquivos_grupo(grupo)
    ARQUIVO_CONFIG = arqs["config"]
    ARQUIVO_FILA = arqs["fila"]
    ARQUIVO_POSTADOS = arqs["postados"]
    ARQUIVO_PENDENTES = arqs["pendentes"]
    ARQUIVO_APROVADOS = arqs["aprovados"]
    ARQUIVO_PAUSADOS = arqs["pausados"]
    ARQUIVO_CANCELADOS = arqs["cancelados"]
    ARQUIVO_HISTORICO_PRECOS = arqs["historico_precos"]
    ARQUIVO_CLIQUES = arqs["cliques"]
    CONFIG = carregar_config()
    CATEGORIA = CONFIG["categoria"]
    DESCONTO_MINIMO = CONFIG["desconto_minimo"]
    VENDAS_MINIMAS = CONFIG["vendas_minimas"]
    OFERTAS_POR_RODADA = CONFIG["ofertas_por_rodada"]
    return grupo


# Pasta onde estão os arquivos (a mesma pasta deste código).
PASTA = os.path.dirname(os.path.abspath(__file__))
ARQUIVO_CONFIG = os.path.join(PASTA, "config.json")
ARQUIVO_FILA = os.path.join(PASTA, "fila.json")
ARQUIVO_POSTADOS = os.path.join(PASTA, "posted.json")
ARQUIVO_PENDENTES = os.path.join(PASTA, "pendentes.json")
ARQUIVO_APROVADOS = os.path.join(PASTA, "aprovados.json")
ARQUIVO_PAUSADOS = os.path.join(PASTA, "pausados.json")
ARQUIVO_CANCELADOS = os.path.join(PASTA, "cancelados.json")
ARQUIVO_HISTORICO_PRECOS = os.path.join(PASTA, "historico-precos.json")
ARQUIVO_CLIQUES = os.path.join(PASTA, "cliques.json")

# Quantos dias uma oferta fica "em descanso" depois de postada:
# o mesmo item não sai de novo no mesmo grupo antes disso.
DIAS_SEM_REPETIR = 3

# Valores padrão, usados se o config.json não existir ou estiver incompleto.
# "grupo" é preenchido com a categoria do grupo na primeira leitura.
PADRAO = {
    "categoria": "Casa, Cozinha e Decoração",
    "desconto_minimo": 40,
    "vendas_minimas": 500,
    "intervalo_minutos": 5,
    "ofertas_por_rodada": 1,
    "rodando": True,
    "indice_rodizio": 0,
    "pagina_busca": 1,
    "telegram_chat_id": "",
    "pausar_sem_venda": False,
    "pausar_sem_venda_dias": 7,
    # Aprovação automática: quando ligado, a busca move os itens novos
    # direto para "Em divulgação", sem precisar confirmar um por um.
    # Desligado por padrão — o normal é aprovar na mão.
    "auto_aprovar": False,
    # Modelo da mensagem do Telegram, editável no painel. Vazio = o
    # formato atual (título, nome, De R$X por R$Y, link).
    # Placeholders: {titulo} {nome} {preco_antigo} {preco_novo} {link}
    "modelo_mensagem": "",
    # Link de convite do grupo no Telegram (página de Links do painel).
    "link_convite": "",
}


def carregar_config():
    """Lê o config.json. Se faltar alguma coisa, usa o valor padrão."""
    config = dict(PADRAO)
    try:
        with open(ARQUIVO_CONFIG, encoding="utf-8") as arquivo:
            dados = json.load(arquivo)
        if isinstance(dados, dict):
            for chave, valor in dados.items():
                if chave in config:
                    config[chave] = valor
    except (FileNotFoundError, json.JSONDecodeError):
        # Sem config.json, usa os padrões. Não é erro.
        pass
    # Garante números válidos, mesmo se alguém digitar errado no arquivo.
    try:
        config["desconto_minimo"] = int(config["desconto_minimo"])
    except (TypeError, ValueError):
        config["desconto_minimo"] = PADRAO["desconto_minimo"]
    try:
        config["vendas_minimas"] = int(config["vendas_minimas"])
    except (TypeError, ValueError):
        config["vendas_minimas"] = PADRAO["vendas_minimas"]
    if config["vendas_minimas"] < 0:
        config["vendas_minimas"] = 0
    try:
        config["indice_rodizio"] = int(config["indice_rodizio"])
    except (TypeError, ValueError):
        config["indice_rodizio"] = 0
    if config["indice_rodizio"] < 0:
        config["indice_rodizio"] = 0
    # Página inicial do próximo bloco de busca (rotação 1-4, 5-8, 9-12).
    try:
        config["pagina_busca"] = int(config.get("pagina_busca", 1))
    except (TypeError, ValueError):
        config["pagina_busca"] = 1
    if config["pagina_busca"] not in (1, 5, 9):
        config["pagina_busca"] = 1
    try:
        config["intervalo_minutos"] = int(config["intervalo_minutos"])
    except (TypeError, ValueError):
        config["intervalo_minutos"] = PADRAO["intervalo_minutos"]
    try:
        config["ofertas_por_rodada"] = int(config["ofertas_por_rodada"])
    except (TypeError, ValueError):
        config["ofertas_por_rodada"] = PADRAO["ofertas_por_rodada"]
    if config["ofertas_por_rodada"] < 1:
        config["ofertas_por_rodada"] = 1
    if config["ofertas_por_rodada"] > 20:
        config["ofertas_por_rodada"] = 20
    if config["intervalo_minutos"] < 1:
        config["intervalo_minutos"] = 1
    config["rodando"] = bool(config["rodando"])
    # Grupo novo sem config: usa a categoria do grupo, não a de Casa.
    if GRUPO_ATUAL in GRUPOS and not os.path.exists(ARQUIVO_CONFIG):
        config["categoria"] = GRUPOS[GRUPO_ATUAL]["categoria"]
    config["pausar_sem_venda"] = bool(config.get("pausar_sem_venda", False))
    try:
        config["pausar_sem_venda_dias"] = int(config.get("pausar_sem_venda_dias", 7))
    except (TypeError, ValueError):
        config["pausar_sem_venda_dias"] = 7
    if config["pausar_sem_venda_dias"] < 1:
        config["pausar_sem_venda_dias"] = 1
    if config["pausar_sem_venda_dias"] > 90:
        config["pausar_sem_venda_dias"] = 90
    config["auto_aprovar"] = bool(config.get("auto_aprovar", False))
    modelo = config.get("modelo_mensagem", "")
    config["modelo_mensagem"] = str(modelo or "")[:2000]
    convite = config.get("link_convite", "")
    config["link_convite"] = str(convite or "").strip()[:500]
    return config


def carregar_lista(caminho):
    """Lê uma lista de um arquivo .json. Se não existir, devolve lista vazia."""
    try:
        with open(caminho, encoding="utf-8") as arquivo:
            dados = json.load(arquivo)
        if isinstance(dados, list):
            return dados
    except (FileNotFoundError, json.JSONDecodeError):
        pass
    return []


def salvar_lista(caminho, lista):
    """Salva uma lista num arquivo .json, em português e fácil de ler."""
    with open(caminho, "w", encoding="utf-8") as arquivo:
        json.dump(lista, arquivo, ensure_ascii=False, indent=2)


def chave_oferta(oferta):
    """Cria uma chave única da oferta (nome + link) para não repetir."""
    nome = str(oferta.get("nome", "")).strip().lower()
    link = str(oferta.get("link_afiliado", "")).strip()
    return nome + "|" + link


# Palavras que não dizem qual é o produto — só tamanho, quantidade,
# kit ou enfeite do anúncio. Tirar elas deixa o nome "limpo" para
# comparar se dois anúncios são o mesmo produto de vendedores
# diferentes (ex.: as duas fitas dupla face).
_PALAVRAS_IGNORADAS = {
    "de", "do", "da", "dos", "das", "e", "em", "para", "por", "com",
    "kit", "pecas", "peca", "unidades", "unidade", "metro", "metros",
    "magica", "magico", "multiuso", "universal", "original", "novo",
    "nova", "promocao", "oferta", "frete", "gratis",
}


def tokens_produto(nome):
    """Nome do produto limpo, como um conjunto de palavras importantes.

    Tira acento, número, tamanho (10L, 5m, 400 fios, 3x3m...),
    quantidade (1/2, kit c/2...) e palavras de enfeite. O que sobra
    é o "miolo" do produto, usado para reconhecer o mesmo produto
    em anúncios diferentes.
    """
    texto = unicodedata.normalize("NFKD", str(nome or "").lower())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    texto = re.sub(r"[^a-z0-9 ]", " ", texto)
    tokens = set()
    for palavra in texto.split():
        if palavra in _PALAVRAS_IGNORADAS:
            continue
        # Palavra com número dentro é tamanho/quantidade/modelo.
        if any(c.isdigit() for c in palavra):
            continue
        if len(palavra) < 2:
            continue
        tokens.add(palavra)
    return tokens


def mesmo_produto(tokens_a, tokens_b):
    """Dois anúncios são o mesmo produto?

    Sim quando têm pelo menos 4 palavras importantes em comum e
    essas palavras são pelo menos 75% do anúncio menor. Ex.:
    as duas fitas dupla face têm quase todas as palavras iguais,
    só muda "mágica" / "metro". Já lençol de casal e lençol queen
    de marcas diferentes não chegam nesse tanto em comum.
    """
    if not tokens_a or not tokens_b:
        return False
    comuns = tokens_a & tokens_b
    if len(comuns) < 4:
        return False
    menor = min(len(tokens_a), len(tokens_b))
    return len(comuns) / menor >= 0.75


def _melhor_entre(a, b):
    """De dois anúncios do mesmo produto, devolve o melhor: o mais
    barato. Empatou no preço? Fica o que mais vendeu."""
    preco_a = float(a.get("preco_novo") or 0)
    preco_b = float(b.get("preco_novo") or 0)
    if preco_a != preco_b:
        return a if preco_a < preco_b else b
    return a if int(a.get("vendidos") or 0) >= int(b.get("vendidos") or 0) else b


def dedup_mais_barato(lista):
    """Tira os repetidos de uma lista, ficando só com o mais barato
    de cada produto. Devolve (lista_limpa, quantos_saíram)."""
    limpa = []
    saidos = 0
    for item in lista:
        if not isinstance(item, dict) or not item.get("nome"):
            continue
        tokens = tokens_produto(item.get("nome"))
        trocou = False
        for i, existente in enumerate(limpa):
            if mesmo_produto(tokens, tokens_produto(existente.get("nome"))):
                limpa[i] = _melhor_entre(existente, item)
                saidos += 1
                trocou = True
                break
        if not trocou:
            limpa.append(dict(item))
    return limpa, saidos


def carregar_cancelados():
    """Lê a lista de itens cancelados (cancelados.json).

    Cada entrada guarda a chave exata (nome+link) e as palavras
    do produto, para o item não voltar nem por outro vendedor."""
    dados = carregar_lista(ARQUIVO_CANCELADOS)
    cancelados = []
    for entrada in dados:
        if isinstance(entrada, dict):
            cancelados.append(entrada)
        elif isinstance(entrada, str):
            cancelados.append({"chave": entrada, "tokens": []})
    return cancelados


def foi_cancelado(oferta, cancelados):
    """Diz se uma oferta é um item que o Joaquim já cancelou —
    pelo link exato ou por ser o mesmo produto de outro vendedor."""
    chave = chave_oferta(oferta)
    tokens = tokens_produto(oferta.get("nome"))
    for entrada in cancelados:
        if entrada.get("chave") == chave:
            return True
        tokens_c = set(entrada.get("tokens") or [])
        if tokens_c and mesmo_produto(tokens, tokens_c):
            return True
    return False


def salvar_indice_rodizio(novo_indice):
    """Salva só o ponteiro do rodízio no config.json, sem mexer no resto."""
    try:
        with open(ARQUIVO_CONFIG, encoding="utf-8") as arquivo:
            dados = json.load(arquivo)
        if not isinstance(dados, dict):
            dados = {}
    except (FileNotFoundError, json.JSONDecodeError):
        dados = {}
    dados["indice_rodizio"] = int(novo_indice)
    with open(ARQUIVO_CONFIG, "w", encoding="utf-8") as arquivo:
        json.dump(dados, arquivo, ensure_ascii=False, indent=2)


def salvar_pagina_busca(nova_pagina):
    """Salva a página inicial do próximo bloco de busca (1, 5 ou 9)
    no config.json do grupo, sem mexer no resto. Também atualiza
    o CONFIG em memória, para a busca atual já saber onde parou."""
    global CONFIG
    try:
        with open(ARQUIVO_CONFIG, encoding="utf-8") as arquivo:
            dados = json.load(arquivo)
        if not isinstance(dados, dict):
            dados = {}
    except (FileNotFoundError, json.JSONDecodeError):
        dados = {}
    dados["pagina_busca"] = int(nova_pagina)
    with open(ARQUIVO_CONFIG, "w", encoding="utf-8") as arquivo:
        json.dump(dados, arquivo, ensure_ascii=False, indent=2)
    CONFIG["pagina_busca"] = int(nova_pagina)


# Bloco de páginas usado na última busca (ex.: "1 a 4"), para mostrar
# no resumo da busca. Grupo por palavra-chave usa "palavras-chave".
BLOCO_BUSCA = "-"


def migrar_fila_para_aprovados():
    """
    Compatibilidade: itens antigos da fila manual (fila.json) viram
    itens aprovados na primeira leitura. Move tudo para aprovados.json
    (sem duplicar o que já está lá) e esvazia fila.json.
    Devolve quantos itens foram migrados.
    """
    fila = carregar_lista(ARQUIVO_FILA)
    if not fila:
        return 0
    aprovados = carregar_lista(ARQUIVO_APROVADOS)
    chaves = {chave_oferta(item) for item in aprovados}
    migrados = 0
    for item in fila:
        if not isinstance(item, dict) or not item.get("nome"):
            continue
        if chave_oferta(item) in chaves:
            continue
        item = dict(item)
        item.setdefault("vezes_postado", 0)
        aprovados.append(item)
        chaves.add(chave_oferta(item))
        migrados += 1
    salvar_lista(ARQUIVO_APROVADOS, aprovados)
    salvar_lista(ARQUIVO_FILA, [])
    if migrados:
        print(f"{migrados} item(ns) antigo(s) da fila manual movido(s) para Em divulgação.")
    return migrados


def adicionar_pendentes(novas_ofertas):
    """
    Coloca ofertas novas na lista de pendentes (pendentes.json),
    sem duplicar o que já está em pendentes, em aprovados ou em
    já postados (posted.json), e sem trazer de volta o que o
    Joaquim cancelou (cancelados.json). Do mesmo produto, fica
    só o mais barato — se chegar um mais barato que um pendente,
    ele troca o lugar do mais caro. Devolve (adicionados, ignorados).
    Não publica nada — só enche a lista para o Joaquim aprovar.
    """
    pendentes = carregar_lista(ARQUIVO_PENDENTES)
    # Tira dos pendentes os produtos barrados pelo grupo (ex.:
    # produto de casa que entrou no Eletrônicos antes da lista de
    # palavras proibidas existir). A próxima busca limpa sozinha
    # o que já estava na lista — não precisa cancelar um por um.
    antes = len(pendentes)
    pendentes = [p for p in pendentes if not excluido_pelo_grupo(p)]
    removidos = antes - len(pendentes)
    # Limpa repetidos que já estavam em pendentes (ex.: as duas
    # fitas dupla face), ficando só com o mais barato de cada um.
    pendentes, _saidos = dedup_mais_barato(pendentes)
    aprovados = carregar_lista(ARQUIVO_APROVADOS)
    postados = set(carregar_lista(ARQUIVO_POSTADOS))
    cancelados = carregar_cancelados()
    chaves = {chave_oferta(item) for item in pendentes}
    chaves |= {chave_oferta(item) for item in aprovados}
    chaves |= postados
    adicionados = 0
    ignorados = 0
    # Primeiro tira os repetidos das ofertas novas, ficando só
    # com o mais barato de cada produto.
    novas_ofertas, _ = dedup_mais_barato(list(novas_ofertas or []))
    for oferta in novas_ofertas:
        if not isinstance(oferta, dict) or not oferta.get("nome"):
            ignorados += 1
            continue
        if foi_cancelado(oferta, cancelados):
            ignorados += 1
            continue
        chave = chave_oferta(oferta)
        if chave in chaves:
            ignorados += 1
            continue
        # Mesmo produto já em pendentes, mas mais caro? Troca.
        tokens = tokens_produto(oferta.get("nome"))
        trocou = False
        for i, existente in enumerate(pendentes):
            if mesmo_produto(tokens, tokens_produto(existente.get("nome"))):
                if float(oferta.get("preco_novo") or 0) < float(existente.get("preco_novo") or 0):
                    chaves.discard(chave_oferta(existente))
                    pendentes[i] = dict(oferta)
                    chaves.add(chave)
                    adicionados += 1
                else:
                    ignorados += 1
                trocou = True
                break
        if trocou:
            continue
        # Mesmo produto já aprovado ou já postado? Não traz de novo.
        if any(mesmo_produto(tokens, tokens_produto(a.get("nome")))
               for a in aprovados):
            ignorados += 1
            continue
        pendentes.append(dict(oferta))
        chaves.add(chave)
        adicionados += 1
    salvar_lista(ARQUIVO_PENDENTES, pendentes)
    return adicionados, ignorados, removidos


# ---------------------------------------------------------------------------
# Histórico de preços — guarda o preço visto em cada busca
# ---------------------------------------------------------------------------
# Arquivo historico-precos-<grupo>.json: {itemid: {"nome": ..., 
# "menor_preco": ..., "ultimo_preco": ..., "visto_em": ...,
# "precos": [[quando, preco], ...]}} — no máximo 20 registros por
# item, para o arquivo não crescer sem fim. Só INFORMA: o selo
# "menor preço já visto" aparece no painel, mas nada é bloqueado
# por causa do preço — quem decide aprovar é o Joaquim.

def _chave_historico(oferta):
    """Chave de um produto no histórico: itemid quando tem, senão
    nome+link (para item manual, que não tem itemid)."""
    itemid = str(oferta.get("itemid") or "").strip()
    if itemid:
        return itemid
    return chave_oferta(oferta)


def carregar_historico_precos():
    """Lê o histórico de preços do grupo. Sem arquivo, vazio."""
    try:
        with open(ARQUIVO_HISTORICO_PRECOS, encoding="utf-8") as arquivo:
            dados = json.load(arquivo)
        if isinstance(dados, dict):
            return dados
    except (FileNotFoundError, json.JSONDecodeError):
        pass
    return {}


def registrar_historico_precos(ofertas):
    """Anota o preço atual de cada oferta no histórico do grupo.

    Devolve quantos produtos tiveram o preço anotado. Não apaga
    nada: só acrescenta o preço de hoje e atualiza o menor preço
    já visto de cada produto.
    """
    historico = carregar_historico_precos()
    agora = time.time()
    anotados = 0
    for oferta in ofertas or []:
        if not isinstance(oferta, dict) or not oferta.get("nome"):
            continue
        try:
            preco = float(oferta.get("preco_novo") or 0)
        except (TypeError, ValueError):
            continue
        if preco <= 0:
            continue
        chave = _chave_historico(oferta)
        registro = historico.get(chave) or {"nome": oferta.get("nome", "")}
        precos = registro.get("precos") or []
        precos.append([agora, preco])
        registro["precos"] = precos[-20:]
        menor = registro.get("menor_preco")
        try:
            menor = float(menor) if menor is not None else None
        except (TypeError, ValueError):
            menor = None
        registro["menor_preco"] = preco if menor is None else min(menor, preco)
        registro["ultimo_preco"] = preco
        registro["visto_em"] = agora
        registro["nome"] = oferta.get("nome", registro.get("nome", ""))
        historico[chave] = registro
        anotados += 1
    salvar_lista(ARQUIVO_HISTORICO_PRECOS, historico)
    return anotados


def menor_preco_visto(oferta):
    """Menor preço já visto desse produto, ou None se nunca foi visto.

    Serve para o selo "menor preço já visto" no painel: o preço
    atual é o menor de todos quando é igual ao menor registrado.
    """
    historico = carregar_historico_precos()
    registro = historico.get(_chave_historico(oferta)) or {}
    try:
        menor = float(registro.get("menor_preco")) if registro.get("menor_preco") is not None else None
    except (TypeError, ValueError):
        menor = None
    return menor


def eh_menor_preco(oferta):
    """True quando o preço atual é o menor preço já visto do produto."""
    menor = menor_preco_visto(oferta)
    if menor is None:
        return False
    try:
        preco = float(oferta.get("preco_novo") or 0)
    except (TypeError, ValueError):
        return False
    return preco > 0 and preco <= menor


def adicionar_aprovados(novas_ofertas):
    """Modo automático: coloca ofertas novas direto em "Em divulgação",
    sem passar por "Para aprovar". Respeita as mesmas regras de
    adicionar_pendentes: não duplica, não traz cancelado de volta,
    e do mesmo produto fica só o mais barato. Devolve
    (adicionados, ignorados)."""
    aprovados = carregar_lista(ARQUIVO_APROVADOS)
    aprovados, _saidos = dedup_mais_barato(aprovados)
    pendentes = carregar_lista(ARQUIVO_PENDENTES)
    postados = set(carregar_lista(ARQUIVO_POSTADOS))
    cancelados = carregar_cancelados()
    chaves = {chave_oferta(item) for item in aprovados}
    chaves |= {chave_oferta(item) for item in pendentes}
    chaves |= postados
    adicionados = 0
    ignorados = 0
    novas_ofertas, _ = dedup_mais_barato(list(novas_ofertas or []))
    for oferta in novas_ofertas:
        if not isinstance(oferta, dict) or not oferta.get("nome"):
            ignorados += 1
            continue
        if foi_cancelado(oferta, cancelados):
            ignorados += 1
            continue
        chave = chave_oferta(oferta)
        if chave in chaves:
            ignorados += 1
            continue
        tokens = tokens_produto(oferta.get("nome"))
        trocou = False
        for i, existente in enumerate(aprovados):
            if mesmo_produto(tokens, tokens_produto(existente.get("nome"))):
                if float(oferta.get("preco_novo") or 0) < float(existente.get("preco_novo") or 0):
                    chaves.discard(chave_oferta(existente))
                    aprovados[i] = dict(oferta)
                    aprovados[i].setdefault("vezes_postado", 0)
                    aprovados[i]["aprovado_em"] = time.time()
                    chaves.add(chave)
                    adicionados += 1
                else:
                    ignorados += 1
                trocou = True
                break
        if trocou:
            continue
        if any(mesmo_produto(tokens, tokens_produto(a.get("nome")))
               for a in aprovados):
            ignorados += 1
            continue
        item = dict(oferta)
        item.setdefault("vezes_postado", 0)
        item["aprovado_em"] = time.time()
        aprovados.append(item)
        chaves.add(chave)
        adicionados += 1
    salvar_lista(ARQUIVO_APROVADOS, aprovados)
    return adicionados, ignorados


# Configuração lida do painel (config.json). É lida quando o bot começa.
CONFIG = carregar_config()
CATEGORIA = CONFIG["categoria"]
DESCONTO_MINIMO = CONFIG["desconto_minimo"]
VENDAS_MINIMAS = CONFIG["vendas_minimas"]
OFERTAS_POR_RODADA = CONFIG["ofertas_por_rodada"]

# ---------------------------------------------------------------------------
# Configuração do Telegram e da Shopee — tudo vem do .env
# ---------------------------------------------------------------------------

# Carrega o arquivo .env (se existir) sem precisar instalar nada.
# Cada linha do .env é "NOME=valor". Procura na pasta do bot e no
# diretório atual (o Agendador roda com a pasta do bot como atual).
for _caminho_env in (os.path.join(PASTA, ".env"), ".env"):
    if os.path.exists(_caminho_env):
        with open(_caminho_env, encoding="utf-8") as arquivo:
            for linha in arquivo:
                linha = linha.strip()
                if linha and not linha.startswith("#") and "=" in linha:
                    chave, valor = linha.split("=", 1)
                    os.environ.setdefault(chave.strip(), valor.strip())


def _pegar_config(nome):
    """Lê uma variável de ambiente e tira espaços extras."""
    return os.environ.get(nome, "").strip()


TELEGRAM_BOT_TOKEN = _pegar_config("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = _pegar_config("TELEGRAM_CHAT_ID")
SHOPEE_APP_ID = _pegar_config("SHOPEE_APP_ID")
SHOPEE_APP_SECRET = _pegar_config("SHOPEE_APP_SECRET")

# Valores que ainda são só exemplo — troque quando a API liberar.
PLACEHOLDERS = {"", "SEU_TOKEN_AQUI", "SEU_CHAT_ID_AQUI", "SEU_APP_ID_AQUI", "SEU_APP_SECRET_AQUI"}


def api_shopee_liberada():
    """Diz se a API da Shopee já está configurada de verdade."""
    return SHOPEE_APP_ID not in PLACEHOLDERS and SHOPEE_APP_SECRET not in PLACEHOLDERS


# ---------------------------------------------------------------------------
# 1) Buscar ofertas na Shopee
# ---------------------------------------------------------------------------

# Endpoint da API de afiliados da Shopee (Brasil, GraphQL).
SHOPEE_ENDPOINT = "https://open-api.affiliate.shopee.com.br/graphql"

# Categoria de nível 1 da Shopee -> nome que o bot usa no filtro.
# 100636 é "Casa, Cozinha e Decoração" (confirmado na API).
# Os códigos das outras categorias NÃO foram confirmados na API —
# não inventar: os outros grupos buscam por palavra-chave (abaixo)
# e o filtro aceita o que a busca por palavra trouxe, desde que
# passe no desconto e nas vendas mínimas.
CATEGORIAS_SHOPEE = {
    100636: "Casa, Cozinha e Decoração",
}


def _codigo_categoria_grupo():
    """Código Shopee da categoria do grupo, ou None se não confirmado."""
    for codigo, nome in CATEGORIAS_SHOPEE.items():
        if nome == CATEGORIA:
            return codigo
    return None


def _palavras_grupo():
    """Palavras de busca do grupo ativo."""
    return GRUPOS.get(GRUPO_ATUAL, GRUPOS["casa"])["palavras"]


# Palavras de reserva, só se a busca por categoria falhar.
# A API às vezes devolve erro 10000 ("System Error") para algumas
# palavras — por isso cada tentativa é isolada e o erro não trava o bot.
PALAVRAS_BUSCA = ["cozinha", "casa", "panela"]

# Campos que pedimos à API em cada produto.
_CAMPOS_OFERTA = (
    "itemId shopId productName imageUrl priceMin priceMax "
    "priceDiscountRate productLink offerLink commissionRate "
    "sales ratingStar productCatIds"
)


def _chamar_api_shopee(consulta):
    """
    Faz uma chamada GraphQL assinada à API de afiliados da Shopee.

    Assinatura oficial: SHA256(AppId + Timestamp + Payload + Secret),
    enviada no cabeçalho Authorization. O Payload é o corpo JSON exato.
    Devolve o dicionário "data" ou None, se der erro. O erro é impresso
    de forma simples, sem mostrar credenciais.
    """
    corpo = json.dumps({"query": consulta}, ensure_ascii=False, separators=(",", ":"))
    # A Shopee às vezes rejeita a primeira ordem do cabeçalho com
    # erro 10020 (Request Expired). Tentamos as duas ordens conhecidas:
    # Timestamp antes da Signature, e Signature antes do Timestamp.
    ordens = ["timestamp_primeiro", "signature_primeiro"]
    for tentativa, ordem in enumerate(ordens):
        agora = str(int(time.time()))
        assinatura = hashlib.sha256(
            (SHOPEE_APP_ID + agora + corpo + SHOPEE_APP_SECRET).encode("utf-8")
        ).hexdigest()
        if ordem == "timestamp_primeiro":
            cabecalho = (
                f"SHA256 Credential={SHOPEE_APP_ID}, "
                f"Timestamp={agora}, Signature={assinatura}"
            )
        else:
            cabecalho = (
                f"SHA256 Credential={SHOPEE_APP_ID}, "
                f"Signature={assinatura}, Timestamp={agora}"
            )
        pedido = urllib.request.Request(
            SHOPEE_ENDPOINT,
            data=corpo.encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": cabecalho,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(pedido, timeout=30) as resposta:
                dados = json.loads(resposta.read().decode("utf-8"))
        except Exception as erro:  # noqa: BLE001 — mostrar o erro simples para o usuário
            print(f"Erro ao falar com a API da Shopee: {erro}")
            return None
        erros = dados.get("errors")
        if erros:
            for erro in erros:
                extensoes = erro.get("extensions") or {}
                codigo = extensoes.get("code", "?")
                print(f"A Shopee respondeu com erro {codigo}: {erro.get('message', '')}")
            # Erro 10020 na primeira ordem: tenta a outra ordem uma vez.
            if tentativa == 0 and any(
                str((erro.get("extensions") or {}).get("code", "")) == "10020"
                for erro in erros
            ):
                print("Tentando de novo com a outra ordem de assinatura...")
                continue
            return None
        return dados.get("data") or {}
    return None


def _gerar_link_curto(link_produto):
    """Gera um link curto de afiliado para um produto (generateShortLink).

    Usa o slug do grupo como Sub ID, para as estatísticas separarem
    as vendas por grupo (utmContent no conversionReport).
    """
    consulta = (
        "mutation { generateShortLink(input: { originUrl: "
        f"{json.dumps(link_produto, ensure_ascii=False)}, "
        f"subIds: [{json.dumps(GRUPO_ATUAL, ensure_ascii=False)}] }} "
        "{ shortLink } }"
    )
    dados = _chamar_api_shopee(consulta)
    if not dados:
        return None
    curto = (dados.get("generateShortLink") or {}).get("shortLink")
    return curto or None


def _converter_oferta(no):
    """
    Converte um produto da API para o formato interno do bot:
    nome, categoria, preco_antigo, preco_novo, link_afiliado e vendidos.

    A API não tem preço antigo direto: ele é estimado a partir do
    desconto (preco_antigo = preco_novo / (1 - desconto/100)),
    como a própria documentação dos SDKs recomenda.
    """
    try:
        nome = str(no.get("productName") or "").strip()
        preco_novo = float(no.get("priceMin") or 0)
        if not nome or preco_novo <= 0:
            return None
        try:
            desconto = float(no.get("priceDiscountRate") or 0)
        except (TypeError, ValueError):
            desconto = 0
        if desconto > 0 and desconto < 100:
            preco_antigo = round(preco_novo / (1 - desconto / 100), 2)
        else:
            preco_antigo = preco_novo
        categorias = no.get("productCatIds") or []
        categoria = "Outros"
        for codigo in categorias:
            if codigo in CATEGORIAS_SHOPEE:
                categoria = CATEGORIAS_SHOPEE[codigo]
                break
        link = (no.get("offerLink") or "").strip()
        if not link:
            link_produto = (no.get("productLink") or "").strip()
            if link_produto:
                link = _gerar_link_curto(link_produto) or ""
        if not link:
            return None
        try:
            vendidos = int(no.get("sales") or 0)
        except (TypeError, ValueError):
            vendidos = 0
        oferta = {
            "nome": nome,
            "categoria": categoria,
            "preco_antigo": preco_antigo,
            "preco_novo": preco_novo,
            "link_afiliado": link,
            "vendidos": vendidos,
            "shopid": str(no.get("shopId") or ""),
            "itemid": str(no.get("itemId") or ""),
        }
        try:
            avaliacao = float(no.get("ratingStar") or 0)
        except (TypeError, ValueError):
            avaliacao = 0
        if avaliacao > 0:
            oferta["avaliacao"] = round(avaliacao, 1)
        imagem = (no.get("imageUrl") or "").strip()
        if imagem:
            oferta["imagem"] = imagem
        try:
            taxa_comissao = float(no.get("commissionRate") or 0)
        except (TypeError, ValueError):
            taxa_comissao = 0
        if taxa_comissao > 0:
            # A API pode mandar a taxa como fração (0.16) ou percentual (16).
            percentual = taxa_comissao * 100 if taxa_comissao <= 1 else taxa_comissao
            oferta["comissao_percentual"] = round(percentual, 2)
        return oferta
    except (TypeError, ValueError):
        return None


def _buscar_por_categoria(codigo_categoria, limite=50, pagina=1):
    """Busca os mais vendidos de uma categoria (sortType 2 = mais vendidos).

    Devolve (produtos, tem_proxima_pagina). A API só devolve uma
    página por chamada, então para ver mais produtos é preciso
    pedir a página 2, 3... — antes o bot só pedia a página 1.
    """
    consulta = (
        "query { productOfferV2(productCatId: "
        f"{codigo_categoria}, sortType: 2, page: {pagina}, limit: {limite}) "
        f"{{ nodes {{ {_CAMPOS_OFERTA} }} pageInfo {{ hasNextPage }} }} }}"
    )
    dados = _chamar_api_shopee(consulta)
    if not dados:
        return [], False
    bloco = dados.get("productOfferV2") or {}
    tem_proxima = bool((bloco.get("pageInfo") or {}).get("hasNextPage"))
    return bloco.get("nodes") or [], tem_proxima


def _buscar_por_palavra(palavra, limite=20, pagina=1):
    """Busca produtos por palavra-chave, ordenados por mais vendidos."""
    consulta = (
        "query { productOfferV2(keyword: "
        f"{json.dumps(palavra, ensure_ascii=False)}, sortType: 2, "
        f"page: {pagina}, limit: {limite}) "
        f"{{ nodes {{ {_CAMPOS_OFERTA} }} pageInfo {{ hasNextPage }} }} }}"
    )
    dados = _chamar_api_shopee(consulta)
    if not dados:
        return [], False
    bloco = dados.get("productOfferV2") or {}
    tem_proxima = bool((bloco.get("pageInfo") or {}).get("hasNextPage"))
    return bloco.get("nodes") or [], tem_proxima


def buscar_ofertas_shopee():
    """
    Busca ofertas na Shopee pela Open API de afiliados (GraphQL).

    Primeiro tenta a busca por categoria da Shopee (productCatId),
    que traz os mais vendidos da categoria escolhida no painel.
    Se falhar, tenta as palavras de reserva, uma por uma.
    Devolve ofertas no formato interno do bot. Se a API der erro
    ou não trouxer nada, devolve lista vazia — o bot não inventa ofertas.
    """
    if not api_shopee_liberada():
        print("A API da Shopee ainda não foi liberada.")
        print("Configure SHOPEE_APP_ID e SHOPEE_APP_SECRET no arquivo .env")
        print("e rode de novo. Para testar sem a API, use: python main.py --teste")
        return []

    # A API da Shopee falha de vez em quando com erro 10000
    # (System Error), mesmo com tudo certo. Por isso tentamos até
    # 3 vezes, esperando 3 segundos entre elas, antes de desistir
    # da rodada. Na maioria das vezes a 2ª tentativa já funciona.
    for tentativa in range(1, 4):
        ofertas = []
        vistos = set()

        def _adicionar(nos):
            for no in nos:
                try:
                    chave = (no.get("shopId"), no.get("itemId"))
                except AttributeError:
                    continue
                if chave in vistos:
                    continue
                vistos.add(chave)
                oferta = _converter_oferta(no)
                if oferta:
                    ofertas.append(oferta)

        # 1) Busca por categoria, quando a categoria do painel é conhecida.
        #    A busca GIRA em blocos de 4 páginas: 1-4, depois 5-8, depois
        #    9-12, e volta para 1. A página inicial do próximo bloco
        #    fica guardada no config do grupo (pagina_busca), então não
        #    se perde se o PC desligar. Antes o bot só pedia as páginas
        #    1 a 4 sempre — por isso toda busca trazia os mesmos
        #    produtos e quase nada de novo. Se a API disser que não há
        #    próxima página antes do fim do bloco, o próximo ciclo
        #    volta para a página 1.
        global BLOCO_BUSCA
        codigo_categoria = _codigo_categoria_grupo()
        if codigo_categoria is not None:
            inicio = int(CONFIG.get("pagina_busca", 1) or 1)
            if inicio not in (1, 5, 9):
                inicio = 1
            BLOCO_BUSCA = f"{inicio} a {inicio + 3}"
            proxima = inicio + 4 if inicio + 4 <= 9 else 1
            for pagina in range(inicio, inicio + 4):
                nos, tem_proxima = _buscar_por_categoria(codigo_categoria, pagina=pagina)
                if not nos:
                    proxima = 1
                    break
                _adicionar(nos)
                if not tem_proxima:
                    proxima = 1
                    break
            salvar_pagina_busca(proxima)

        # 2) Reserva: busca por palavra, só se a busca por categoria
        #    não trouxe nada (ou se a categoria não é conhecida).
        #    Antes ele parava na primeira palavra que trouxesse algo
        #    — no grupo Eletrônicos, era sempre "fone", e placa de
        #    vídeo, RAM, gabinete etc. nunca eram buscados. Agora ele
        #    busca TODAS as palavras do grupo (só a página 1 de cada,
        #    para não demorar demais) e junta tudo, sem repetir.
        if not ofertas:
            BLOCO_BUSCA = "palavras-chave"
            for palavra in _palavras_grupo():
                nos, _tem_proxima = _buscar_por_palavra(palavra, pagina=1)
                if nos:
                    _adicionar(nos)

        if ofertas:
            break
        if tentativa < 3:
            print(f"Tentativa {tentativa} não trouxe ofertas. Tentando de novo em 3 segundos...")
            time.sleep(3)

    print(f"A API da Shopee devolveu {len(ofertas)} ofertas.")
    return ofertas


def oferta_de_exemplo():
    """
    Oferta de exemplo, só para testar o bot sem precisar da API.
    Não é uma oferta real: serve para ver se a mensagem chega no grupo.
    """
    return {
        "nome": "Air Fryer 4L (exemplo de teste)",
        "categoria": "Casa, Cozinha e Decoração",
        "preco_antigo": 499.90,
        "preco_novo": 279.90,
        "link_afiliado": "https://shopee.com.br/produto-exemplo?afiliado=SEU-LINK",
        "vendidos": 1000,
    }


def buscar_e_encher_pendentes():
    """
    Modo --buscar: busca ofertas na Shopee, filtra (categoria,
    desconto mínimo e vendas mínimas) e coloca as novas na lista
    de pendentes, sem publicar nada. Devolve um dicionário com
    quantas vieram da API, quantas passaram no filtro, quantas
    entraram em pendentes e quantas foram ignoradas (duplicadas).
    Em cada busca, anota o preço visto no histórico do grupo.
    Se "auto_aprovar" estiver ligado na config, os itens novos
    vão direto para "Em divulgação", sem precisar confirmar.
    """
    ofertas_api = buscar_ofertas_shopee()
    filtradas = filtrar_ofertas(ofertas_api)
    registrar_historico_precos(filtradas)
    if CONFIG.get("auto_aprovar"):
        adicionados, ignorados = adicionar_aprovados(filtradas)
        # A limpeza de pendentes (fora do grupo) continua valendo.
        _ad, _ig, removidos = adicionar_pendentes([])
        # Se a pausa automática estiver ligada, ela roda aqui também.
        aplicar_pausa_sem_venda()
        return {
            "da_api": len(ofertas_api),
            "filtradas": len(filtradas),
            "adicionados": 0,
            "auto_aprovados": adicionados,
            "ignorados": ignorados,
            "removidos": removidos,
            "paginas": BLOCO_BUSCA,
        }
    adicionados, ignorados, removidos = adicionar_pendentes(filtradas)
    # Se a pausa automática estiver ligada, ela roda aqui também.
    aplicar_pausa_sem_venda()
    return {
        "da_api": len(ofertas_api),
        "filtradas": len(filtradas),
        "adicionados": adicionados,
        "auto_aprovados": 0,
        "ignorados": ignorados,
        "removidos": removidos,
        "paginas": BLOCO_BUSCA,
    }


# ---------------------------------------------------------------------------
# 2) Filtrar: só a categoria certa e desconto mínimo ou mais
# ---------------------------------------------------------------------------

def _nome_simples(nome):
    """Nome do produto sem acento e em minúsculo, para comparar
    com a lista de palavras proibidas do grupo."""
    texto = unicodedata.normalize("NFKD", str(nome or "").lower())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", texto).strip()


def excluido_pelo_grupo(oferta):
    """True quando o nome do produto tem uma palavra proibida do
    grupo (GRUPOS[grupo]["excluir"]). Serve para a busca da Shopee
    não enfiar produto de casa no grupo de eletrônicos: a busca
    por palavra é aproximada e devolve coisa parecida de outra
    categoria, como "mini processador" de cozinha quando se busca
    processador de PC. Grupo sem lista não exclui nada."""
    excluir = GRUPOS.get(GRUPO_ATUAL, {}).get("excluir") or []
    if not excluir:
        return False
    nome = " " + _nome_simples(oferta.get("nome")) + " "
    return any((" " + palavra + " ") in nome for palavra in excluir)


def desconto_percentual(oferta):
    """Calcula o desconto em % a partir do preço antigo e do novo."""
    antigo = oferta["preco_antigo"]
    novo = oferta["preco_novo"]
    if antigo <= 0:
        return 0
    return round((1 - novo / antigo) * 100)


def filtrar_ofertas(ofertas):
    """
    Mantém só as ofertas que passam nas três regras:
    - categoria é a que você escolheu no painel (quando o código
      da categoria foi confirmado na API — hoje só Casa e Cozinha;
      nos outros grupos a busca já é por palavra-chave do grupo,
      então vale o desconto e as vendas mínimas)
    - desconto é o mínimo que você escolheu no painel, ou mais
    - vendidos é o mínimo que você escolheu no painel, ou mais
      (padrão 500 — produto que quase ninguém comprou não entra)
    E anota o desconto calculado em cada oferta aprovada.
    Itens sem o campo "vendidos" (ex.: oferta de exemplo) passam
    com vendidos = 0? Não — sem vendidos, não dá para provar que
    vende bem, então só passam se vendidos >= mínimo. A exceção é
    a oferta de exemplo do modo --teste, que já vem com vendidos.
    """
    codigo_confirmado = _codigo_categoria_grupo() is not None
    aprovadas = []
    for oferta in ofertas:
        try:
            desconto = desconto_percentual(oferta)
        except (KeyError, TypeError, ValueError):
            continue
        try:
            vendidos = int(oferta.get("vendidos") or 0)
        except (TypeError, ValueError):
            vendidos = 0
        if codigo_confirmado and oferta.get("categoria") != CATEGORIA:
            continue
        if excluido_pelo_grupo(oferta):
            continue
        if (
            desconto >= DESCONTO_MINIMO
            and vendidos >= VENDAS_MINIMAS
        ):
            oferta["desconto"] = desconto
            aprovadas.append(oferta)
    return aprovadas


# ---------------------------------------------------------------------------
# 3) Montar a mensagem da oferta
# ---------------------------------------------------------------------------

def _preco_curto(valor):
    """Preço como nos grupos de ofertas: R$215, R$69, R$10,90.
    Sem centavos quando o valor é redondo."""
    try:
        valor = float(valor)
    except (TypeError, ValueError):
        return "R$0"
    if valor == int(valor):
        return f"R${int(valor)}"
    return "R$" + f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


# Título chamativo por tipo de produto. O título é escolhido pelo
# nome do produto (sempre o mesmo para o mesmo produto, para não
# mudar a cada publicação) e sai em MAIÚSCULAS na mensagem.
_TITULOS_POR_TIPO = [
    (("placa de video", "rtx", "gtx", "gpu"), [
        "CUSTO BENEFÍCIO BRABO",
        "PLACA BRABA POR ESSE PREÇO",
        "UPGRADE DE PC POR ESSE PREÇO?",
    ]),
    (("memoria ram", "ssd", "processador"), [
        "PC MAIS RÁPIDO POR POUCO",
        "UPGRADE QUE VALE A PENA",
        "SEU PC AGRADECE",
    ]),
    (("gabinete", "teclado", "mouse", "monitor"), [
        "SETUP NOVO POR ESSE PREÇO",
        "OLHA O VISUAL DISSO",
        "MONTA TEU SETUP AGORA",
    ]),
    (("fone", "headset"), [
        "FONE BOM E BARATO",
        "SOM BOM SEM PAGAR CARO",
        "CORRE QUE O FONE ABAIXOU",
    ]),
    (("relogio",), [
        "CUSTO BENEFÍCIO BRABO",
        "RELÓGIO BONITO POR ESSE PREÇO",
        "OLHA ESSE RELÓGIO",
    ]),
    (("camiseta", "camisa", "blusa", "kit com 2 camisetas"), [
        "KIT CERTO PRA QUEM VIVE DE CAMISETA",
        "OLHA O VISUAL DISSO",
        "PRECINHO NA CAMISETA",
    ]),
    (("meia", "meias"), [
        "SUA MEIA JÁ TÁ COM O DEDÃO DE FORA",
        "KIT DE MEIA POR ESSE PREÇO",
    ]),
    (("lencol", "lençol", "cama"), [
        "CAMA NOVA, SONO NOVO",
        "OLHA ESSE LENÇOL",
    ]),
    (("cortina", "led", "luz"), [
        "OLHA O VISUAL DISSO",
        "SUA CASA COM OUTRA CARA",
    ]),
    (("fita dupla face",), [
        "GRUDA TUDO E NÃO SOLTA",
        "ESSA FITA SALVA TUDO",
    ]),
    (("percarbonato", "limpeza", "espuma"), [
        "LIMPEZA PESADA POR POUCO",
        "DEIXA TUDO LIMPINHO",
    ]),
    (("saco de lixo", "lixo"), [
        "COISA SIMPLES QUE NÃO PODE FALTAR",
        "PRECINHO NO SACO DE LIXO",
    ]),
    (("travesseiro",), [
        "DORME BEM POR POUCO",
        "TRAVESSEIRO NOVO, SONO NOVO",
    ]),
    (("air fryer", "liquidificador", "panela"), [
        "COZINHA NOVA POR ESSE PREÇO",
        "OLHA ESSE ACHADO PRA COZINHA",
    ]),
    (("celular", "notebook", "tablet", "tv"), [
        "OLHA O PREÇO DISSO",
        "CUSTO BENEFÍCIO BRABO",
    ]),
]

_TITULOS_GERAIS = [
    "ACHADO DO DIA",
    "OLHA O PREÇO DISSO",
    "CUSTO BENEFÍCIO BRABO",
    "CORRE ANTES QUE ACABE",
    "TÁ BARATO DEMAIS",
]


def titulo_oferta(oferta):
    """Título personalizado e chamativo para um produto, em
    maiúsculas. É sempre o mesmo para o mesmo produto (escolhido
    pelo nome + link), e muda de produto para produto."""
    nome = str(oferta.get("nome", "")).lower()
    desconto = 0
    try:
        desconto = int(oferta.get("desconto") or 0)
    except (TypeError, ValueError):
        desconto = 0
    if desconto >= 80:
        opcoes = ["DESCONTO ABSURDO", "TÁ QUASE DE GRAÇA"]
    else:
        opcoes = list(_TITULOS_GERAIS)
        for palavras, titulos in _TITULOS_POR_TIPO:
            if any(p in nome for p in palavras):
                opcoes = list(titulos)
                break
    chave = (str(oferta.get("nome", "")) + "|"
             + str(oferta.get("link_afiliado", ""))).encode("utf-8")
    indice = int(hashlib.sha256(chave).hexdigest(), 16) % len(opcoes)
    return opcoes[indice]


def aplicar_modelo_mensagem(modelo, oferta):
    """Aplica o modelo editável do painel na mensagem da oferta.

    Placeholders: {titulo} {nome} {preco_antigo} {preco_novo} {link}
    (e também {desconto} e {vendidos}, se o modelo usar).
    Preços saem no formato curto (R$215, R$10,90), igual ao formato
    atual. Placeholder que não existe no modelo não aparece; texto
    fora dos placeholders vai como está.
    """
    try:
        desconto = int(oferta.get("desconto") or desconto_percentual(oferta))
    except (KeyError, TypeError, ValueError):
        desconto = 0
    try:
        vendidos = int(oferta.get("vendidos") or 0)
    except (TypeError, ValueError):
        vendidos = 0
    valores = {
        "{titulo}": titulo_oferta(oferta),
        "{nome}": str(oferta.get("nome", "")),
        "{preco_antigo}": _preco_curto(oferta.get("preco_antigo")),
        "{preco_novo}": _preco_curto(oferta.get("preco_novo")),
        "{link}": str(oferta.get("link_afiliado", "")),
        "{desconto}": str(desconto),
        "{vendidos}": str(vendidos),
    }
    texto = str(modelo)
    for chave, valor in valores.items():
        texto = texto.replace(chave, valor)
    return texto


def montar_mensagem(oferta):
    """Monta o texto que vai para o grupo, no formato simples dos
    grupos de ofertas: título chamativo em maiúsculas, nome do
    produto, preço antigo e novo, e o link embaixo.
    Sem desconto %, sem vendidos e sem avaliação — só o que faz
    a pessoa clicar. A foto vai junto, como legenda (ver
    enviar_oferta); este texto é a legenda da foto.
    NÃO mostra "Frete grátis": a API da Shopee não informa o
    frete de cada produto, então o bot não pode garantir que é
    grátis — mostrar sempre seria mentira.
    Se o grupo tiver um modelo de mensagem salvo no painel
    (modelo_mensagem), usa o modelo em vez deste formato.
    """
    modelo = (CONFIG.get("modelo_mensagem") or "").strip()
    if modelo:
        return aplicar_modelo_mensagem(modelo, oferta)
    titulo = titulo_oferta(oferta)
    texto = (
        f"{titulo}\n\n"
        f"{oferta['nome']}\n\n"
        f"De {_preco_curto(oferta['preco_antigo'])} "
        f"por {_preco_curto(oferta['preco_novo'])} 🔥\n\n"
        f"{oferta['link_afiliado']}"
    )
    return texto


# ---------------------------------------------------------------------------
# 4) Enviar a mensagem no Telegram
# ---------------------------------------------------------------------------

def enviar_telegram(texto, chat_id=None):
    """Envia um texto no grupo usando o token do bot (@AureonBot).

    O grupo é o ID salvo na config do grupo ativo; se não houver,
    usa o TELEGRAM_CHAT_ID do .env (grupo Casa e Cozinha).
    """
    destino = (chat_id or CONFIG.get("telegram_chat_id") or TELEGRAM_CHAT_ID or "").strip()
    if TELEGRAM_BOT_TOKEN in PLACEHOLDERS or not destino:
        print("Falta configurar TELEGRAM_BOT_TOKEN e o ID do grupo (no painel ou no .env)")
        return False

    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    dados = urllib.parse.urlencode(
        {"chat_id": destino, "text": texto}
    ).encode("utf-8")
    pedido = urllib.request.Request(url, data=dados)

    try:
        with urllib.request.urlopen(pedido, timeout=30) as resposta:
            resultado = json.loads(resposta.read().decode("utf-8"))
    except Exception as erro:  # noqa: BLE001 — mostrar o erro simples para o usuário
        print(f"Erro ao enviar no Telegram: {erro}")
        return False

    if resultado.get("ok"):
        print("Mensagem enviada no grupo!")
        return True

    print(f"O Telegram respondeu com erro: {resultado}")
    return False


def enviar_foto_telegram(foto_url, legenda, chat_id=None):
    """Envia a foto do produto no grupo, com o texto como legenda
    (sendPhoto). É o formato dos grupos de ofertas: foto em cima,
    texto embaixo. Devolve True se o Telegram aceitou."""
    destino = (chat_id or CONFIG.get("telegram_chat_id") or TELEGRAM_CHAT_ID or "").strip()
    if TELEGRAM_BOT_TOKEN in PLACEHOLDERS or not destino:
        print("Falta configurar TELEGRAM_BOT_TOKEN e o ID do grupo (no painel ou no .env)")
        return False

    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendPhoto"
    dados = urllib.parse.urlencode(
        {"chat_id": destino, "photo": foto_url, "caption": legenda}
    ).encode("utf-8")
    pedido = urllib.request.Request(url, data=dados)

    try:
        with urllib.request.urlopen(pedido, timeout=30) as resposta:
            resultado = json.loads(resposta.read().decode("utf-8"))
    except Exception as erro:  # noqa: BLE001
        print(f"Erro ao enviar a foto no Telegram: {erro}")
        return False

    if resultado.get("ok"):
        print("Foto enviada no grupo!")
        return True

    print(f"O Telegram respondeu com erro na foto: {resultado}")
    return False


def enviar_oferta(oferta, chat_id=None):
    """Publica uma oferta no grupo: foto do produto com a mensagem
    como legenda. Se não tiver foto, ou se a foto falhar, manda
    só o texto, para a oferta não se perder."""
    texto = montar_mensagem(oferta)
    foto = (oferta.get("imagem") or "").strip()
    if foto:
        if enviar_foto_telegram(foto, texto, chat_id):
            return True
        print("A foto falhou. Tentando mandar só o texto...")
    return enviar_telegram(texto, chat_id)


# ---------------------------------------------------------------------------
# 5) Estatísticas — conversionReport da API de afiliados
# ---------------------------------------------------------------------------
# A API NÃO tem endpoint de cliques nem de resumo pronto. Tudo aqui é
# agregado a partir do conversionReport: pedidos, itens, valor,
# comissão estimada e top 5. Valores são ESTIMADOS (a Shopee só
# confirma o valor final depois, e um pedido pode ser cancelado).
# Período máximo por consulta: últimos 90 dias. O relatório é
# atualizado 1x por dia pela Shopee, com até 24h de atraso.

def _extrair_conversoes(dados):
    """Tira a lista de conversões do retorno do conversionReport.

    O formato exato varia; aceita as formas conhecidas sem inventar:
    data.conversionReport.conversions / .nodes / .list, ou uma lista
    direta em data.conversionReport. Devolve (conversões, scrollId).
    """
    rel = (dados or {}).get("conversionReport") or {}
    if isinstance(rel, list):
        return rel, None
    if not isinstance(rel, dict):
        return [], None
    for chave in ("conversions", "nodes", "list", "items", "data"):
        valor = rel.get(chave)
        if isinstance(valor, list):
            return valor, rel.get("scrollId")
    return [], rel.get("scrollId")


def serie_diaria(conversoes, dias=90):
    """Comissão e pedidos por dia, nos últimos N dias.

    Usa o purchaseTime (em segundos) de cada conversão do
    conversionReport. Devolve uma lista com um item por dia
    ({"dia": "DD/MM", "comissao": float, "pedidos": int}), sempre
    com todos os dias do período — dia sem venda fica zerado.
    Sem conversão com data válida, tudo fica zero (nunca inventa).
    """
    dias = max(1, min(int(dias or 90), 90))
    agora = time.time()
    # Meia-noite de hoje, em horário local.
    hoje = time.localtime(agora)
    inicio_dia = time.mktime((hoje.tm_year, hoje.tm_mon, hoje.tm_mday,
                              0, 0, 0, 0, 0, -1))
    serie = []
    for i in range(dias - 1, -1, -1):
        dia_ts = inicio_dia - i * 86400
        rotulo = time.strftime("%d/%m", time.localtime(dia_ts))
        serie.append({"dia": rotulo, "comissao": 0.0, "pedidos": 0,
                      "_inicio": dia_ts})
    for conv in conversoes or []:
        if not isinstance(conv, dict):
            continue
        try:
            quando = float(conv.get("purchaseTime") or 0)
        except (TypeError, ValueError):
            quando = 0
        if quando <= 0:
            continue
        indice = int((quando - inicio_dia) // 86400) + dias - 1
        if 0 <= indice < dias:
            try:
                serie[indice]["comissao"] += float(conv.get("totalCommission") or 0)
            except (TypeError, ValueError):
                pass
            serie[indice]["pedidos"] += 1
    for ponto in serie:
        ponto["comissao"] = round(ponto["comissao"], 2)
        del ponto["_inicio"]
    return serie


def agregar_estatisticas(conversoes):
    """Agrega conversões (formato do conversionReport) em totais.

    Devolve dict com pedidos, itens_vendidos, valor_pedidos,
    comissao_estimada, novos_compradores, pedidos_por_status e top5
    (lista de {nome, itemid, vendidos, comissao}).
    Nunca inventa: sem conversão, tudo fica zero e top5 vazio.
    """
    pedidos = 0
    itens_vendidos = 0
    valor_pedidos = 0.0
    comissao = 0.0
    novos = 0
    por_status = {}
    por_produto = {}
    for conv in conversoes or []:
        if not isinstance(conv, dict):
            continue
        pedidos += 1
        if str(conv.get("buyerType") or "").upper() == "NEW":
            novos += 1
        try:
            comissao += float(conv.get("totalCommission") or 0)
        except (TypeError, ValueError):
            pass
        for pedido in conv.get("orders") or []:
            if not isinstance(pedido, dict):
                continue
            status = str(pedido.get("orderStatus") or "PENDING").upper()
            por_status[status] = por_status.get(status, 0) + 1
            for item in pedido.get("items") or []:
                if not isinstance(item, dict):
                    continue
                try:
                    qtd = int(item.get("qty") or 0)
                except (TypeError, ValueError):
                    qtd = 0
                try:
                    preco = float(item.get("itemPrice") or 0)
                except (TypeError, ValueError):
                    preco = 0
                try:
                    com_item = float(item.get("itemTotalCommission") or 0)
                except (TypeError, ValueError):
                    com_item = 0
                itens_vendidos += qtd
                valor_pedidos += preco * qtd
                chave = str(item.get("itemId") or item.get("itemName") or "")
                if chave:
                    reg = por_produto.setdefault(
                        chave, {"nome": str(item.get("itemName") or chave),
                                "itemid": chave, "vendidos": 0, "comissao": 0.0})
                    reg["vendidos"] += qtd
                    reg["comissao"] += com_item
    top5 = sorted(por_produto.values(), key=lambda r: (-r["vendidos"], -r["comissao"]))[:5]
    return {
        "pedidos": pedidos,
        "itens_vendidos": itens_vendidos,
        "valor_pedidos": round(valor_pedidos, 2),
        "comissao_estimada": round(comissao, 2),
        "novos_compradores": novos,
        "pedidos_por_status": por_status,
        "top5": top5,
        "vendas_por_item": por_produto,
        "serie_diaria": serie_diaria(conversoes, 90),
        "cliques": None,  # a API não devolve cliques — nunca inventar
    }


def buscar_estatisticas(dias=30):
    """Busca o conversionReport dos últimos N dias (máx. 90) e agrega.

    Devolve (estatísticas, erro). Se a API não estiver configurada
    ou falhar, devolve estatísticas zeradas e o erro em português.
    """
    if not api_shopee_liberada():
        return agregar_estatisticas([]), "API da Shopee não configurada no .env."
    dias = max(1, min(int(dias or 30), 90))
    fim = int(time.time())
    inicio = fim - dias * 86400
    todas = []
    scroll_id = None
    for _pagina in range(10):  # no máximo 10 páginas (até 5000 conversões)
        scroll = f', scrollId: {json.dumps(scroll_id)}' if scroll_id else ""
        consulta = (
            "query { conversionReport(purchaseTimeStart: "
            f"{inicio}, purchaseTimeEnd: {fim}, limit: 500{scroll}) "
            "{ conversions { conversionId purchaseTime clickTime "
            "totalCommission sellerCommission shopeeCommissionCapped "
            "buyerType device utmContent "
            "orders { orderId orderStatus items { itemId itemName "
            "shopName itemPrice qty itemTotalCommission attributionType } } } "
            "scrollId } }"
        )
        dados = _chamar_api_shopee(consulta)
        if not dados:
            if not todas:
                return agregar_estatisticas([]), "A Shopee não devolveu o relatório. Tente de novo mais tarde."
            break
        convs, scroll_id = _extrair_conversoes(dados)
        todas.extend(convs)
        if not scroll_id or not convs:
            break
        time.sleep(1)
    return agregar_estatisticas(todas), None


def aplicar_pausa_sem_venda():
    """Pausa itens aprovados sem venda no período, se a opção estiver ligada.

    Só roda se pausar_sem_venda=True na config do grupo. Move o item
    de aprovados.json para pausados.json (sem apagar os dados).
    Só pausa item aprovado há mais dias que o período e já postado
    pelo menos 3 vezes — item novo ainda não teve tempo de vender.
    Se a API falhar, não pausa nada (falha segura).
    Devolve quantos itens foram pausados.
    """
    config = carregar_config()
    if not config.get("pausar_sem_venda"):
        return 0
    dias = int(config.get("pausar_sem_venda_dias", 7) or 7)
    aprovados = carregar_lista(ARQUIVO_APROVADOS)
    if not aprovados:
        return 0
    est, erro = buscar_estatisticas(dias)
    if erro:
        print(f"Pausa automática: não consegui buscar vendas ({erro}). Nada pausado.")
        return 0
    vendidos_ids = {str(k) for k, v in (est.get("vendas_por_item") or {}).items()
                    if int(v.get("vendidos") or 0) > 0}
    agora = time.time()
    pausados = carregar_lista(ARQUIVO_PAUSADOS)
    ficam = []
    pausou = 0
    for item in aprovados:
        itemid = str(item.get("itemid") or "")
        aprovado_em = item.get("aprovado_em") or 0
        try:
            aprovado_em = float(aprovado_em)
        except (TypeError, ValueError):
            aprovado_em = 0
        idade_dias = (agora - aprovado_em) / 86400 if aprovado_em else 999
        vezes = int(item.get("vezes_postado") or 0)
        if (itemid and itemid not in vendidos_ids
                and idade_dias >= dias and vezes >= 3):
            pausados.append(dict(item))
            pausou += 1
        else:
            ficam.append(item)
    if pausou:
        salvar_lista(ARQUIVO_APROVADOS, ficam)
        salvar_lista(ARQUIVO_PAUSADOS, pausados)
        print(f"Pausa automática: {pausou} item(ns) sem venda em {dias} dias pausado(s).")
    return pausou


# ---------------------------------------------------------------------------
# Programa principal
# ---------------------------------------------------------------------------

def _ultima_postagem(item):
    """Quando o item foi postado pela última vez (epoch) ou 0."""
    try:
        return float(item.get("ultima_postagem") or 0)
    except (TypeError, ValueError):
        return 0


def pode_postar(item, dias=DIAS_SEM_REPETIR):
    """True quando o item pode sair de novo: nunca foi postado, ou
    a última postagem foi há mais de `dias` dias. É a regra de não
    repetir a mesma oferta no mesmo grupo em 3 dias."""
    ultimo = _ultima_postagem(item)
    if not ultimo:
        return True
    return (time.time() - ultimo) >= dias * 86400


def dias_para_postar_de_novo(item, dias=DIAS_SEM_REPETIR):
    """Quantos dias faltam para o item poder sair de novo (0 = já pode)."""
    ultimo = _ultima_postagem(item)
    if not ultimo:
        return 0
    falta = dias - (time.time() - ultimo) / 86400
    if falta <= 0:
        return 0
    return int(falta) + (1 if falta % 1 else 0)


def ordem_fila(aprovados, indice):
    """Aprovados na ordem do rodízio, começando no ponteiro.

    Devolve lista de (posição_na_lista, item), girando a lista
    para o ponteiro ficar em primeiro. Serve para a Fila do painel
    mostrar o que sai agora e o que vem depois.
    """
    if not aprovados:
        return []
    indice = int(indice or 0) % len(aprovados)
    return [( (indice + i) % len(aprovados), aprovados[(indice + i) % len(aprovados)])
            for i in range(len(aprovados))]


def publicar_rodizio(enviar=None):
    """
    Publica itens aprovados em rodízio, sem apagar nenhum deles.

    A cada rodada publica até ofertas_por_rodada itens, começando
    no ponteiro guardado em config.json (indice_rodizio). Depois
    de publicar, o ponteiro anda para o próximo item; quando acaba
    a lista, volta ao primeiro. Cada publicação soma 1 em
    "vezes_postado" do item e anota a chave em posted.json
    (só para não duplicar na hora de encher os pendentes).
    Publica com foto + legenda (enviar_oferta). Se "enviar" for
    passado (modo de teste), ele recebe só o texto, como antes.
    Regra dos 3 dias: item postado há menos de 3 dias é pulado
    nesta rodada (o ponteiro anda mesmo assim) e só volta quando
    o prazo passar. Se nenhum item puder sair, não publica nada.
    Devolve a lista de itens publicados nesta rodada.
    """
    migrar_fila_para_aprovados()
    aplicar_pausa_sem_venda()
    aprovados = carregar_lista(ARQUIVO_APROVADOS)
    if not aprovados:
        print("Nenhum item aprovado em divulgação. Aprove itens no painel primeiro.")
        return []
    config = carregar_config()
    indice = int(config.get("indice_rodizio", 0) or 0) % len(aprovados)
    limite = int(config.get("ofertas_por_rodada", 1) or 1)
    postados = set(carregar_lista(ARQUIVO_POSTADOS))
    publicados = []
    pulados = 0
    # Percorre a fila em ordem de rodízio, no máximo uma volta completa.
    for _ in range(len(aprovados)):
        if len(publicados) >= limite:
            break
        oferta = aprovados[indice % len(aprovados)]
        # Garante desconto calculado, mesmo se o item foi aprovado
        # antes dessa regra existir.
        try:
            oferta["desconto"] = desconto_percentual(oferta)
        except (KeyError, TypeError, ValueError):
            indice = (indice + 1) % len(aprovados)
            continue
        if not pode_postar(oferta):
            # Postado há menos de 3 dias: pula e anda o ponteiro.
            pulados += 1
            indice = (indice + 1) % len(aprovados)
            continue
        if enviar is not None:
            publicou = enviar(montar_mensagem(oferta))
        else:
            publicou = enviar_oferta(oferta)
        if publicou:
            oferta["vezes_postado"] = int(oferta.get("vezes_postado") or 0) + 1
            oferta["ultima_postagem"] = time.time()
            postados.add(chave_oferta(oferta))
            publicados.append(dict(oferta))
        indice = (indice + 1) % len(aprovados)
    salvar_lista(ARQUIVO_APROVADOS, aprovados)
    salvar_lista(ARQUIVO_POSTADOS, sorted(postados))
    salvar_indice_rodizio(indice)
    if not publicados and pulados:
        print(f"Nenhum item para publicar agora: {pulados} em descanso (postados há menos de {DIAS_SEM_REPETIR} dias).")
    return publicados


# ---------------------------------------------------------------------------
# Programa principal
# ---------------------------------------------------------------------------

def main():
    # Grupo: py main.py --grupo eletronicos  (padrão: casa)
    grupo = "casa"
    for i, arg in enumerate(sys.argv):
        if arg == "--grupo" and i + 1 < len(sys.argv):
            grupo = sys.argv[i + 1]
        elif arg.startswith("--grupo="):
            grupo = arg.split("=", 1)[1]
    _aplicar_grupo(grupo)

    modo_teste = "--teste" in sys.argv
    modo_buscar = "--buscar" in sys.argv
    modo_estatisticas = "--estatisticas" in sys.argv
    modo_pausar = "--pausar-sem-venda" in sys.argv

    if modo_estatisticas:
        dias = 30
        for arg in sys.argv:
            if arg.startswith("--dias="):
                try:
                    dias = int(arg.split("=", 1)[1])
                except ValueError:
                    pass
        est, erro = buscar_estatisticas(dias)
        if erro:
            print(f"Estatísticas: {erro}")
        print(json.dumps(est, ensure_ascii=False, indent=2))
        return

    if modo_pausar:
        pausou = aplicar_pausa_sem_venda()
        print(f"{pausou} item(ns) pausado(s) por falta de venda.")
        return

    if modo_teste:
        print("Modo de teste: publicando uma oferta de exemplo, sem usar a API.")
        ofertas = filtrar_ofertas([oferta_de_exemplo()])
        # No teste, publica só 1 oferta, como antes.
        for oferta in ofertas[:1]:
            enviar_oferta(oferta)
        return

    if modo_buscar:
        # Só busca e enche a lista de pendentes. Não publica nada,
        # mesmo que o bot esteja parado ou rodando no painel.
        print("Buscando ofertas na Shopee para aprovar (sem publicar)...")
        resultado = buscar_e_encher_pendentes()
        resumo_busca = (
            f"A API devolveu {resultado['da_api']} ofertas "
            f"(páginas {resultado['paginas']}), "
            f"{resultado['filtradas']} passaram no filtro, "
            f"{resultado['adicionados']} novas em Para aprovar, "
            f"{resultado['ignorados']} ignoradas (duplicadas), "
            f"{resultado['removidos']} fora do grupo removidas."
        )
        if resultado.get("auto_aprovados"):
            resumo_busca += f" {resultado['auto_aprovados']} direto em divulgação (modo automático)."
        print(resumo_busca)
        return

    # Modo normal: só publica do catálogo aprovado, em rodízio.
    # Se o bot está parado no painel, não publica nada.
    if not CONFIG["rodando"]:
        print("O bot está parado no painel. Ligue ele no painel para voltar a publicar.")
        return

    publicados = publicar_rodizio()
    if not publicados:
        print("Nenhuma oferta aprovada para publicar nesta rodada.")
    else:
        print(f"{len(publicados)} oferta(s) publicada(s) nesta rodada.")


if __name__ == "__main__":
    main()
