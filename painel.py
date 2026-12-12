"""
Painel de controle do Aureon Bot — só biblioteca padrão, sem instalar nada.

Para usar:
    py painel.py
Depois abra no navegador:
    http://localhost:8000

4 grupos: Casa e Cozinha, Eletrodomésticos, Eletrônicos e Roupas.
Cada grupo tem config, pendentes, aprovados, postados e pausados
próprios. Casa e Cozinha usa os arquivos antigos (config.json etc);
os outros usam config-<grupo>.json etc.

Visual: dashboard de tela cheia, menu lateral, fundo preto
profundo, verde menta como destaque, minimalista e clean.

Nenhum token ou senha aparece aqui. Tudo fica só no arquivo .env.
"""

import hashlib
import html
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PASTA = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------------------
# Grupos
# ---------------------------------------------------------------------------
GRUPOS = {
    "casa": {"nome": "Casa e Cozinha", "icone": "casa",
             "categoria": "Casa, Cozinha e Decoração"},
    "eletrodomesticos": {"nome": "Eletrodomésticos", "icone": "eletrodomesticos",
                         "categoria": "Eletrodomésticos"},
    "eletronicos": {"nome": "Eletrônicos", "icone": "eletronicos",
                    "categoria": "Eletrônicos"},
    "roupas": {"nome": "Roupas", "icone": "roupas", "categoria": "Roupas"},
}
GRUPO_PADRAO = "casa"


# ---------------------------------------------------------------------------
# Ícones minimalistas (Lucide, licença ISC) — SVG inline, sem emoji.
# Traço de 2px numa grade 24x24, herdam a cor do texto ao redor
# (currentColor). Os paths foram conferidos com a documentação do
# Lucide (lucide.dev); o "house" foi verificado por busca e bate
# com o SVG oficial. Nada de emoji no site: emoji é coisa antiga.
# ---------------------------------------------------------------------------
ICONES = {
    # Início.
    "inicio": '<path d="m3 9 9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><polyline points="9 22 9 12 15 12 15 22"/>',
    # Casa e Cozinha.
    "casa": '<path d="M15 21v-8a1 1 0 0 0-1-1h-4a1 1 0 0 0-1 1v8"/><path d="M3 10a2 2 0 0 1 .709-1.528l7-6a2 2 0 0 1 2.582 0l7 6A2 2 0 0 1 21 10v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    # Eletrodomésticos (tomada).
    "eletrodomesticos": '<path d="M12 22v-5"/><path d="M9 8V2"/><path d="M15 8V2"/><path d="M18 8v5a4 4 0 0 1-4 4h-4a4 4 0 0 1-4-4V8Z"/>',
    # Eletrônicos (laptop).
    "eletronicos": '<path d="M20 16V7a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v9m16 0H4m16 0 1.28 2.55a1 1 0 0 1-.9 1.45H3.62a1 1 0 0 1-.9-1.45L4 16"/>',
    # Roupas (camisa).
    "roupas": '<path d="M20.38 3.46 16 2a4 4 0 0 1-8 0L3.62 3.46a2 2 0 0 0-1.34 2.23l.58 3.47a1 1 0 0 0 .99.84H6v10c0 1.1.9 2 2 2h8a2 2 0 0 0 2-2V10h2.15a1 1 0 0 0 .99-.84l.58-3.47a2 2 0 0 0-1.34-2.23z"/>',
    # Fila (clapperboard).
    "fila": '<path d="M20.2 6 3 11l-.9-2.4c-.3-1.1.3-2.2 1.3-2.5l13.5-4c1.1-.3 2.2.3 2.5 1.3Z"/><path d="m6.2 5.3 3.1 3.9"/><path d="m12.4 3.4 3.1 4"/><path d="M3 11h18v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/>',
    # Para aprovar (relógio).
    "aprovar": '<circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>',
    # Em divulgação (megafone).
    "divulgacao": '<path d="m3 11 18-5v12L3 14v-3z"/><path d="M11.6 16.8a3 3 0 1 1-5.8-1.6"/>',
    # Estatísticas (gráfico de colunas).
    "estatisticas": '<path d="M3 3v16a2 2 0 0 0 2 2h16"/><path d="M18 17V9"/><path d="M13 17V5"/><path d="M8 17v-3"/>',
    # Links (elo).
    "links": '<path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/>',
    # Configurações (engrenagem).
    "config": '<path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"/><circle cx="12" cy="12" r="3"/>',
    # Logo (robô).
    "bot": '<rect width="18" height="10" x="3" y="11" rx="2"/><circle cx="12" cy="5" r="2"/><path d="M12 7v4"/><line x1="8" x2="8" y1="16" y2="16"/><line x1="16" x2="16" y1="16" y2="16"/>',
    # Busca (lupa).
    "busca": '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
    # Copiar.
    "copiar": '<rect width="14" height="14" x="8" y="8" rx="2" ry="2"/><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/>',
    # Abrir link externo.
    "externo": '<path d="M15 3h6v6"/><path d="M10 14 21 3"/><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>',
    # Rodando (play) / Parar (pause).
    "play": '<polygon points="6 3 20 12 6 21 6 3"/>',
    "pause": '<rect x="14" y="4" width="4" height="16" rx="1"/><rect x="6" y="4" width="4" height="16" rx="1"/>',
    # Estrela de avaliação (preenchida).
    "estrela": '<polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/>',
    # Seta para baixo (menor preço).
    "seta-baixo": '<path d="M12 5v14"/><path d="m19 12-7 7-7-7"/>',
    # Agendador (calendário).
    "calendario": '<path d="M8 2v4"/><path d="M16 2v4"/><rect width="18" height="18" x="3" y="4" rx="2"/><path d="M3 10h18"/>',
    # Fogo (item em alta).
    "fogo": '<path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.072-2.143-.224-4.054 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.153.433-2.294 1-3a2.5 2.5 0 0 0 2.5 2.5z"/>',
    # Dica (lâmpada).
    "dica": '<path d="M15 14c.2-1 .7-1.7 1.5-2.5 1-.9 1.5-2.2 1.5-3.5A6 6 0 0 0 6 8c0 1 .2 2.2 1.5 3.5.7.7 1.3 1.5 1.5 2.5"/><path d="M9 18h6"/><path d="M10 22h4"/>',
}


def icone(nome, tamanho=18, cheio=False):
    """Devolve o SVG inline de um ícone Lucide, minimalista e sem emoji.

    Tamanho em px; herda a cor do texto ao redor. Com cheio=True o
    ícone sai preenchido (só a estrela de avaliação usa isso).
    """
    corpo = ICONES.get(nome, "")
    preenchimento = "currentColor" if cheio else "none"
    return (f'<svg class="icone" width="{tamanho}" height="{tamanho}" viewBox="0 0 24 24" '
            f'fill="{preenchimento}" stroke="currentColor" stroke-width="2" '
            f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{corpo}</svg>')


def grupo_valido(slug):
    """Devolve o slug se existir, senão o grupo padrão."""
    return slug if slug in GRUPOS else GRUPO_PADRAO


def arquivos_grupo(grupo):
    """Caminhos dos arquivos de um grupo."""
    grupo = grupo_valido(grupo)
    if grupo == "casa":
        sufixo = ""
    else:
        sufixo = "-" + grupo
    return {
        "config": os.path.join(PASTA, f"config{sufixo}.json"),
        "fila": os.path.join(PASTA, f"fila{sufixo}.json"),
        "postados": os.path.join(PASTA, f"posted{sufixo}.json"),
        "pendentes": os.path.join(PASTA, f"pendentes{sufixo}.json"),
        "aprovados": os.path.join(PASTA, f"aprovados{sufixo}.json"),
        "pausados": os.path.join(PASTA, f"pausados{sufixo}.json"),
        "cancelados": os.path.join(PASTA, f"cancelados{sufixo}.json"),
        "historico_precos": os.path.join(PASTA, f"historico-precos{sufixo}.json"),
        "cliques": os.path.join(PASTA, f"cliques{sufixo}.json"),
    }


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
    "auto_aprovar": False,
    "modelo_mensagem": "",
    "link_convite": "",
}


def carregar_config(grupo):
    """Lê a config de um grupo. Grupo novo usa a categoria dele."""
    grupo = grupo_valido(grupo)
    config = dict(PADRAO)
    config["categoria"] = GRUPOS[grupo]["categoria"]
    try:
        with open(arquivos_grupo(grupo)["config"], encoding="utf-8") as arquivo:
            dados = json.load(arquivo)
        if isinstance(dados, dict):
            for chave, valor in dados.items():
                if chave in config:
                    config[chave] = valor
    except (FileNotFoundError, json.JSONDecodeError):
        pass
    for campo, padrao in (("vendas_minimas", 500), ("indice_rodizio", 0),
                          ("pagina_busca", 1),
                          ("desconto_minimo", 40), ("intervalo_minutos", 5),
                          ("ofertas_por_rodada", 1),
                          ("pausar_sem_venda_dias", 7)):
        try:
            config[campo] = int(config[campo])
        except (TypeError, ValueError):
            config[campo] = padrao
    if config["pagina_busca"] not in (1, 5, 9):
        config["pagina_busca"] = 1
    if config["vendas_minimas"] < 0:
        config["vendas_minimas"] = 0
    if config["indice_rodizio"] < 0:
        config["indice_rodizio"] = 0
    if config["ofertas_por_rodada"] < 1:
        config["ofertas_por_rodada"] = 1
    if config["intervalo_minutos"] < 1:
        config["intervalo_minutos"] = 1
    if config["pausar_sem_venda_dias"] < 1:
        config["pausar_sem_venda_dias"] = 1
    if config["pausar_sem_venda_dias"] > 90:
        config["pausar_sem_venda_dias"] = 90
    config["rodando"] = bool(config.get("rodando", True))
    config["pausar_sem_venda"] = bool(config.get("pausar_sem_venda", False))
    config["auto_aprovar"] = bool(config.get("auto_aprovar", False))
    config["modelo_mensagem"] = str(config.get("modelo_mensagem", "") or "")[:2000]
    config["link_convite"] = str(config.get("link_convite", "") or "").strip()[:500]
    return config


def salvar_config(grupo, config):
    """Salva a config de um grupo."""
    with open(arquivos_grupo(grupo_valido(grupo))["config"], "w",
              encoding="utf-8") as arquivo:
        json.dump(config, arquivo, ensure_ascii=False, indent=2)


def carregar_lista(caminho):
    """Lê uma lista de um arquivo .json. Se não existir, lista vazia."""
    try:
        with open(caminho, encoding="utf-8") as arquivo:
            dados = json.load(arquivo)
        if isinstance(dados, list):
            return dados
    except (FileNotFoundError, json.JSONDecodeError):
        pass
    return []


def salvar_lista(caminho, lista):
    """Salva uma lista num arquivo .json."""
    with open(caminho, "w", encoding="utf-8") as arquivo:
        json.dump(lista, arquivo, ensure_ascii=False, indent=2)


def listas_grupo(grupo):
    """Devolve (pendentes, aprovados, postados, pausados) de um grupo.

    Garante ids estáveis nos itens (salvos no arquivo na primeira vez),
    para o Confirmar/Cancelar/Remover não dependerem da posição na lista.
    """
    arqs = arquivos_grupo(grupo)
    return (garantir_ids(arqs["pendentes"]),
            garantir_ids(arqs["aprovados"]),
            carregar_lista(arqs["postados"]),
            garantir_ids(arqs["pausados"]))


def chave_oferta(oferta):
    """Chave única da oferta (nome + link) para não repetir."""
    nome = str(oferta.get("nome", "")).strip().lower()
    link = str(oferta.get("link_afiliado", "")).strip()
    return nome + "|" + link


# Mesma limpeza de nome que o main.py usa para reconhecer o mesmo
# produto de vendedores diferentes. Precisa ser igual nos dois
# arquivos, senão o cancelado de um lado não bloqueia do outro.
_PALAVRAS_IGNORADAS = {
    "de", "do", "da", "dos", "das", "e", "em", "para", "por", "com",
    "kit", "pecas", "peca", "unidades", "unidade", "metro", "metros",
    "magica", "magico", "multiuso", "universal", "original", "novo",
    "nova", "promocao", "oferta", "frete", "gratis",
}


def tokens_produto(nome):
    """Nome limpo como lista de palavras importantes (sem acento,
    número, tamanho ou quantidade)."""
    texto = unicodedata.normalize("NFKD", str(nome or "").lower())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    texto = re.sub(r"[^a-z0-9 ]", " ", texto)
    tokens = set()
    for palavra in texto.split():
        if palavra in _PALAVRAS_IGNORADAS:
            continue
        if any(c.isdigit() for c in palavra):
            continue
        if len(palavra) < 2:
            continue
        tokens.add(palavra)
    return sorted(tokens)


def registrar_cancelado(grupo, item):
    """Anota um item cancelado em cancelados.json, para a próxima
    busca não trazer ele de volta — nem o mesmo produto de outro
    vendedor, com outro preço e outro link."""
    arqs = arquivos_grupo(grupo)
    cancelados = carregar_lista(arqs["cancelados"])
    chave = chave_oferta(item)
    if any(isinstance(c, dict) and c.get("chave") == chave for c in cancelados):
        return
    cancelados.append({
        "chave": chave,
        "nome": item.get("nome", ""),
        "tokens": tokens_produto(item.get("nome")),
    })
    salvar_lista(arqs["cancelados"], cancelados)


def id_estavel(item):
    """Id determinístico de um item, a partir dos dados dele.

    Serve para itens antigos (da busca da Shopee ou manuais) que foram
    salvos sem "id": o mesmo item sempre gera o mesmo id, em qualquer
    renderização, sem depender da posição dele na lista.
    """
    if item.get("id"):
        return str(item.get("id"))
    base = (chave_oferta(item) + "|"
            + str(item.get("preco_novo", "")) + "|"
            + str(item.get("vendidos", "")))
    return hashlib.sha256(base.encode("utf-8")).hexdigest()[:16]


def garantir_ids(caminho):
    """Lê uma lista e garante que todo item tenha um "id" único e fixo.

    Itens sem id ganham um uuid e a lista é salva de volta — assim dois
    itens idênticos (mesmo nome e mesmo link) continuam distinguíveis.
    Devolve a lista (com ids).
    """
    lista = carregar_lista(caminho)
    mudou = False
    vistos = set()
    for item in lista:
        if not isinstance(item, dict):
            continue
        ident = item.get("id")
        if not ident or str(ident) in vistos:
            item["id"] = uuid.uuid4().hex[:12]
            mudou = True
        vistos.add(str(item["id"]))
    if mudou:
        salvar_lista(caminho, lista)
    return lista


def achar_indice(lista, ident, indice=None):
    """Acha a posição de um item na lista pelo id estável.

    Tenta, nesta ordem: id guardado, id determinístico, link completo,
    chave nome+link e, por último, nome+preço (só se houver um único
    item com esse nome+preço). Se nada bater e um índice válido for
    dado, usa o índice (compatibilidade com o fluxo antigo).
    Devolve a posição ou None.
    """
    if ident:
        ident = str(ident)
        for i, item in enumerate(lista):
            if isinstance(item, dict) and str(item.get("id", "")) == ident:
                return i
        for i, item in enumerate(lista):
            if isinstance(item, dict) and id_estavel(item) == ident:
                return i
        for i, item in enumerate(lista):
            if isinstance(item, dict) and str(item.get("link_afiliado", "")).strip() == ident:
                return i
        for i, item in enumerate(lista):
            if isinstance(item, dict) and chave_oferta(item) == ident:
                return i
    if indice is not None and not ident and 0 <= indice < len(lista):
        return indice
    return None


def migrar_fila_para_aprovados(grupo):
    """Itens antigos da fila manual (fila.json) viram aprovados (só Casa)."""
    if grupo != "casa":
        return 0
    arqs = arquivos_grupo(grupo)
    fila = carregar_lista(arqs["fila"])
    if not fila:
        return 0
    aprovados = carregar_lista(arqs["aprovados"])
    chaves = {chave_oferta(item) for item in aprovados}
    migrados = 0
    for item in fila:
        if not isinstance(item, dict) or not item.get("nome"):
            continue
        if chave_oferta(item) in chaves:
            continue
        item = dict(item)
        item.setdefault("vezes_postado", 0)
        item.setdefault("aprovado_em", time.time())
        aprovados.append(item)
        chaves.add(chave_oferta(item))
        migrados += 1
    salvar_lista(arqs["aprovados"], aprovados)
    salvar_lista(arqs["fila"], [])
    return migrados


def _indice_acao(lista, ident, indice):
    """Posição para confirmar/cancelar/remover: por id, senão por índice."""
    pos = achar_indice(lista, ident, indice)
    return pos


def confirmar_pendente(grupo, ident=None, indice=None):
    """Move um item de pendentes para aprovados. Devolve o nome ou None."""
    arqs = arquivos_grupo(grupo)
    pendentes = garantir_ids(arqs["pendentes"])
    pos = _indice_acao(pendentes, ident, indice)
    if pos is None:
        return None
    item = pendentes.pop(pos)
    aprovados = garantir_ids(arqs["aprovados"])
    if chave_oferta(item) not in {chave_oferta(a) for a in aprovados}:
        item = dict(item)
        item.setdefault("vezes_postado", 0)
        item["aprovado_em"] = time.time()
        aprovados.append(item)
        salvar_lista(arqs["aprovados"], aprovados)
    salvar_lista(arqs["pendentes"], pendentes)
    return item.get("nome", "")


def cancelar_pendente(grupo, ident=None, indice=None):
    """Apaga um item da lista de pendentes e anota ele na lista de
    cancelados, para a busca não trazer ele de volta. Devolve o nome ou None."""
    arqs = arquivos_grupo(grupo)
    pendentes = garantir_ids(arqs["pendentes"])
    pos = _indice_acao(pendentes, ident, indice)
    if pos is None:
        return None
    item = pendentes.pop(pos)
    registrar_cancelado(grupo, item)
    salvar_lista(arqs["pendentes"], pendentes)
    return item.get("nome", "")


def remover_aprovado(grupo, ident=None, indice=None):
    """Tira um item de Em divulgação. Devolve o nome ou None."""
    arqs = arquivos_grupo(grupo)
    aprovados = garantir_ids(arqs["aprovados"])
    pos = _indice_acao(aprovados, ident, indice)
    if pos is None:
        return None
    item = aprovados.pop(pos)
    salvar_lista(arqs["aprovados"], aprovados)
    config = carregar_config(grupo)
    if aprovados and config.get("indice_rodizio", 0) >= len(aprovados):
        config["indice_rodizio"] = 0
        salvar_config(grupo, config)
    return item.get("nome", "")


def reativar_pausado(grupo, ident=None, indice=None):
    """Volta um item pausado para Em divulgação. Devolve o nome ou None."""
    arqs = arquivos_grupo(grupo)
    pausados = garantir_ids(arqs["pausados"])
    pos = _indice_acao(pausados, ident, indice)
    if pos is None:
        return None
    item = pausados.pop(pos)
    aprovados = garantir_ids(arqs["aprovados"])
    item = dict(item)
    item["aprovado_em"] = time.time()
    aprovados.append(item)
    salvar_lista(arqs["aprovados"], aprovados)
    salvar_lista(arqs["pausados"], pausados)
    return item.get("nome", "")


def adicionar_pendente(grupo, item):
    """Coloca um item manual em Para aprovar, sem duplicar. True/False."""
    if not item.get("nome") or not item.get("link_afiliado"):
        return False
    arqs = arquivos_grupo(grupo)
    pendentes = carregar_lista(arqs["pendentes"])
    aprovados = carregar_lista(arqs["aprovados"])
    pausados = carregar_lista(arqs["pausados"])
    postados = set(carregar_lista(arqs["postados"]))
    chaves = {chave_oferta(i) for i in pendentes}
    chaves |= {chave_oferta(i) for i in aprovados}
    chaves |= {chave_oferta(i) for i in pausados}
    chaves |= postados
    if chave_oferta(item) in chaves:
        return False
    item = dict(item)
    item["id"] = uuid.uuid4().hex[:12]
    pendentes.append(item)
    salvar_lista(arqs["pendentes"], pendentes)
    return True


def numero(texto, padrao):
    """Transforma um texto em número. Aceita vírgula, como 279,90."""
    try:
        return float(str(texto).replace("R$", "").replace(",", ".").strip())
    except (TypeError, ValueError):
        return float(padrao)


def inteiro(texto, padrao):
    """Transforma um texto em número inteiro."""
    try:
        return int(float(str(texto).replace(",", ".").strip()))
    except (TypeError, ValueError):
        return int(padrao)


def escapar(texto):
    """Deixa o texto seguro para mostrar na página."""
    return html.escape(str(texto), quote=True)


def formatar_reais(valor):
    """Formata número como R$ 1.234,56 (ou — se vazio)."""
    try:
        valor = float(valor)
    except (TypeError, ValueError):
        return "—"
    texto = f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return "R$ " + texto


# ---------------------------------------------------------------------------
# Cliques — link curto próprio do painel (/r/<codigo>)
# ---------------------------------------------------------------------------
# O painel roda no PC do Joaquim em localhost:8000, então ninguém do
# grupo consegue abrir um link localhost. Por isso o BOT continua
# postando o link direto da Shopee no Telegram — o link curto do
# painel serve só para medir cliques quando o link é usado a partir
# do painel (ex.: na página de Links). Nenhum número é inventado:
# sem clique, o contador fica em 0. O código é determinístico
# (nome+link), então a mesma oferta sempre tem o mesmo código.
# Arquivo cliques-<grupo>.json: {codigo: {nome, link, cliques,
# ultimo_clique}}.

_TRAVA_CLIQUES = __import__("threading").Lock()


def codigo_clique(grupo, item):
    """Código curto e fixo de uma oferta (10 caracteres)."""
    base = (grupo_valido(grupo) + "|"
            + str(item.get("nome", "")).strip().lower() + "|"
            + str(item.get("link_afiliado", "")).strip())
    return hashlib.sha256(base.encode("utf-8")).hexdigest()[:10]


def carregar_cliques(grupo):
    """Lê o registro de cliques de um grupo. Sem arquivo, vazio."""
    try:
        with open(arquivos_grupo(grupo)["cliques"], encoding="utf-8") as arquivo:
            dados = json.load(arquivo)
        if isinstance(dados, dict):
            return dados
    except (FileNotFoundError, json.JSONDecodeError):
        pass
    return {}


def _salvar_cliques(grupo, registro):
    with open(arquivos_grupo(grupo_valido(grupo))["cliques"], "w",
              encoding="utf-8") as arquivo:
        json.dump(registro, arquivo, ensure_ascii=False, indent=2)


def registrar_link_clique(grupo, item):
    """Garante que a oferta tem um código no registro de cliques e
    devolve o código. Não zera o contador se já existir."""
    grupo = grupo_valido(grupo)
    codigo = codigo_clique(grupo, item)
    with _TRAVA_CLIQUES:
        registro = carregar_cliques(grupo)
        entrada = registro.get(codigo) or {}
        entrada["nome"] = item.get("nome", entrada.get("nome", ""))
        entrada["link"] = item.get("link_afiliado", entrada.get("link", ""))
        entrada["cliques"] = int(entrada.get("cliques") or 0)
        registro[codigo] = entrada
        _salvar_cliques(grupo, registro)
    return codigo


def cliques_da_oferta(grupo, item):
    """Quantos cliques o link curto dessa oferta já teve (0 se nenhum)."""
    return int((carregar_cliques(grupo).get(codigo_clique(grupo, item)) or {}).get("cliques") or 0)


def total_cliques_grupo(grupo):
    """Total de cliques contados nos links curtos de um grupo."""
    return sum(int(e.get("cliques") or 0)
               for e in carregar_cliques(grupo).values())


def registrar_clique(codigo):
    """Soma 1 clique no código e devolve o link de destino, ou None
    se o código não existe em nenhum grupo."""
    with _TRAVA_CLIQUES:
        for grupo in GRUPOS:
            registro = carregar_cliques(grupo)
            entrada = registro.get(codigo)
            if entrada and entrada.get("link"):
                entrada["cliques"] = int(entrada.get("cliques") or 0) + 1
                entrada["ultimo_clique"] = time.time()
                _salvar_cliques(grupo, registro)
                return entrada["link"]
    return None


def top_cliques(grupo=None, limite=5):
    """Ofertas mais clicadas (por grupo ou de todos os grupos)."""
    grupos = [grupo_valido(grupo)] if grupo else list(GRUPOS)
    todas = []
    for g in grupos:
        for codigo, entrada in carregar_cliques(g).items():
            todas.append({"grupo": g, "codigo": codigo,
                          "nome": entrada.get("nome", ""),
                          "link": entrada.get("link", ""),
                          "cliques": int(entrada.get("cliques") or 0)})
    todas.sort(key=lambda e: -e["cliques"])
    return todas[:limite]


# ---------------------------------------------------------------------------
# Histórico de preços — selo "menor preço já visto" no card do pendente
# ---------------------------------------------------------------------------
# O histórico é escrito pelo main.py a cada busca
# (historico-precos-<grupo>.json). Aqui só lemos: o preço atual é o
# menor já visto quando é igual ao menor registrado. Nunca bloqueia
# a aprovação — só informa.

def carregar_historico_precos(grupo):
    """Lê o histórico de preços de um grupo. Sem arquivo, vazio."""
    try:
        with open(arquivos_grupo(grupo)["historico_precos"], encoding="utf-8") as arquivo:
            dados = json.load(arquivo)
        if isinstance(dados, dict):
            return dados
    except (FileNotFoundError, json.JSONDecodeError):
        pass
    return {}


def eh_menor_preco(grupo, item):
    """True quando o preço atual do item é o menor já visto dele."""
    historico = carregar_historico_precos(grupo)
    itemid = str(item.get("itemid") or "").strip()
    chave = itemid if itemid else chave_oferta(item)
    registro = historico.get(chave) or {}
    try:
        menor = float(registro.get("menor_preco")) if registro.get("menor_preco") is not None else None
    except (TypeError, ValueError):
        menor = None
    if menor is None:
        return False
    try:
        preco = float(item.get("preco_novo") or 0)
    except (TypeError, ValueError):
        return False
    return preco > 0 and preco <= menor


# ---------------------------------------------------------------------------
# Fila — ordem do rodízio e descanso de 3 dias
# ---------------------------------------------------------------------------
# Mesma regra do main.py (DIAS_SEM_REPETIR = 3): item postado há
# menos de 3 dias é pulado na rodada. Aqui só mostramos a ordem.

DIAS_SEM_REPETIR = 3


def _ultima_postagem(item):
    try:
        return float(item.get("ultima_postagem") or 0)
    except (TypeError, ValueError):
        return 0


def pode_postar(item, dias=DIAS_SEM_REPETIR):
    """True quando o item pode sair de novo (nunca postado ou
    última postagem há mais de `dias` dias)."""
    ultimo = _ultima_postagem(item)
    if not ultimo:
        return True
    return (time.time() - ultimo) >= dias * 86400


def dias_descanso(item, dias=DIAS_SEM_REPETIR):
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

    Devolve lista de (posição, item), girando a lista para o
    ponteiro ficar em primeiro.
    """
    if not aprovados:
        return []
    indice = int(indice or 0) % len(aprovados)
    return [((indice + i) % len(aprovados),
             aprovados[(indice + i) % len(aprovados)])
            for i in range(len(aprovados))]


def proximo_a_sair(aprovados, indice):
    """O próximo item que pode ser postado, na ordem do rodízio,
    ou None se todos estiverem em descanso."""
    for _pos, item in ordem_fila(aprovados, indice):
        if pode_postar(item):
            return item
    return None


# ---------------------------------------------------------------------------
# API oficial de afiliados da Shopee (buscar produto pelo link)
# ---------------------------------------------------------------------------
# 1) segue o redirecionamento do link curto e tira shopid + itemid;
# 2) chama productOfferV2(shopId, itemId) na API de afiliados.
# Credenciais só no .env do PC. Sem elas, tenta o método antigo
# (ler a página), que a Shopee bloqueia com 403 às vezes.

SHOPEE_ENDPOINT = "https://open-api.affiliate.shopee.com.br/graphql"
CATEGORIAS_SHOPEE = {100636: "Casa, Cozinha e Decoração"}


def _carregar_env():
    """Lê o .env da pasta do bot. Devolve (token, chat_id, app_id, secret)."""
    valores = {"TELEGRAM_BOT_TOKEN": os.environ.get("TELEGRAM_BOT_TOKEN", "").strip(),
               "TELEGRAM_CHAT_ID": os.environ.get("TELEGRAM_CHAT_ID", "").strip(),
               "SHOPEE_APP_ID": os.environ.get("SHOPEE_APP_ID", "").strip(),
               "SHOPEE_APP_SECRET": os.environ.get("SHOPEE_APP_SECRET", "").strip()}
    try:
        with open(os.path.join(PASTA, ".env"), encoding="utf-8") as arquivo:
            for linha in arquivo:
                linha = linha.strip()
                if not linha or linha.startswith("#") or "=" not in linha:
                    continue
                chave, valor = linha.split("=", 1)
                chave, valor = chave.strip(), valor.strip()
                if chave in valores and not valores[chave]:
                    valores[chave] = valor
    except FileNotFoundError:
        pass
    return (valores["TELEGRAM_BOT_TOKEN"], valores["TELEGRAM_CHAT_ID"],
            valores["SHOPEE_APP_ID"], valores["SHOPEE_APP_SECRET"])


def _chamar_api_shopee(consulta, app_id, app_secret):
    """Chama a API de afiliados (GraphQL assinado). Devolve data ou None."""
    corpo = json.dumps({"query": consulta}, ensure_ascii=False, separators=(",", ":"))
    for ordem in ("timestamp_primeiro", "signature_primeiro"):
        agora = str(int(time.time()))
        assinatura = hashlib.sha256(
            (app_id + agora + corpo + app_secret).encode("utf-8")
        ).hexdigest()
        if ordem == "timestamp_primeiro":
            cabecalho = f"SHA256 Credential={app_id}, Timestamp={agora}, Signature={assinatura}"
        else:
            cabecalho = f"SHA256 Credential={app_id}, Signature={assinatura}, Timestamp={agora}"
        pedido = urllib.request.Request(
            SHOPEE_ENDPOINT,
            data=corpo.encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": cabecalho},
            method="POST",
        )
        try:
            with urllib.request.urlopen(pedido, timeout=30) as resposta:
                dados = json.loads(resposta.read().decode("utf-8"))
        except Exception as erro:
            print(f"Erro ao falar com a API da Shopee: {erro}")
            return None
        erros = dados.get("errors")
        if erros:
            for erro in erros:
                extensoes = erro.get("extensions") or {}
                print(f"A Shopee respondeu com erro {extensoes.get('code', '?')}: {erro.get('message', '')}")
            if ordem == "timestamp_primeiro" and any(
                str((erro.get("extensions") or {}).get("code", "")) == "10020" for erro in erros
            ):
                continue
            return None
        return dados.get("data") or {}
    return None


def _buscar_produto_por_api(shopid, itemid):
    """Busca UM produto na API de afiliados pelo shopId + itemId."""
    _token, _chat, app_id, app_secret = _carregar_env()
    if not app_id or not app_secret or app_id == "SEU_APP_ID_AQUI" or app_secret == "SEU_APP_SECRET_AQUI":
        return None
    consulta = (
        "query { productOfferV2(shopId: "
        f"{int(shopid)}, itemId: {int(itemid)}, page: 1, limit: 1) "
        "{ nodes { itemId shopId productName imageUrl priceMin priceMax "
        "priceDiscountRate productLink offerLink commissionRate "
        "sales ratingStar productCatIds } "
        "pageInfo { hasNextPage } } }"
    )
    dados = _chamar_api_shopee(consulta, app_id, app_secret)
    if not dados:
        return None
    nos = (dados.get("productOfferV2") or {}).get("nodes") or []
    if not nos:
        return None
    no = nos[0]
    try:
        if int(no.get("itemId") or 0) != int(itemid):
            return None
    except (TypeError, ValueError):
        return None
    nome = str(no.get("productName") or "").strip()
    try:
        preco_novo = float(no.get("priceMin") or 0)
    except (TypeError, ValueError):
        preco_novo = 0
    if not nome or preco_novo <= 0:
        return None
    try:
        desconto = float(no.get("priceDiscountRate") or 0)
    except (TypeError, ValueError):
        desconto = 0
    preco_antigo = None
    if 0 < desconto < 100:
        preco_antigo = round(preco_novo / (1 - desconto / 100), 2)
    try:
        vendidos = int(no.get("sales") or 0)
    except (TypeError, ValueError):
        vendidos = 0
    categoria = None
    for codigo in no.get("productCatIds") or []:
        if codigo in CATEGORIAS_SHOPEE:
            categoria = CATEGORIAS_SHOPEE[codigo]
            break
    produto = {
        "nome": nome,
        "imagem": (no.get("imageUrl") or "").strip() or None,
        "preco_novo": round(preco_novo, 2),
        "preco_antigo": preco_antigo,
        "desconto": round(desconto) if desconto else None,
        "vendidos": vendidos,
        "categoria": categoria,
        "link_afiliado": (no.get("offerLink") or "").strip() or None,
        "shopid": shopid,
        "itemid": itemid,
    }
    try:
        avaliacao = float(no.get("ratingStar") or 0)
    except (TypeError, ValueError):
        avaliacao = 0
    if avaliacao > 0:
        produto["avaliacao"] = round(avaliacao, 1)
    try:
        taxa_comissao = float(no.get("commissionRate") or 0)
    except (TypeError, ValueError):
        taxa_comissao = 0
    if taxa_comissao > 0:
        # A API pode mandar a taxa como fração (0.16) ou percentual (16).
        percentual = taxa_comissao * 100 if taxa_comissao <= 1 else taxa_comissao
        produto["comissao_percentual"] = round(percentual, 2)
    return produto


CABECALHOS_NAVEGADOR = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0 Safari/537.36",
    "Accept-Language": "pt-BR,pt;q=0.9",
}


def _baixar(url, cabecalhos=None, timeout=20):
    """Baixa uma URL como se fosse um navegador e devolve (texto, url_final)."""
    cabecalhos = dict(CABECALHOS_NAVEGADOR)
    if cabecalhos:
        cabecalhos.update(cabecalhos)
    pedido = urllib.request.Request(url, headers=cabecalhos)
    with urllib.request.urlopen(pedido, timeout=timeout) as resposta:
        corpo = resposta.read().decode("utf-8", errors="ignore")
        return corpo, resposta.geturl()


def _extrair_ids(url):
    """Tira shopid e itemid de um endereço da Shopee."""
    padroes = [
        r"/product/(\d+)/(\d+)",
        r"/i\.(\d+)\.(\d+)",
        r"/[^/?]+\/(\d{6,})/(\d{6,})",
        r"[?&]shopid=(\d+)[^&]*[?&]itemid=(\d+)",
    ]
    for padrao in padroes:
        achado = re.search(padrao, url)
        if achado:
            return achado.group(1), achado.group(2)
    return None, None


def _preco_shopee(valor):
    """A API da Shopee devolve o preço em centavos x 1000."""
    try:
        preco = float(valor) / 100000
    except (TypeError, ValueError):
        return None
    return round(preco, 2) if preco > 0 else None


def _imagem_shopee(imagem):
    """Monta o endereço completo da foto do produto."""
    if not imagem:
        return None
    imagem = str(imagem).strip()
    if imagem.startswith("http"):
        return imagem
    return "https://down-br.img.susercontent.com/file/" + imagem.lstrip("/")


def _texto_da_pagina(texto, padrao):
    """Pega o primeiro valor de um padrão (og:title, og:image, etc.)."""
    achado = re.search(padrao, texto, re.IGNORECASE)
    if achado:
        return html.unescape(achado.group(1)).strip()
    return None


def _preco_do_texto(texto):
    """Acha um preço no texto da página, tipo R$ 1.234,56."""
    achado = re.search(r"R\$\s*([\d\.]+,\d{2})", texto)
    if not achado:
        return None
    try:
        return float(achado.group(1).replace(".", "").replace(",", "."))
    except ValueError:
        return None


def buscar_produto_shopee(link):
    """Busca os dados de um produto só pelo link de afiliado da Shopee.

    Devolve dict com nome, imagem, preco_novo, preco_antigo, desconto,
    vendidos, categoria, link_afiliado, shopid e itemid.
    Se não der para ler, levanta ValueError com mensagem em português.
    """
    link = (link or "").strip()
    if not link:
        raise ValueError("Cole o link de afiliado da Shopee.")
    if "shopee.com.br" not in link:
        raise ValueError("Esse link não parece ser da Shopee. Cole um link da Shopee (s.shopee.com.br ou shopee.com.br).")
    try:
        _corpo, url_final = _baixar(link)
    except urllib.error.HTTPError as erro:
        raise ValueError(f"A Shopee respondeu com erro {erro.code} ao abrir o link. Tente de novo ou preencha os campos à mão.")
    except Exception:
        raise ValueError("Não consegui abrir esse link. Confira se o link está certo e se a internet está funcionando, ou preencha os campos à mão.")
    shopid, itemid = _extrair_ids(url_final)
    if not shopid or not itemid:
        raise ValueError("Não consegui encontrar o produto nesse link. Confira se o link abre a página de um produto na Shopee, ou preencha os campos à mão.")
    url_produto = f"https://shopee.com.br/product/{shopid}/{itemid}"
    produto_api = _buscar_produto_por_api(shopid, itemid)
    if produto_api:
        if not produto_api.get("link_afiliado"):
            produto_api["link_afiliado"] = link
        return produto_api
    # Reserva: API pública + página (a Shopee bloqueia com 403 às vezes).
    cabecalhos_api = dict(CABECALHOS_NAVEGADOR)
    cabecalhos_api.update({
        "Accept": "application/json, text/plain, */*",
        "Referer": url_produto,
        "X-Requested-With": "XMLHttpRequest",
    })
    for caminho_api in ("api/v4/item/get", "api/v4/pdp/get"):
        url_api = f"https://shopee.com.br/{caminho_api}?itemid={itemid}&shopid={shopid}"
        try:
            corpo, _ = _baixar(url_api, cabecalhos_api)
            dados = json.loads(corpo).get("data") or {}
        except Exception:
            continue
        nome = (dados.get("name") or "").strip()
        if not nome:
            continue
        imagens = dados.get("images") or []
        imagem = _imagem_shopee(imagens[0] if imagens else dados.get("image"))
        preco_novo = _preco_shopee(dados.get("price") or dados.get("price_min"))
        preco_antigo = None
        for campo in ("price_before_discount", "original_price", "price_max"):
            preco_antigo = _preco_shopee(dados.get(campo))
            if preco_antigo and preco_novo and preco_antigo > preco_novo:
                break
            preco_antigo = None
        vendidos = dados.get("historical_sold")
        try:
            vendidos = int(vendidos) if vendidos is not None else None
        except (TypeError, ValueError):
            vendidos = None
        categorias = dados.get("categories") or []
        categoria = None
        if categorias:
            nomes = [str(c.get("display_name") or c.get("name") or "").strip()
                     for c in categorias if isinstance(c, dict)]
            nomes = [n for n in nomes if n]
            categoria = " > ".join(nomes) if nomes else None
        desconto = None
        if preco_antigo and preco_novo and preco_antigo > preco_novo:
            desconto = round((1 - preco_novo / preco_antigo) * 100)
        return {
            "nome": nome, "imagem": imagem, "preco_novo": preco_novo,
            "preco_antigo": preco_antigo, "desconto": desconto,
            "vendidos": vendidos, "categoria": categoria,
            "link_afiliado": link, "shopid": shopid, "itemid": itemid,
        }
    try:
        corpo, _ = _baixar(url_produto)
    except Exception:
        corpo = ""
    if corpo:
        nome = (_texto_da_pagina(corpo, r'<meta[^>]+property="og:title"[^>]+content="([^"]+)"')
                or _texto_da_pagina(corpo, r'<meta[^>]+content="([^"]+)"[^>]+property="og:title"')
                or _texto_da_pagina(corpo, r"<title>([^<]+)</title>"))
        imagem = (_texto_da_pagina(corpo, r'<meta[^>]+property="og:image"[^>]+content="([^"]+)"')
                  or _texto_da_pagina(corpo, r'<meta[^>]+content="([^"]+)"[^>]+property="og:image"'))
        preco_novo = _preco_do_texto(corpo)
        vendidos = None
        achado_vendidos = re.search(r"historical_sold[^0-9]{0,5}(\d+)", corpo)
        if achado_vendidos:
            vendidos = int(achado_vendidos.group(1))
        if nome:
            nome = nome.replace(" | Shopee Brasil", "").replace(" | Shopee", "").strip()
            return {
                "nome": nome, "imagem": imagem, "preco_novo": preco_novo,
                "preco_antigo": None, "desconto": None, "vendidos": vendidos,
                "categoria": None, "link_afiliado": link,
                "shopid": shopid, "itemid": itemid,
            }
    raise ValueError(
        "A Shopee bloqueou a leitura automática desse produto e a API de "
        "afiliados não devolveu ele — pode ser um produto sem oferta de "
        "afiliado, ou o App ID/Secret não está no .env. "
        "Preencha os campos abaixo à mão — o nome, os preços e o link."
    )


# ---------------------------------------------------------------------------
# Testar conexão com o grupo (Telegram) e Estatísticas
# ---------------------------------------------------------------------------

def testar_conexao_telegram(grupo, chat_id):
    """Salva o ID do grupo e manda uma mensagem de teste no Telegram.

    Devolve (ok, mensagem). Se o bot não for admin ou o ID estiver
    errado, o Telegram responde com erro e a mensagem explica.
    """
    chat_id = (chat_id or "").strip()
    if not chat_id:
        return False, "Digite o ID do grupo (começa com -100...)."
    if not chat_id.startswith("-"):
        return False, "O ID do grupo começa com -100... Pegue ele com o @getmyid_bot dentro do grupo."
    config = carregar_config(grupo)
    config["telegram_chat_id"] = chat_id
    salvar_config(grupo, config)
    token, _chat_env, _app, _sec = _carregar_env()
    if not token:
        return False, "ID salvo, mas falta o token do bot no .env — não consegui mandar a mensagem de teste."
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    dados = urllib.parse.urlencode(
        {"chat_id": chat_id,
         "text": "Teste do AureonBot! Se você está lendo isso, o bot está conectado a este grupo."}
    ).encode("utf-8")
    pedido = urllib.request.Request(url, data=dados)
    try:
        with urllib.request.urlopen(pedido, timeout=30) as resposta:
            resultado = json.loads(resposta.read().decode("utf-8"))
    except Exception as erro:
        return False, f"ID salvo, mas não consegui mandar a mensagem: {erro}. Confira se o bot é administrador do grupo."
    if resultado.get("ok"):
        return True, "Conexão ok! A mensagem de teste chegou no grupo."
    descricao = (resultado.get("description") or "erro do Telegram")
    return False, f"ID salvo, mas o Telegram respondeu: {descricao}. Confira se o bot é administrador do grupo."


def _bot_main():
    """Importa o main.py (para as estatísticas). Devolve o módulo ou None."""
    try:
        if PASTA not in sys.path:
            sys.path.insert(0, PASTA)
        import main as bot
        return bot
    except Exception as erro:
        print(f"Não consegui carregar o main.py: {erro}")
        return None


def buscar_estatisticas(dias=30, atualizar=False):
    """Estatísticas reais via conversionReport (cache de 1h em arquivo).

    Devolve (estatísticas, erro). Cliques sempre None: a API não
    devolve cliques — nunca inventar número. Sem dados ou com erro,
    devolve zeros/traços e o erro em português.
    """
    dias = max(1, min(int(dias or 30), 90))
    caminho_cache = os.path.join(PASTA, f"estatisticas-{dias}d.json")
    if not atualizar:
        try:
            with open(caminho_cache, encoding="utf-8") as arquivo:
                cache = json.load(arquivo)
            if time.time() - float(cache.get("quando", 0)) < 3600:
                return cache.get("estatisticas") or {}, cache.get("erro")
        except (FileNotFoundError, ValueError, KeyError, TypeError):
            pass
    bot = _bot_main()
    if bot is None:
        erro = "Não consegui carregar o main.py para buscar as estatísticas."
        return {"pedidos": 0, "itens_vendidos": 0, "valor_pedidos": 0,
                "comissao_estimada": 0, "novos_compradores": 0,
                "pedidos_por_status": {}, "top5": [], "cliques": None}, erro
    est, erro = bot.buscar_estatisticas(dias)
    try:
        with open(caminho_cache, "w", encoding="utf-8") as arquivo:
            json.dump({"quando": time.time(), "estatisticas": est, "erro": erro},
                      arquivo, ensure_ascii=False)
    except OSError:
        pass
    return est, erro


# ---------------------------------------------------------------------------
# Página (HTML) — dashboard de tela cheia, minimalista
# ---------------------------------------------------------------------------

CSS = """
* { box-sizing: border-box; }
body { margin: 0; font-family: "Segoe UI", system-ui, -apple-system, "Helvetica Neue", Arial, sans-serif; background: radial-gradient(1100px 480px at 75% -10%, rgba(47,230,167,0.08), transparent 60%), #05080a; color: #f2f5f3; }
a { color: #2fe6a7; text-decoration: none; }
.sidebar { position: fixed; left: 0; top: 0; bottom: 0; width: 240px; background: #0a0f0c; border-right: 1px solid #1c2420; padding: 20px 14px; overflow-y: auto; }
.logo { display: flex; align-items: center; gap: 8px; font-size: 20px; font-weight: 800; margin: 4px 8px 20px; }
.logo span { color: #2fe6a7; }
.menu a { display: flex; align-items: center; gap: 10px; padding: 10px 12px; border-radius: 12px; color: #c9d4cd; margin-bottom: 4px; }
.menu a.ativo { background: #0e2b1f; color: #2fe6a7; border: 1px solid #1d5c40; }
.menu .secao { font-size: 11px; letter-spacing: 2px; color: #6b7a70; margin: 18px 8px 8px; }
.main { margin-left: 240px; padding: 20px 28px 40px; min-height: 100vh; }
.topo { display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; margin-bottom: 20px; }
.topo h1 { margin: 0; font-size: 27px; font-weight: 800; letter-spacing: -0.02em; }
.topo h1 span { color: #2fe6a7; }
.pill { display: inline-flex; align-items: center; gap: 6px; line-height: 1; padding: 7px 14px; border-radius: 999px; font-size: 13px; font-weight: 700; letter-spacing: .04em; }
.pill.on { background: linear-gradient(180deg, #123f2c, #0e2b1f); color: #2fe6a7; border: 1px solid #1d5c40; box-shadow: 0 0 16px rgba(47,230,167,0.20); }
.pill.off { background: #2a1414; color: #f08a8a; border: 1px solid #5c1d1d; }
.grade { display: grid; gap: 14px; }
.g2 { grid-template-columns: repeat(2, 1fr); }
.g4 { grid-template-columns: repeat(4, 1fr); }
.gprod { grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: 16px; }
.cartao { background: linear-gradient(180deg, rgba(255,255,255,0.045), rgba(255,255,255,0.015)); border: 1px solid rgba(255,255,255,0.08); border-radius: 20px; padding: 18px; box-shadow: 0 10px 28px rgba(0,0,0,0.35); backdrop-filter: blur(6px); }
.cartao h2 { margin: 0 0 6px; font-size: 17px; font-weight: 800; letter-spacing: -0.01em; }
.cartao h3 { margin: 0 0 4px; font-size: 15px; }
.num { font-size: 30px; font-weight: 800; letter-spacing: -0.02em; font-variant-numeric: tabular-nums; }
.muted { color: #93a89b; font-size: 14px; }
label { display: block; font-weight: 700; margin: 12px 0 6px; font-size: 14px; }
input, select { width: 100%; padding: 11px 12px; border: 1px solid #2a352e; border-radius: 12px; font-size: 15px; background: rgba(10,15,12,0.7); color: #f2f5f3; }
input:focus { outline: none; border-color: #2fe6a7; box-shadow: 0 0 0 3px rgba(47,230,167,0.15); }
.btn { border: none; border-radius: 999px; padding: 11px 18px; font-size: 15px; font-weight: 700; cursor: pointer; background: linear-gradient(180deg, #3ff0b1, #2fe6a7); color: #052018; box-shadow: 0 0 0 1px rgba(47,230,167,0.35), 0 6px 18px rgba(47,230,167,0.18); transition: box-shadow .25s ease, transform .25s ease; }
.btn:hover { box-shadow: 0 0 0 1px rgba(47,230,167,0.7), 0 8px 26px rgba(47,230,167,0.35); transform: translateY(-1px); }
.btn:disabled { opacity: .55; box-shadow: none; transform: none; }
.btn.sec { background: rgba(255,255,255,0.04); color: #c9d4cd; border: 1px solid #2a352e; box-shadow: none; }
.btn.sec:hover { border-color: rgba(47,230,167,0.55); box-shadow: 0 0 14px rgba(47,230,167,0.18); color: #2fe6a7; }
.btn.perigo { background: transparent; color: #f08a8a; border: 1px solid #5c1d1d; box-shadow: none; }
.btn.perigo:hover { border-color: #f08a8a; box-shadow: 0 0 14px rgba(240,138,138,0.18); }
.btn.peq { padding: 6px 10px; font-size: 12px; }
.btn.bloco { width: 100%; margin-top: 12px; }
.aviso { background: #0e2b1f; color: #2fe6a7; border-radius: 14px; padding: 12px 14px; margin-bottom: 16px; font-weight: 700; }
.erro { background: #2a1414; color: #f08a8a; border-radius: 14px; padding: 12px 14px; margin-bottom: 16px; font-weight: 700; }
s { color: #4d9c7c; }
/* Card de produto no padrão "Produtos quentes": fundo branco, foto
   grande e INTEIRA (contain, sem corte e sem ampliar miniatura, que
   era o que deixava a imagem serrilhada), foguinho de "em alta",
   abinha verde de comissão e só Confirmar/Cancelar. */
.prod { background: #fff; color: #222; border: 1px solid #e7e7e7; border-radius: 16px; padding: 0; overflow: hidden; box-shadow: 0 2px 10px rgba(0,0,0,0.18); display: flex; flex-direction: column; transition: transform .25s ease, border-color .25s ease, box-shadow .25s ease; }
.prod:hover { transform: translateY(-3px); border-color: #ffd27a; box-shadow: 0 14px 30px rgba(0,0,0,0.35); }
.prod-foto { position: relative; background: #fff; aspect-ratio: 1 / 1; padding: 20px; display: flex; align-items: center; justify-content: center; }
.prod-foto img { width: 100%; height: 100%; object-fit: contain; object-position: center; display: block; }
.prod-foto.sem-foto { color: #aaa; font-size: 13px; font-weight: 700; }
.foguinho { position: absolute; top: 12px; right: 12px; width: 34px; height: 34px; border-radius: 50%; background: #fff3e0; border: 1px solid #ffe0b2; color: #f97316; display: flex; align-items: center; justify-content: center; }
.prod-corpo { padding: 2px 16px 16px; display: flex; flex-direction: column; gap: 7px; flex: 1; }
.prod .em-alta { font-size: 12px; color: #666; display: flex; align-items: center; gap: 5px; }
.prod .em-alta .icone { color: #f97316; }
.prod .categoria { font-size: 12px; color: #999; }
.prod .nome { font-size: 15px; font-weight: 650; line-height: 1.3; min-height: 39px; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.prod .preco { white-space: nowrap; }
.prod .preco b { color: #222; font-size: 21px; font-weight: 800; letter-spacing: -0.01em; }
.prod .preco s { color: #999; font-size: 13px; margin-right: 6px; }
.prod .info { font-size: 12px; color: #777; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.prod .comissao { background: #e9f9ee; border: 1px solid #cdeed6; border-radius: 10px; padding: 9px 11px; }
.prod .comissao small { display: block; color: #5b7a63; font-size: 11.5px; margin-bottom: 1px; }
.prod .comissao b { color: #159947; font-size: 14px; }
.prod .selo { background: #e9f9ee; color: #159947; border-color: #cdeed6; align-self: flex-start; }
.prod form { display: block; }
.prod .botoes { display: grid; grid-template-columns: 1.45fr 1fr; gap: 8px; margin-top: auto; padding-top: 6px; }
.prod .botoes.um { grid-template-columns: 1fr; }
.prod .btn { width: 100%; border-radius: 10px; padding: 12px 8px; font-size: 14px; box-shadow: none; }
.prod .btn.confirmar { background: #ffb400; border: 1px solid #ffb400; color: #1a1a1a; }
.prod .btn.confirmar:hover { background: #ffbe2e; box-shadow: 0 6px 16px rgba(255,180,0,0.35); color: #1a1a1a; }
.prod .btn.cancelar { background: #fff; border: 1px solid #ddd; color: #444; }
.prod .btn.cancelar:hover { border-color: #bbb; color: #222; box-shadow: none; }
.botoes { display: flex; gap: 6px; flex-wrap: wrap; }
table { width: 100%; border-collapse: collapse; font-size: 14px; }
th, td { text-align: left; padding: 11px 8px; border-bottom: 1px solid rgba(255,255,255,0.06); }
th { color: #93a89b; font-size: 11.5px; letter-spacing: 1.5px; text-transform: uppercase; font-weight: 700; }
tbody tr:hover td { background: rgba(47,230,167,0.04); }
.linha { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; }
.toast { position: fixed; top: 16px; right: 16px; z-index: 9999; background: #0e2b1f; color: #2fe6a7; border: 1px solid #1d5c40; border-radius: 14px; padding: 12px 16px; font-weight: 700; max-width: 90vw; box-shadow: 0 8px 24px rgba(0,0,0,.5); }
.toast.erro { background: #2a1414; color: #f08a8a; border-color: #5c1d1d; }
.check { display: flex; gap: 8px; align-items: center; margin-top: 12px; font-size: 14px; }
.check input { width: auto; }
.selo { display: inline-block; background: #0e2b1f; color: #2fe6a7; border: 1px solid #1d5c40; border-radius: 999px; padding: 2px 8px; font-size: 11px; font-weight: 700; margin-top: 4px; }
.campos { display: grid; grid-template-columns: 1fr 1fr; gap: 0 12px; }
.campos label { font-size: 12px; color: #93a89b; font-weight: 700; margin: 10px 0 4px; }
.campos input, .campos select { padding: 9px 10px; font-size: 14px; }
textarea { width: 100%; padding: 10px 12px; border: 1px solid #2a352e; border-radius: 12px; font-size: 13px; font-family: ui-monospace, "Cascadia Code", Consolas, monospace; background: rgba(10,15,12,0.7); color: #f2f5f3; resize: vertical; }
textarea:focus { outline: none; border-color: #2fe6a7; box-shadow: 0 0 0 3px rgba(47,230,167,0.15); }
details.manual { margin-top: 10px; border-top: 1px solid rgba(255,255,255,0.08); padding-top: 10px; }
details.manual summary { cursor: pointer; color: #93a89b; font-size: 13px; font-weight: 700; }
details.manual summary:hover { color: #2fe6a7; }
.linha-compacta { display: flex; gap: 8px; align-items: center; }
.linha-compacta input { flex: 1; }
.linha-compacta .btn { margin-top: 0; white-space: nowrap; }
.cabecalho-secao { display: flex; justify-content: space-between; align-items: baseline; gap: 10px; flex-wrap: wrap; }
.cabecalho-secao h2 { margin: 0; }
.secao-fila { margin-top: 14px; }
.tag { display: inline-block; padding: 3px 9px; border-radius: 999px; font-size: 12px; font-weight: 700; }
.tag.agora { background: #0e2b1f; color: #2fe6a7; border: 1px solid #1d5c40; animation: brilho 2.4s ease-in-out infinite; }
.tag.espera { background: rgba(10,15,12,0.7); color: #93a89b; border: 1px solid #2a352e; }
.tag.descanso { background: #2a1414; color: #f08a8a; border: 1px solid #5c1d1d; }
@keyframes brilho { 0%, 100% { box-shadow: 0 0 0 0 rgba(47,230,167,0.45); } 50% { box-shadow: 0 0 0 7px rgba(47,230,167,0); } }
.grupo-pills { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin-bottom: 14px; }
.grupo-pills a { display: flex; align-items: center; justify-content: center; gap: 6px; padding: 13px 10px; border-radius: 16px; border: 1px solid rgba(255,255,255,0.09); background: linear-gradient(180deg, rgba(255,255,255,0.045), rgba(255,255,255,0.015)); color: #c9d4cd; font-size: 14px; font-weight: 700; text-align: center; transition: border-color .25s ease, color .25s ease, box-shadow .25s ease, transform .25s ease; }
.grupo-pills a:hover { border-color: rgba(47,230,167,0.55); color: #2fe6a7; box-shadow: 0 0 16px rgba(47,230,167,0.20); transform: translateY(-1px); }
.grupo-pills a.ativo { background: #0e2b1f; color: #2fe6a7; border-color: #1d5c40; box-shadow: 0 0 16px rgba(47,230,167,0.18); }
.link-curto { font-family: ui-monospace, "Cascadia Code", Consolas, monospace; font-size: 13px; word-break: break-all; }
.titulo-secao { display: flex; align-items: center; gap: 12px; font-size: 21px; font-weight: 800; letter-spacing: -0.015em; margin: 24px 0 12px; }
.titulo-secao::after { content: ""; flex: 1; height: 1px; background: linear-gradient(90deg, rgba(47,230,167,0.35), transparent); }
.rotulo { font-size: 11px; letter-spacing: 2px; text-transform: uppercase; color: #6b7a70; font-weight: 700; }
.envio { display: flex; align-items: center; gap: 12px; padding: 12px 6px; border-bottom: 1px solid rgba(255,255,255,0.06); border-radius: 10px; transition: background .2s ease; }
.envio:last-child { border-bottom: none; }
.envio:hover { background: rgba(47,230,167,0.05); }
.envio .nome { flex: 1; font-weight: 650; font-size: 14.5px; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.envio .grupo { color: #93a89b; font-size: 13px; white-space: nowrap; }
.envio .vezes { color: #2fe6a7; font-weight: 800; font-size: 14px; white-space: nowrap; }
.sai-agora { border-left: 3px solid #2fe6a7; }
.sai-agora h3 { font-size: 20px; font-weight: 800; letter-spacing: -0.01em; line-height: 1.3; }
.sai-agora p { font-size: 15px; }
.sai-agora b { color: #2fe6a7; font-size: 16px; }
table.tabela-fila td:nth-child(2) { font-weight: 650; }
.cliques-bento { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin: 12px 0 6px; }
.clique-chip { background: rgba(255,255,255,0.03); border: 1px solid rgba(255,255,255,0.08); border-radius: 16px; padding: 14px; text-align: center; transition: border-color .25s ease, box-shadow .25s ease; }
.clique-chip:hover { border-color: rgba(47,230,167,0.4); box-shadow: 0 0 14px rgba(47,230,167,0.12); }
.clique-chip .num { font-size: 26px; color: #2fe6a7; }
.clique-chip .rotulo-chip { font-size: 12px; color: #93a89b; font-weight: 700; margin-top: 2px; }
.rank-lista { margin-top: 8px; }
.rank-item { display: flex; align-items: center; gap: 12px; padding: 11px 6px; border-bottom: 1px solid rgba(255,255,255,0.06); border-radius: 10px; transition: background .2s ease; }
.rank-item:last-child { border-bottom: none; }
.rank-item:hover { background: rgba(47,230,167,0.05); }
.rank-num { width: 28px; height: 28px; flex: 0 0 28px; border-radius: 50%; background: rgba(47,230,167,0.14); color: #2fe6a7; font-weight: 800; font-size: 13px; display: flex; align-items: center; justify-content: center; border: 1px solid rgba(47,230,167,0.35); }
.rank-item .nome { flex: 1; font-weight: 650; font-size: 14px; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.rank-item .grupo { color: #93a89b; font-size: 13px; white-space: nowrap; }
.rank-item .vezes { color: #2fe6a7; font-weight: 800; white-space: nowrap; }
/* Ícones minimalistas (SVG inline, estilo Lucide): herdam a cor do
   texto ao redor e ficam alinhados com ele. Nada de emoji. */
.icone { display: inline-block; vertical-align: -3px; flex: 0 0 auto; }
.menu a svg.icone { vertical-align: 0; }
.logo svg.icone { vertical-align: 0; }
.btn svg.icone { vertical-align: -3px; margin-right: 6px; }
.btn.peq svg.icone { margin-right: 4px; }
h2 svg.icone { vertical-align: -4px; margin-right: 6px; }
.rotulo-chip svg.icone { vertical-align: -3px; margin-right: 4px; }
.selo svg.icone { vertical-align: -2px; margin-right: 3px; }
.info svg.icone { vertical-align: -2px; margin-right: 2px; }
.orb-mini svg.icone { display: block; vertical-align: 0; }
.pill svg.icone { vertical-align: 0; }
/* Linha do status do grupo: rótulo, pill e botão na mesma linha,
   todos centralizados na vertical — nada um acima do outro. */
.status-linha { align-items: center; }
@media (max-width: 900px) {
  .sidebar { position: static; width: auto; border-right: none; border-bottom: 1px solid #1c2420; padding: 12px; }
  .menu a { display: inline-flex; align-items: center; gap: 6px; margin: 2px; }
  .main { margin-left: 0; padding: 16px; }
  .g4 { grid-template-columns: repeat(2, 1fr); }
  .gprod { grid-template-columns: repeat(auto-fill, minmax(210px, 1fr)); }
  .grupo-pills { grid-template-columns: repeat(2, 1fr); }
  .cliques-bento { grid-template-columns: repeat(2, 1fr); }
  .stats-nexora { grid-template-columns: repeat(2, 1fr); }
  .hero .esfera { display: none; }
  .hero h2 { font-size: 26px; }
}
/* --- NEXORA e referências: hero, estatísticas, gráfico, glow violeta ---
   O roxo/violeta é acento SECUNDÁRIO e discreto; a identidade continua
   sendo o escuro profundo com verde-menta. */
.gradiente-texto { background: linear-gradient(90deg, #2fe6a7, #a78bfa); -webkit-background-clip: text; background-clip: text; color: transparent; }
.hero { position: relative; overflow: hidden; border-radius: 24px; padding: 28px 30px; margin-bottom: 16px; background: radial-gradient(600px 220px at 85% 0%, rgba(167,139,250,0.22), transparent 60%), radial-gradient(500px 200px at 8% 100%, rgba(47,230,167,0.14), transparent 60%), linear-gradient(180deg, rgba(255,255,255,0.05), rgba(255,255,255,0.015)); border: 1px solid rgba(255,255,255,0.09); box-shadow: 0 14px 34px rgba(0,0,0,0.4); }
.hero .olho { font-size: 11px; letter-spacing: 3px; font-weight: 800; color: #a78bfa; text-transform: uppercase; }
.hero h2 { margin: 8px 0 6px; font-size: 34px; font-weight: 800; letter-spacing: -0.02em; line-height: 1.12; max-width: 580px; }
.hero p { margin: 0 0 16px; color: #b8c6bb; font-size: 15px; max-width: 520px; }
.hero .esfera { position: absolute; right: 54px; top: 50%; transform: translateY(-50%); width: 150px; height: 150px; border-radius: 50%; background: radial-gradient(circle at 32% 28%, rgba(255,255,255,0.55), rgba(255,255,255,0.08) 32%, rgba(167,139,250,0.28) 58%, rgba(47,230,167,0.16) 78%, rgba(255,255,255,0.03)); border: 1px solid rgba(255,255,255,0.22); box-shadow: 0 0 60px rgba(167,139,250,0.35), 0 0 90px rgba(47,230,167,0.14), inset 0 0 30px rgba(255,255,255,0.08); }
.stats-nexora { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; }
.stat .rotulo-stat { font-size: 11.5px; letter-spacing: 1.5px; text-transform: uppercase; color: #93a89b; font-weight: 700; }
.stat .num { font-size: 32px; }
.stat .detalhe { font-size: 12.5px; color: #2fe6a7; font-weight: 700; margin-top: 2px; }
.stat.destaque { border: 1px solid rgba(167,139,250,0.35); background: linear-gradient(180deg, rgba(167,139,250,0.08), rgba(47,230,167,0.05)); box-shadow: 0 10px 28px rgba(0,0,0,0.35), 0 0 24px rgba(167,139,250,0.08); }
.cartao.destaque { grid-column: span 2; border: 1px solid rgba(167,139,250,0.35); background: linear-gradient(180deg, rgba(167,139,250,0.08), rgba(47,230,167,0.05)); box-shadow: 0 10px 28px rgba(0,0,0,0.35), 0 0 24px rgba(167,139,250,0.08); }
.grafico { margin-top: 16px; }
.grafico svg { width: 100%; height: auto; display: block; }
.grafico .eixo { font-size: 11px; fill: #93a89b; }
.colar-link input { transition: border-color .25s ease, box-shadow .25s ease; }
.colar-link input:focus { border-color: #a78bfa; box-shadow: 0 0 0 3px rgba(167,139,250,0.22), 0 0 14px rgba(167,139,250,0.20); }
/* --- Reforma agressiva: menta + violeta em TODAS as telas (NEXORA,
   CloudPeak, VELION, SaaS). O menta continua a cor principal; o
   violeta é acento pontual. Correção 2026-12-09: menos colorido —
   o violeta saiu dos hovers e da barra lateral, ficando só onde
   faz sentido (heros, destaque, acento por grupo). --- */
/* Barra lateral: mesma estrutura e ordem, acento só no item ativo. */
.menu a:hover { background: rgba(47,230,167,0.08); color: #f2f5f3; }
.menu a.ativo { background: #0e2b1f; color: #2fe6a7; border: 1px solid #1d5c40; box-shadow: 0 0 16px rgba(47,230,167,0.18); }
.menu .secao { color: #6b7a70; }
.logo span { color: #2fe6a7; }
/* Linha de gradiente sob o topo de cada tela. */
.topo::after { content: ""; flex-basis: 100%; height: 2px; border-radius: 2px; background: linear-gradient(90deg, #2fe6a7, #a78bfa, transparent 75%); }
/* Hero por tela: mesma família do hero da inicial, com brilho próprio.
   Altura mínima e respiro à direita para a bolha (orbe) nunca
   encostar nas bordas nem no texto. */
.hero-tela { position: relative; overflow: hidden; border-radius: 24px; padding: 24px 112px 24px 28px; min-height: 132px; margin-bottom: 16px; border: 1px solid rgba(255,255,255,0.09); box-shadow: 0 14px 34px rgba(0,0,0,0.4); }
.hero-tela.menta { background: radial-gradient(560px 200px at 88% 0%, rgba(47,230,167,0.20), transparent 60%), radial-gradient(420px 180px at 5% 100%, rgba(167,139,250,0.06), transparent 60%), linear-gradient(180deg, rgba(255,255,255,0.05), rgba(255,255,255,0.015)); }
.hero-tela.violeta { background: radial-gradient(560px 200px at 88% 0%, rgba(167,139,250,0.24), transparent 60%), radial-gradient(420px 180px at 5% 100%, rgba(47,230,167,0.07), transparent 60%), linear-gradient(180deg, rgba(255,255,255,0.05), rgba(255,255,255,0.015)); }
.hero-tela.misto { background: radial-gradient(560px 200px at 88% 0%, rgba(167,139,250,0.22), transparent 60%), radial-gradient(500px 200px at 8% 100%, rgba(47,230,167,0.12), transparent 60%), linear-gradient(180deg, rgba(255,255,255,0.05), rgba(255,255,255,0.015)); }
.hero-tela .olho { font-size: 11px; letter-spacing: 3px; font-weight: 800; color: #a78bfa; text-transform: uppercase; }
.hero-tela.menta .olho { color: #2fe6a7; }
.hero-tela h2 { margin: 8px 0 6px; font-size: 30px; font-weight: 800; letter-spacing: -0.02em; line-height: 1.12; }
.hero-tela p { margin: 0; color: #b8c6bb; font-size: 15px; max-width: 640px; }
.hero-tela p + p { margin-top: 8px; }
.hero-tela .linha { margin-top: 14px; }
/* A bolha (orbe) fica PERFEITAMENTE centralizada na vertical do
   hero: top 50% + translateY(-50%), sem margem que desalinhe.
   O ícone dentro dela é centralizado pelo flex. */
.orb-mini { position: absolute; right: 28px; top: 50%; transform: translateY(-50%); width: 64px; height: 64px; line-height: 0; margin: 0; border-radius: 50%; display: flex; align-items: center; justify-content: center; background: radial-gradient(circle at 32% 28%, rgba(255,255,255,0.5), rgba(255,255,255,0.06) 34%, rgba(167,139,250,0.30) 60%, rgba(47,230,167,0.16) 80%); border: 1px solid rgba(255,255,255,0.22); box-shadow: 0 0 36px rgba(167,139,250,0.30), 0 0 50px rgba(47,230,167,0.12); }
.orb-mini.gc-casa { background: radial-gradient(circle at 32% 28%, rgba(255,255,255,0.55), rgba(47,230,167,0.32) 58%, rgba(47,230,167,0.10) 85%); box-shadow: 0 0 36px rgba(47,230,167,0.35); }
.orb-mini.gc-eletrodomesticos { background: radial-gradient(circle at 32% 28%, rgba(255,255,255,0.55), rgba(167,139,250,0.34) 58%, rgba(167,139,250,0.10) 85%); box-shadow: 0 0 36px rgba(167,139,250,0.38); }
.orb-mini.gc-eletronicos { background: radial-gradient(circle at 32% 28%, rgba(255,255,255,0.55), rgba(167,139,250,0.30) 55%, rgba(47,230,167,0.22) 82%); box-shadow: 0 0 36px rgba(167,139,250,0.32), 0 0 50px rgba(47,230,167,0.14); }
.orb-mini.gc-roupas { background: radial-gradient(circle at 32% 28%, rgba(255,255,255,0.55), rgba(47,230,167,0.28) 55%, rgba(167,139,250,0.24) 82%); box-shadow: 0 0 36px rgba(167,139,250,0.28), 0 0 50px rgba(47,230,167,0.12); }
/* Barra de acento no topo dos cartões por grupo (início, links, config). */
.gc-casa, .gc-eletrodomesticos, .gc-eletronicos, .gc-roupas { position: relative; }
.gc-casa::before, .gc-eletrodomesticos::before, .gc-eletronicos::before, .gc-roupas::before { content: ""; position: absolute; top: 0; left: 20px; right: 20px; height: 3px; border-radius: 99px; }
.gc-casa::before { background: linear-gradient(90deg, #2fe6a7, rgba(47,230,167,0.15)); }
.gc-eletrodomesticos::before { background: linear-gradient(90deg, #a78bfa, rgba(167,139,250,0.15)); }
.gc-eletronicos::before { background: linear-gradient(90deg, #2fe6a7, #a78bfa); }
.gc-roupas::before { background: linear-gradient(90deg, #a78bfa, #2fe6a7); }
.cartao.gc-casa:hover, .cartao.gc-eletrodomesticos:hover, .cartao.gc-eletronicos:hover, .cartao.gc-roupas:hover { border-color: rgba(47,230,167,0.45); box-shadow: 0 14px 32px rgba(0,0,0,0.4), 0 0 20px rgba(47,230,167,0.12); }
/* Cartões de produto: visual definido na regra .prod acima. */
/* Botão violeta (segundo acento). */
.btn.violeta { background: linear-gradient(180deg, #c4b5fd, #a78bfa); color: #1e1033; box-shadow: 0 0 0 1px rgba(167,139,250,0.45), 0 6px 18px rgba(167,139,250,0.25); }
.btn.violeta:hover { box-shadow: 0 0 0 1px rgba(167,139,250,0.8), 0 8px 26px rgba(167,139,250,0.4); }
/* Títulos de seção: variante violeta para Em divulgação. */
.titulo-secao.violeta::after { background: linear-gradient(90deg, rgba(167,139,250,0.45), transparent); }
/* Fila: "Sai agora" com brilho suave, tabela e pills só em menta. */
.sai-agora { background: radial-gradient(420px 160px at 90% 0%, rgba(167,139,250,0.14), transparent 60%), radial-gradient(380px 160px at 0% 100%, rgba(47,230,167,0.10), transparent 60%), linear-gradient(180deg, rgba(255,255,255,0.05), rgba(255,255,255,0.015)); border-left: 3px solid #a78bfa; box-shadow: 0 14px 34px rgba(0,0,0,0.4), 0 0 24px rgba(167,139,250,0.10); }
.sai-agora h3 { background: linear-gradient(90deg, #f2f5f3 55%, #2fe6a7); -webkit-background-clip: text; background-clip: text; color: transparent; }
table.tabela-fila tbody tr:hover td { background: rgba(47,230,167,0.07); }
.grupo-pills a:hover { background: rgba(47,230,167,0.12); border-color: rgba(47,230,167,0.55); box-shadow: 0 0 16px rgba(47,230,167,0.20); }
.grupo-pills a.ativo { background: #0e2b1f; color: #2fe6a7; border-color: #1d5c40; box-shadow: 0 0 16px rgba(47,230,167,0.18); }
/* Listas e chips: hover só em menta. */
.envio:hover { background: rgba(47,230,167,0.05); }
.rank-item:hover { background: rgba(47,230,167,0.05); }
.clique-chip:hover { border-color: rgba(47,230,167,0.4); box-shadow: 0 0 14px rgba(47,230,167,0.12); }
.rank-num { background: rgba(47,230,167,0.14); border-color: rgba(47,230,167,0.35); }
tbody tr:hover td { background: rgba(47,230,167,0.04); }
/* Cartão com barra em gradiente (Últimos envios, Top 5, Detalhes, info). */
.borda-grad { position: relative; }
.borda-grad::before { content: ""; position: absolute; top: 0; left: 20px; right: 20px; height: 3px; border-radius: 99px; background: linear-gradient(90deg, #2fe6a7, #a78bfa); }
@media (max-width: 900px) {
  .hero-tela h2 { font-size: 24px; }
  .hero-tela .orb-mini { display: none; }
  .hero-tela { padding: 20px; }
}
"""


def _desconto(item):
    try:
        desconto = int(item.get("desconto") or 0)
    except (TypeError, ValueError):
        desconto = 0
    if not desconto:
        try:
            antigo = float(item.get("preco_antigo") or 0)
            novo = float(item.get("preco_novo") or 0)
            if antigo > 0 and novo > 0:
                desconto = round((1 - novo / antigo) * 100)
        except (TypeError, ValueError):
            pass
    return desconto


def _preco_txt(item):
    try:
        antigo = float(item.get("preco_antigo") or 0)
    except (TypeError, ValueError):
        antigo = 0
    try:
        novo = float(item.get("preco_novo") or 0)
    except (TypeError, ValueError):
        novo = 0
    if antigo and antigo > novo:
        return f"<s>{formatar_reais(antigo)}</s> <b>{formatar_reais(novo)}</b>"
    if novo:
        return f"<b>{formatar_reais(novo)}</b>"
    return "—"


def _info_txt(item):
    """Linha de info do card: vendidos, avaliação (ícone de estrela),
    desconto e vezes postado. Só entram números aqui, então o
    retorno já é HTML seguro e não precisa de escapar no uso."""
    partes = []
    try:
        vendidos = int(item.get("vendidos") or 0)
    except (TypeError, ValueError):
        vendidos = 0
    if item.get("vendidos") is not None:
        partes.append(f"{vendidos} vendidos")
    if item.get("avaliacao"):
        try:
            avaliacao = float(item.get("avaliacao"))
        except (TypeError, ValueError):
            avaliacao = 0
        if avaliacao:
            partes.append(f"{icone('estrela', 13, cheio=True)} {avaliacao}")
    desconto = _desconto(item)
    if desconto:
        partes.append(f"-{desconto}%")
    if item.get("vezes_postado"):
        partes.append(f"postado {int(item.get('vezes_postado') or 0)}x")
    return " · ".join(partes)


def _imagem_alta_resolucao(imagem):
    """Devolve a foto no maior tamanho que a URL permite.

    A Shopee serve miniatura quando a URL traz sufixo de thumbnail
    (_tn) ou regra de resize (@resize_...). Ampliar essa miniatura no
    card era o que deixava a imagem serrilhada, então aqui a gente
    volta para o arquivo original, sem inventar endereço novo: só
    tira o sufixo conhecido de miniatura/resize.
    """
    url = str(imagem or "").strip()
    if not url:
        return ""
    url = re.sub(r"@resize_[^/?#]+", "", url)
    url = re.sub(r"_tn(?=(\.[a-zA-Z0-9]+)?([?#]|$))", "", url)
    return url


def _comissao_percentual(item):
    """Percentual de comissão do item, ou None se a Shopee não informou.

    Aceita o campo novo (comissao_percentual, já em %) e taxas cruas
    antigas (comissao_taxa/commissionRate, como fração ou percentual).
    """
    for chave in ("comissao_percentual", "comissao_taxa", "commissionRate"):
        try:
            valor = float(item.get(chave) or 0)
        except (TypeError, ValueError):
            valor = 0
        if valor > 0:
            if chave == "comissao_percentual":
                return valor
            return valor * 100 if valor <= 1 else valor
    return None


def _comissao_txt(item):
    """Abinha verde de comissão do card: % e quanto ganha no item."""
    percentual = _comissao_percentual(item)
    if percentual is None:
        return ('<div class="comissao"><small>Comissão</small>'
                '<b>Não informada pela Shopee</b></div>')
    try:
        preco = float(item.get("preco_novo") or 0)
    except (TypeError, ValueError):
        preco = 0
    ganho = preco * percentual / 100
    pct_txt = f"{percentual:.2f}".rstrip("0").rstrip(".").replace(".", ",")
    return (f'<div class="comissao"><small>Comissão {pct_txt}%</small>'
            f'<b>Você ganha ~{formatar_reais(ganho)}</b></div>')


def _cartao_produto(item, grupo, indice, aba, voltar=None):
    """Cartão de produto no padrão "Produtos quentes".

    Foto grande e inteira em fundo branco (sem corte), foguinho de
    "em alta", preço, abinha verde de comissão e só Confirmar/Cancelar
    (em divulgação, só Remover). Sem botão de loja nem de detalhes.

    O botão envia o id estável do item (não a posição na lista): depois
    que um item some da lista, a posição dos outros muda, mas o id não.
    """
    if voltar is None:
        voltar = "/?tela=grupo&grupo=" + grupo
    ident = escapar(id_estavel(item))
    imagem = _imagem_alta_resolucao(item.get("imagem", ""))
    if imagem:
        foto = (f'<div class="prod-foto"><img src="{escapar(imagem)}" '
                f'alt="{escapar(item.get("nome", ""))}" loading="lazy" '
                f'decoding="async">'
                f'<span class="foguinho" title="Em alta">'
                f'{icone("fogo", 17)}</span></div>')
    else:
        foto = (f'<div class="prod-foto sem-foto">Sem foto'
                f'<span class="foguinho" title="Em alta">'
                f'{icone("fogo", 17)}</span></div>')
    categoria = (str(item.get("categoria") or "").strip()
                 or GRUPOS.get(grupo, {}).get("nome", ""))
    selo = ""
    if aba == "aprovar" and eh_menor_preco(grupo, item):
        selo = f'<span class="selo">{icone("seta-baixo", 12)} menor preço já visto</span>'
    info = _info_txt(item)
    info_html = f'<div class="info">{info}</div>' if info else ""
    if aba == "aprovar":
        botoes = f"""
          <div class="botoes">
            <form class="ajax-form" method="post" action="/confirmar"><input type="hidden" name="grupo" value="{grupo}"><input type="hidden" name="id" value="{ident}"><input type="hidden" name="indice" value="{indice}"><input type="hidden" name="voltar" value="{escapar(voltar)}"><button class="btn confirmar" type="submit">Confirmar</button></form>
            <form class="ajax-form" method="post" action="/cancelar"><input type="hidden" name="grupo" value="{grupo}"><input type="hidden" name="id" value="{ident}"><input type="hidden" name="indice" value="{indice}"><input type="hidden" name="voltar" value="{escapar(voltar)}"><button class="btn cancelar" type="submit">Cancelar</button></form>
          </div>"""
    else:
        botoes = f"""
          <div class="botoes um">
            <form class="ajax-form" method="post" action="/remover_aprovado"><input type="hidden" name="grupo" value="{grupo}"><input type="hidden" name="id" value="{ident}"><input type="hidden" name="indice" value="{indice}"><input type="hidden" name="voltar" value="{escapar(voltar)}"><button class="btn cancelar" type="submit">Remover</button></form>
          </div>"""
    return f"""
      <div class="prod">
        {foto}
        <div class="prod-corpo">
          <div class="em-alta">{icone("fogo", 13)}<span>Em alta em {escapar(categoria)}</span></div>
          <div class="categoria">{escapar(categoria)}</div>
          <div class="nome">{escapar(item.get("nome", ""))}</div>
          <div class="preco">{_preco_txt(item)}</div>
          {info_html}
          {_comissao_txt(item)}
          {selo}
          {botoes}
        </div>
      </div>"""

def _grade_produtos(itens, grupo, aba, vazio, voltar=None):
    if not itens:
        return f'<p class="muted">{vazio}</p>'
    cards = "".join(_cartao_produto(item, grupo, i, aba, voltar)
                    for i, item in enumerate(itens))
    return f'<div class="grade gprod">{cards}</div>'


def _grafico_area(serie, dias=30):
    """Gráfico de área em SVG puro (sem biblioteca externa) da comissão
    estimada por dia, com gradiente violeta → menta (NEXORA).

    Recebe a serie_diaria do conversionReport. Sem dados (tudo zero
    ou série vazia), devolve um estado vazio bonito — nunca inventa
    números."""
    serie = (serie or [])[-dias:]
    if not serie or all(float(p.get("comissao") or 0) <= 0 for p in serie):
        return ('<div class="cartao grafico"><h2>Crescimento</h2>'
                '<p class="muted">Sem vendas ainda — quando a primeira '
                'venda chegar, o gráfico da comissão aparece aqui.</p></div>')
    largura, altura = 720, 200
    pad = 8
    topo = 22
    maximo = max(float(p.get("comissao") or 0) for p in serie) or 1
    n = len(serie)

    def px(i):
        return pad + (largura - 2 * pad) * (i / (n - 1) if n > 1 else 0.5)

    def py(v):
        return altura - pad - (altura - pad - topo) * (v / maximo)

    pontos = " ".join(
        f"{px(i):.1f},{py(float(p.get('comissao') or 0)):.1f}"
        for i, p in enumerate(serie))
    area = (f"M{pad},{altura - pad} "
            + " ".join(f"L{px(i):.1f},{py(float(p.get('comissao') or 0)):.1f}"
                       for i, p in enumerate(serie))
            + f" L{largura - pad},{altura - pad} Z")
    total = sum(float(p.get("comissao") or 0) for p in serie)
    ultimo = serie[-1]
    return (
        f'<div class="cartao grafico"><h2>Crescimento</h2>'
        f'<p class="muted">Comissão estimada por dia · últimos {n} dias · '
        f'total {formatar_reais(total)}</p>'
        f'<svg viewBox="0 0 {largura} {altura + 18}" role="img" '
        f'aria-label="Gráfico de comissão por dia">'
        '<defs>'
        '<linearGradient id="gradArea" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0%" stop-color="#a78bfa" stop-opacity="0.45"/>'
        '<stop offset="55%" stop-color="#2fe6a7" stop-opacity="0.16"/>'
        '<stop offset="100%" stop-color="#2fe6a7" stop-opacity="0"/>'
        '</linearGradient>'
        '<linearGradient id="gradLinha" x1="0" y1="0" x2="1" y2="0">'
        '<stop offset="0%" stop-color="#a78bfa"/>'
        '<stop offset="100%" stop-color="#2fe6a7"/>'
        '</linearGradient></defs>'
        f'<path d="{area}" fill="url(#gradArea)"/>'
        f'<polyline points="{pontos}" fill="none" stroke="url(#gradLinha)" '
        f'stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>'
        f'<circle cx="{px(n - 1):.1f}" cy="{py(float(ultimo.get("comissao") or 0)):.1f}" '
        f'r="4.5" fill="#2fe6a7" stroke="#05080a" stroke-width="1.5"/>'
        f'<text class="eixo" x="{pad}" y="12">{formatar_reais(maximo)}</text>'
        f'<text class="eixo" x="{pad}" y="{altura + 14}">{escapar(serie[0].get("dia", ""))}</text>'
        f'<text class="eixo" x="{largura - pad}" y="{altura + 14}" text-anchor="end">'
        f'{escapar(serie[-1].get("dia", ""))}</text>'
        '</svg></div>')


def pagina(tela="inicio", grupo="casa", periodo=30, mensagem="", erro="",
           estatisticas=None, erro_est=None):
    """Monta a página inteira do painel."""
    grupo = grupo_valido(grupo)
    tela = tela or "inicio"
    for g in GRUPOS:
        migrar_fila_para_aprovados(g)
    # Resumo de todos os grupos (para a tela inicial).
    resumo = {}
    total_pend = total_aprov = total_post = rodando_n = 0
    for g in GRUPOS:
        cfg = carregar_config(g)
        pend, aprov, post, _paus = listas_grupo(g)
        resumo[g] = {"config": cfg, "pendentes": len(pend),
                     "aprovados": len(aprov), "postados": len(post)}
        total_pend += len(pend)
        total_aprov += len(aprov)
        total_post += len(post)
        if cfg.get("rodando"):
            rodando_n += 1

    def item_menu(t, nome_icone, rotulo, href):
        classe = "ativo" if tela == t else ""
        return f'<a class="{classe}" href="{href}">{icone(nome_icone, 17)}<span>{rotulo}</span></a>'

    menu_grupos = "".join(
        f'<a class="{"ativo" if tela == "grupo" and grupo == g else ""}" '
        f'href="/?tela=grupo&grupo={g}">{icone(GRUPOS[g]["icone"], 17)}<span>{GRUPOS[g]["nome"]}</span></a>'
        for g in GRUPOS)
    sidebar = f"""
    <div class="sidebar">
      <div class="logo">{icone("bot", 22)} Aureon<span>Bot</span></div>
      <div class="menu">
        <div class="secao">MENU</div>
        {item_menu("inicio", "inicio", "Início", "/?tela=inicio")}
        <div class="secao">GRUPOS</div>
        {menu_grupos}
        <div class="secao">ACOMPANHAR</div>
        {item_menu("fila", "fila", "Fila", "/?tela=fila&grupo=" + grupo)}
        {item_menu("aprovar", "aprovar", "Para aprovar", "/?tela=aprovar")}
        {item_menu("divulgacao", "divulgacao", "Em divulgação", "/?tela=divulgacao")}
        {item_menu("estatisticas", "estatisticas", "Estatísticas", "/?tela=estatisticas")}
        {item_menu("links", "links", "Links", "/?tela=links")}
        <div class="secao">CONFIGURAR</div>
        {item_menu("config", "config", "Configurações", "/?tela=config")}
      </div>
    </div>"""

    aviso = f'<div class="aviso">{escapar(mensagem)}</div>' if mensagem else ""
    aviso_erro = f'<div class="erro">{escapar(erro)}</div>' if erro else ""

    if tela == "inicio":
        titulo = "Início"
        cartoes_grupos = ""
        for g in GRUPOS:
            r = resumo[g]
            status = "Rodando" if r["config"].get("rodando") else "Parado"
            classe = "on" if r["config"].get("rodando") else "off"
            cartoes_grupos += f"""
            <div class="cartao gc-{g}">
              <h2>{icone(GRUPOS[g]["icone"], 18)} {GRUPOS[g]["nome"]}</h2>
              <p class="muted">{r["pendentes"]} para aprovar · {r["aprovados"]} em divulgação</p>
              <div class="linha"><span class="pill {classe}">{status}</span>
              <a href="/?tela=grupo&grupo={g}"><button class="btn peq" type="button">Abrir</button></a></div>
            </div>"""
        # Últimos envios: aprovados com mais postagens, de todos os grupos.
        recentes = []
        for g in GRUPOS:
            _p, aprov, _post, _paus = listas_grupo(g)
            for item in aprov:
                recentes.append((int(item.get("vezes_postado") or 0), g, item))
        recentes.sort(key=lambda x: -x[0])
        if recentes:
            linhas = "".join(
                f'<div class="envio"><span class="nome">{escapar(item.get("nome", ""))}</span>'
                f'<span class="grupo">{GRUPOS[g]["nome"]}</span><span class="vezes">{vezes}x</span></div>'
                for vezes, g, item in recentes[:6])
            ultimos = f'<div class="cartao borda-grad"><h2>Últimos envios</h2><div class="envios">{linhas}</div></div>'
        else:
            ultimos = '<div class="cartao borda-grad"><h2>Últimos envios</h2><p class="muted">Nada enviado ainda.</p></div>'
        # Crescimento (NEXORA): comissão por dia nos últimos 30 dias,
        # a partir do conversionReport que o painel já agrega. Sem API
        # ou sem vendas, o gráfico mostra o estado vazio — nunca
        # inventa número.
        try:
            est_home, _erro_home = buscar_estatisticas(30)
            serie_home = (est_home or {}).get("serie_diaria") or []
        except Exception:
            serie_home = []
        grafico = _grafico_area(serie_home, 30)
        conteudo = f"""
        <div class="hero">
          <div class="esfera"></div>
          <div class="olho">AureonBot · Painel</div>
          <h2>Suas ofertas, <span class="gradiente-texto">vendendo</span> sozinhas.</h2>
          <p>O AureonBot busca as melhores ofertas da Shopee, você aprova e o grupo recebe tudo em rodízio — sem repetir por 3 dias.</p>
          <a href="/?tela=fila&grupo=casa"><button class="btn" type="button">Ver a fila →</button></a>
        </div>
        <div class="stats-nexora">
          <div class="cartao stat"><div class="rotulo-stat">Para aprovar</div><div class="num">{total_pend}</div><div class="detalhe">aguardando revisão</div></div>
          <div class="cartao stat destaque"><div class="rotulo-stat">Em divulgação</div><div class="num">{total_aprov}</div><div class="detalhe">em rodízio nos grupos</div></div>
          <div class="cartao stat"><div class="rotulo-stat">Já postados</div><div class="num">{total_post}</div><div class="detalhe">envios feitos</div></div>
          <div class="cartao stat"><div class="rotulo-stat">Bots rodando</div><div class="num">{rodando_n}/4</div><div class="detalhe">grupos ativos</div></div>
        </div>
        {grafico}
        <h2 class="titulo-secao">Meus grupos</h2>
        <div class="grade g4">{cartoes_grupos}</div>
        <div style="margin-top: 16px;">{ultimos}</div>"""

    elif tela == "grupo":
        config = carregar_config(grupo)
        pend, aprov, post, paus = listas_grupo(grupo)
        titulo = GRUPOS[grupo]["nome"]
        rodando = bool(config.get("rodando", True))
        status = (f'<span class="pill {"on" if rodando else "off"}">'
                  f'{icone("play", 13) if rodando else icone("pause", 13)} '
                  f'{"Rodando" if rodando else "Parado"}</span>')
        botao = (f'<form method="post" action="/desligar" style="display:inline;"><input type="hidden" name="grupo" value="{grupo}"><button class="btn sec" type="submit">{icone("pause", 15)} Parar</button></form>'
                 if rodando else
                 f'<form method="post" action="/ligar" style="display:inline;"><input type="hidden" name="grupo" value="{grupo}"><button class="btn" type="submit">{icone("play", 15)} Começar a rodar</button></form>')
        pausados_html = ""
        if paus:
            linhas = "".join(
                f'<tr><td>{escapar(item.get("nome", ""))}</td>'
                f'<td><form class="ajax-form" method="post" action="/reativar"><input type="hidden" name="grupo" value="{grupo}"><input type="hidden" name="id" value="{escapar(id_estavel(item))}"><input type="hidden" name="indice" value="{i}"><input type="hidden" name="voltar" value="{escapar("/?tela=grupo&grupo=" + grupo)}"><button class="btn peq" type="submit">Voltar a divulgar</button></form></td></tr>'
                for i, item in enumerate(paus))
            pausados_html = f'<div class="cartao"><h2>Pausados ({len(paus)})</h2><table><tr><th>Produto</th><th></th></tr>{linhas}</table></div>'
        proximo = proximo_a_sair(aprov, config.get("indice_rodizio", 0))
        if proximo:
            proximo_html = f'<p class="muted">Próximo a sair: <b style="color:#f2f5f3;">{escapar(proximo.get("nome", ""))}</b> · {_preco_txt(proximo)}</p>'
        elif aprov:
            proximo_html = '<p class="muted">Todos em divulgação estão em descanso (postados há menos de 3 dias).</p>'
        else:
            proximo_html = ""
        conteudo = f"""
        <div class="hero-tela misto">
          <div class="orb-mini gc-{grupo}">{icone(GRUPOS[grupo]["icone"], 30)}</div>
          <div class="olho">Grupo · {escapar(config.get("categoria", ""))}</div>
          <h2><span class="gradiente-texto">{escapar(GRUPOS[grupo]["nome"])}</span></h2>
          <p class="muted" id="resumo-grupo" data-grupo="{grupo}">{len(pend)} para aprovar · {len(aprov)} em divulgação · {len(post)} já postados · {config.get("intervalo_minutos", 5)} min entre mensagens</p>
          {proximo_html}
          <div class="linha status-linha"><span class="rotulo">Status</span>{status}{botao}</div>
        </div>
        <div class="linha" style="margin-bottom: 14px;">
          <form method="post" action="/buscar" style="flex:1;"><input type="hidden" name="grupo" value="{grupo}"><button class="btn bloco" type="submit">{icone("busca", 16)} Buscar novas ofertas</button></form>
          <form method="post" action="/limpar_postados" style="flex:1;" onsubmit="return confirm('Limpar o histórico de já postados? O bot pode postar os mesmos itens de novo.')"><input type="hidden" name="grupo" value="{grupo}"><button class="btn sec bloco" type="submit">Limpar histórico de já postados</button></form>
        </div>
        <div class="grade g2" style="margin-top: 14px;">
          <div class="cartao borda-grad">
            <div class="cabecalho-secao"><h2>Configurações</h2><span class="muted">do grupo</span></div>
            <form method="post" action="/salvar"><input type="hidden" name="grupo" value="{grupo}">
              <div class="campos">
                <div><label>Desconto mínimo (%)</label><input name="desconto_minimo" type="number" min="1" max="90" value="{escapar(config.get("desconto_minimo", 40))}"></div>
                <div><label>Vendas mínimas</label><input name="vendas_minimas" type="number" min="0" value="{escapar(config.get("vendas_minimas", 500))}"></div>
                <div><label>Tempo entre mensagens (min)</label><input name="intervalo_minutos" type="number" min="1" max="1440" value="{escapar(config.get("intervalo_minutos", 5))}"></div>
                <div><label>Ofertas por rodada</label><input name="ofertas_por_rodada" type="number" min="1" max="20" value="{escapar(config.get("ofertas_por_rodada", 1))}"></div>
                <div><label>Categoria</label><input name="categoria" value="{escapar(config.get("categoria", ""))}"></div>
                <div><label>Sem venda em (dias)</label><input name="pausar_sem_venda_dias" type="number" min="1" max="90" value="{escapar(config.get("pausar_sem_venda_dias", 7))}"></div>
              </div>
              <label class="check"><input type="checkbox" name="auto_aprovar" value="1" {"checked" if config.get("auto_aprovar") else ""}> Aprovar no automático <span class="muted">— os novos vão direto para divulgação</span></label>
              <label class="check"><input type="checkbox" name="pausar_sem_venda" value="1" {"checked" if config.get("pausar_sem_venda") else ""}> Pausar item sem venda</label>
              <label style="font-size:12px;color:#8fa398;font-weight:700;margin:12px 0 4px;">Modelo da mensagem</label>
              <textarea name="modelo_mensagem" rows="4" placeholder="{{titulo}}&#10;&#10;{{nome}}&#10;&#10;De {{preco_antigo}} por {{preco_novo}}&#10;&#10;{{link}}">{escapar(config.get("modelo_mensagem", ""))}</textarea>
              <small class="muted">Vazio = formato atual. Use {{titulo}} {{nome}} {{preco_antigo}} {{preco_novo}} {{link}}.</small>
              <button class="btn bloco" type="submit">Salvar</button>
            </form>
          </div>
          <div class="cartao borda-grad">
            <div class="cabecalho-secao"><h2>Colar link do produto</h2></div>
            <p class="muted" style="margin:4px 0 10px;">Cole só o link e o painel busca foto, preço e vendidos.</p>
            <div class="linha-compacta colar-link">
              <input id="link_busca" placeholder="https://s.shopee.com.br/..." autocomplete="off">
              <button class="btn" type="button" onclick="buscarProduto()">{icone("busca", 15)} Buscar</button>
            </div>
            <div id="resultado_busca"></div>
            <form method="post" action="/adicionar"><input type="hidden" name="grupo" value="{grupo}">
              <details class="manual">
                <summary>Preencher à mão</summary>
                <div class="campos">
                  <div><label>Nome do produto</label><input id="nome" name="nome" placeholder="Ex.: Air Fryer 4L" required></div>
                  <div><label>Categoria</label><input id="categoria_item" name="categoria_item" value="{escapar(config.get("categoria", ""))}"></div>
                  <div><label>Preço antigo (R$)</label><input id="preco_antigo" name="preco_antigo" placeholder="499,90" required></div>
                  <div><label>Preço novo (R$)</label><input id="preco_novo" name="preco_novo" placeholder="279,90" required></div>
                </div>
                <label style="font-size:12px;color:#8fa398;font-weight:700;margin:10px 0 4px;">Link de afiliado</label>
                <input id="link_afiliado" name="link_afiliado" placeholder="Cole o link da Shopee aqui" required>
                <input type="hidden" id="vendidos" name="vendidos" value="">
                <input type="hidden" id="imagem" name="imagem" value="">
                <input type="hidden" id="comissao_percentual" name="comissao_percentual" value="">
                <button class="btn bloco" type="submit">Adicionar para aprovar</button>
              </details>
            </form>
          </div>
        </div>
        <div class="cartao borda-grad" style="margin-top: 14px;">
          <div class="cabecalho-secao"><h2>Telegram</h2><span class="muted">@AureonBot como administrador do grupo</span></div>
          <form method="post" action="/testar-conexao"><input type="hidden" name="grupo" value="{grupo}">
            <div class="linha-compacta" style="margin-top:10px;">
              <input name="telegram_chat_id" placeholder="ID do grupo (-100...)" value="{escapar(config.get("telegram_chat_id", ""))}">
              <button class="btn" type="submit">Testar conexão</button>
            </div>
          </form>
        </div>
        <h2 class="titulo-secao" id="titulo-aprovar">Para aprovar ({len(pend)})</h2>
        {_grade_produtos(pend, grupo, "aprovar", "Nenhum item para aprovar. Clique em Buscar novas ofertas ou cole um link.")}
        <h2 class="titulo-secao" id="titulo-divulgacao">Em divulgação ({len(aprov)})</h2>
        {_grade_produtos(aprov, grupo, "divulgacao", "Nenhum item em divulgação. Confirme itens em Para aprovar.")}
        <div style="margin-top: 14px;">{pausados_html}</div>"""

    elif tela == "fila":
        titulo = "Fila"
        config_fila = carregar_config(grupo)
        _pend, aprov_fila, _post, _paus = listas_grupo(grupo)
        indice_fila = int(config_fila.get("indice_rodizio", 0) or 0)
        ordem = ordem_fila(aprov_fila, indice_fila)
        proximo = proximo_a_sair(aprov_fila, indice_fila)
        pills = "".join(
            f'<a class="{"ativo" if g == grupo else ""}" href="/?tela=fila&grupo={g}">{icone(GRUPOS[g]["icone"], 17)}<span>{GRUPOS[g]["nome"]}</span></a>'
            for g in GRUPOS)

        def _linha_fila(pos, item, destaque=False):
            codigo = registrar_link_clique(grupo, item)
            url_curta = f"http://localhost:8000/r/{codigo}"
            cliques = cliques_da_oferta(grupo, item)
            if pode_postar(item):
                tag = '<span class="tag espera">Aguardando</span>'
                if destaque:
                    tag = '<span class="tag agora">Sai agora</span>'
            else:
                tag = f'<span class="tag descanso">Em descanso — volta em {dias_descanso(item)} dia(s)</span>'
            return (f'<tr><td>{pos + 1}º</td><td>{escapar(item.get("nome", ""))}</td>'
                    f'<td>{_preco_txt(item)}</td><td>{int(item.get("vezes_postado") or 0)}x</td>'
                    f'<td>{cliques}</td><td>{tag}</td>'
                    f'<td><span class="link-curto">{url_curta}</span> '
                    f'<button class="btn sec peq" type="button" onclick="copiarLink(\'{url_curta}\', this)">{icone("copiar", 13)} Copiar</button></td></tr>')

        if proximo:
            codigo_p = registrar_link_clique(grupo, proximo)
            url_p = f"http://localhost:8000/r/{codigo_p}"
            sai_agora = f"""
            <div class="cartao sai-agora"><div class="cabecalho-secao"><h2>Sai agora</h2><span class="tag agora">próximo envio</span></div>
              <h3 style="margin-top:10px;">{escapar(proximo.get("nome", ""))}</h3>
              <p>{_preco_txt(proximo)} · postado {int(proximo.get("vezes_postado") or 0)}x · {cliques_da_oferta(grupo, proximo)} cliques</p>
              <p><span class="link-curto">{url_p}</span> <button class="btn sec peq" type="button" onclick="copiarLink('{url_p}', this)">{icone("copiar", 13)} Copiar link curto</button></p>
            </div>"""
        elif aprov_fila:
            sai_agora = '<div class="cartao"><h2>Sai agora</h2><p class="muted">Todos em divulgação estão em descanso (postados há menos de 3 dias). A fila volta sozinha quando o prazo passar.</p></div>'
        else:
            sai_agora = '<div class="cartao"><h2>Sai agora</h2><p class="muted">Nenhum item em divulgação. Confirme itens em Para aprovar.</p></div>'
        if ordem:
            linhas_depois = "".join(
                _linha_fila(i, item, destaque=(proximo is not None and item is proximo))
                for i, (_pos, item) in enumerate(ordem))
            vem_depois = f"""
            <div class="cartao secao-fila"><h2>Vem depois</h2>
              <p class="muted">Na ordem do rodízio. Item em descanso é pulado na rodada e volta quando o prazo de 3 dias passar.</p>
              <table class="tabela-fila"><tr><th>#</th><th>Produto</th><th>Preço</th><th>Postado</th><th>Cliques</th><th>Status</th><th>Link curto</th></tr>{linhas_depois}</table>
            </div>"""
        else:
            vem_depois = ""
        ja_foi_itens = [it for it in aprov_fila if int(it.get("vezes_postado") or 0) > 0]
        ja_foi_itens.sort(key=lambda it: -_ultima_postagem(it))
        if ja_foi_itens:
            def _data(ts):
                try:
                    return time.strftime("%d/%m %H:%M", time.localtime(float(ts)))
                except (TypeError, ValueError):
                    return "—"
            linhas_foi = "".join(
                f'<tr><td>{escapar(it.get("nome", ""))}</td><td>{int(it.get("vezes_postado") or 0)}x</td>'
                f'<td>{_data(_ultima_postagem(it))}</td><td>{cliques_da_oferta(grupo, it)}</td></tr>'
                for it in ja_foi_itens)
            ja_foi = f"""
            <div class="cartao secao-fila"><h2>Já foi</h2>
              <table><tr><th>Produto</th><th>Vezes postado</th><th>Última postagem</th><th>Cliques</th></tr>{linhas_foi}</table>
            </div>"""
        else:
            ja_foi = '<div class="cartao secao-fila"><h2>Já foi</h2><p class="muted">Nada postado ainda neste grupo.</p></div>'
        conteudo = f"""
        <div class="hero-tela misto">
          <div class="orb-mini">{icone("fila", 30)}</div>
          <div class="olho">Fila em tempo real</div>
          <h2>A fila do grupo</h2>
          <p>O que sai agora, o que vem depois e o que já foi — sem repetir a mesma oferta por 3 dias.</p>
        </div>
        <div class="grupo-pills">{pills}</div>
        <p class="muted">Cliques: — (o bot posta o link direto da Shopee no grupo. Os cliques só são contados quando alguém abre o link curto do painel — e o painel roda só no seu PC, então por enquanto fica —. Para contar de verdade, o painel precisa estar na internet.)</p>
        {sai_agora}
        {vem_depois}
        {ja_foi}"""

    elif tela == "links":
        titulo = "Links"
        cartoes_links = ""
        for g in GRUPOS:
            cfg_g = carregar_config(g)
            _p, aprov_g, _post, _paus = listas_grupo(g)
            convite = cfg_g.get("link_convite", "")
            cartoes_links += f"""
            <div class="cartao gc-{g}">
              <h2>{icone(GRUPOS[g]["icone"], 18)} {GRUPOS[g]["nome"]}</h2>
              <p class="muted">{len(aprov_g)} em divulgação · {total_cliques_grupo(g)} cliques contados</p>
              <form method="post" action="/salvar-convite"><input type="hidden" name="grupo" value="{g}"><input type="hidden" name="voltar" value="/?tela=links">
                <label style="font-size:12px;color:#8fa398;font-weight:700;">Link de convite do grupo</label>
                <div class="linha-compacta" style="margin-top:4px;">
                  <input name="link_convite" placeholder="https://t.me/..." value="{escapar(convite)}">
                  <button class="btn" type="submit">Salvar</button>
                </div>
              </form>
              <div style="margin-top:10px;"><button class="btn sec peq" type="button" onclick="copiarLink('{escapar(convite)}', this)" {"disabled" if not convite else ""}>{icone("copiar", 13)} Copiar link de convite</button>
              <a href="{escapar(convite)}" target="_blank" rel="noopener"><button class="btn violeta peq" type="button" {"disabled" if not convite else ""}>{icone("externo", 13)} Abrir grupo</button></a></div>
            </div>"""
        conteudo = f"""
        <div class="hero-tela violeta">
          <div class="orb-mini">{icone("links", 30)}</div>
          <div class="olho">Divulgação · todos os grupos</div>
          <h2>Seus <span class="gradiente-texto">links</span></h2>
          <p>Os links de convite dos seus grupos, tudo num lugar só. Cole o link de convite de cada grupo (t.me/...) e copie quando precisar divulgar.</p>
        </div>
        <div class="grade g2">{cartoes_links}</div>"""

    elif tela in ("aprovar", "divulgacao"):
        titulo = "Para aprovar" if tela == "aprovar" else "Em divulgação"
        aba = "aprovar" if tela == "aprovar" else "divulgacao"
        secoes = ""
        total_itens = 0
        for g in GRUPOS:
            pend, aprov, _post, _paus = listas_grupo(g)
            itens = pend if tela == "aprovar" else aprov
            total_itens += len(itens)
            secoes += f'<h2 class="titulo-secao{" violeta" if tela == "divulgacao" else ""}">{icone(GRUPOS[g]["icone"], 20)} {GRUPOS[g]["nome"]} ({len(itens)})</h2>'
            secoes += _grade_produtos(itens, g, aba, "Nenhum item aqui.",
                                      voltar="/?tela=aprovar" if tela == "aprovar" else "/?tela=divulgacao")
        if tela == "aprovar":
            hero_ap = f"""
        <div class="hero-tela menta">
          <div class="orb-mini">{icone("aprovar", 30)}</div>
          <div class="olho">Aprovação · todos os grupos</div>
          <h2>Para <span class="gradiente-texto">aprovar</span></h2>
          <p>Confira cada oferta e confirme só as que valem a pena — as confirmadas entram na fila e saem em rodízio, sem repetir por 3 dias.</p>
          <div class="linha"><span class="pill on">{total_itens} aguardando revisão</span></div>
        </div>"""
        else:
            hero_ap = f"""
        <div class="hero-tela violeta">
          <div class="orb-mini">{icone("divulgacao", 30)}</div>
          <div class="olho">Divulgação · todos os grupos</div>
          <h2>Em <span class="gradiente-texto">divulgação</span></h2>
          <p>O que o bot já está postando em rodízio nos grupos — cada item sai na vez dele.</p>
          <div class="linha"><span class="pill on">{total_itens} em divulgação</span></div>
        </div>"""
        conteudo = hero_ap + secoes

    elif tela == "estatisticas":
        titulo = "Estatísticas"
        if estatisticas is None:
            estatisticas, erro_est = buscar_estatisticas(periodo)
        periodos = "".join(
            f'<a href="/?tela=estatisticas&periodo={d}"><button class="btn {"peq" if d != periodo else "peq"}" type="button" style="{"background:#2fe6a7;color:#052018;" if d == periodo else ""}">{rotulo}</button></a>'
            for d, rotulo in ((1, "Hoje"), (7, "7 dias"), (30, "30 dias"), (90, "90 dias")))
        cliques = estatisticas.get("cliques")
        cliques_txt = "—" if cliques is None else str(cliques)
        top5 = estatisticas.get("top5") or []
        if top5:
            linhas = "".join(
                f'<tr><td>{escapar(p.get("nome", ""))}</td><td>{p.get("vendidos", 0)}</td>'
                f'<td>{formatar_reais(p.get("comissao", 0))}</td><td>—</td></tr>'
                for p in top5)
        else:
            linhas = "".join('<tr><td>—</td><td>—</td><td>—</td><td>—</td></tr>' for _ in range(5))
        aviso_est = f'<div class="erro">{escapar(erro_est)}</div>' if erro_est else ""
        cliques_chips = "".join(
            f'<div class="clique-chip"><div class="num">{total_cliques_grupo(g)}</div>'
            f'<div class="rotulo-chip">{icone(GRUPOS[g]["icone"], 14)} {GRUPOS[g]["nome"]}</div></div>'
            for g in GRUPOS)
        top_c = top_cliques(limite=5)
        if top_c:
            linhas_c = "".join(
                f'<div class="rank-item"><span class="rank-num">{i + 1}</span>'
                f'<span class="nome">{escapar(c.get("nome", ""))}</span>'
                f'<span class="grupo">{GRUPOS[c["grupo"]]["nome"]}</span>'
                f'<span class="vezes">{c.get("cliques", 0)} cliques</span></div>'
                for i, c in enumerate(top_c))
        else:
            linhas_c = '<p class="muted">Nenhum clique contado ainda.</p>'
        conteudo = f"""
        <div class="hero-tela misto">
          <div class="orb-mini">{icone("estatisticas", 30)}</div>
          <div class="olho">Estatísticas · Shopee</div>
          <h2>O que está <span class="gradiente-texto">vendendo</span></h2>
          <p>Pedidos, comissão e cliques — valores estimados da API da Shopee, atualizados 1x por dia.</p>
        </div>
        {aviso_est}
        <div class="linha" style="margin-bottom: 14px;"><div class="linha">{periodos}</div>
        <a href="/?tela=estatisticas&periodo={periodo}&atualizar=1"><button class="btn sec peq" type="button">Atualizar</button></a></div>
        <p class="muted">Valores estimados. A Shopee atualiza 1x por dia, com até 24h de atraso.</p>
        <div class="grade g4">
          <div class="cartao"><div class="muted">Cliques</div><div class="num">{cliques_txt}</div><div class="muted">não disponível pela API</div></div>
          <div class="cartao"><div class="muted">Pedido</div><div class="num">{estatisticas.get("pedidos", 0)}</div></div>
          <div class="cartao destaque"><div class="muted">Comissão est. (R$)</div><div class="num">{formatar_reais(estatisticas.get("comissao_estimada", 0))}</div></div>
          <div class="cartao"><div class="muted">Itens vendidos</div><div class="num">{estatisticas.get("itens_vendidos", 0)}</div></div>
          <div class="cartao"><div class="muted">Valor do pedido (R$)</div><div class="num">{formatar_reais(estatisticas.get("valor_pedidos", 0))}</div></div>
          <div class="cartao"><div class="muted">Novos compradores</div><div class="num">{estatisticas.get("novos_compradores", 0)}</div></div>
        </div>
        <div class="cartao borda-grad" style="margin-top: 14px;"><h2>Detalhes de cliques</h2><p class="muted">Cliques por origem não estão disponíveis pela API da Shopee.</p></div>
        <div class="cartao borda-grad" style="margin-top: 14px;"><h2>Meus Top 5 produtos</h2>
        <table><tr><th>Produto</th><th>Itens vendidos</th><th>Comissão est. (R$)</th><th>Ação</th></tr>{linhas}</table></div>
        <div class="cartao" style="margin-top: 14px;"><h2>Cliques pelos links do painel</h2>
        <p class="muted">O bot posta o link direto da Shopee no grupo, então esses cliques só contam quando alguém abre o link curto do painel (/r/...). O painel roda só no seu PC (localhost), então por enquanto fica —. Para contar de verdade, o painel precisa estar na internet.</p>
        <div class="cliques-bento">{cliques_chips}</div>
        <h3 style="margin-top: 16px;">Ofertas mais clicadas</h3>
        <div class="rank-lista">{linhas_c}</div></div>"""

    elif tela == "config":
        titulo = "Configurações"
        cartoes_cfg = ""
        for g in GRUPOS:
            cfg_g = carregar_config(g)
            pend_g, aprov_g, post_g, _paus = listas_grupo(g)
            rodando_g = bool(cfg_g.get("rodando", True))
            cartoes_cfg += (
                f'<div class="cartao gc-{g}"><div class="cabecalho-secao"><h2>{icone(GRUPOS[g]["icone"], 18)} {GRUPOS[g]["nome"]}</h2>'
                f'<span class="pill {"on" if rodando_g else "off"}">{icone("play", 12) if rodando_g else icone("pause", 12)} {"Rodando" if rodando_g else "Parado"}</span></div>'
                f'<p class="muted">{GRUPOS[g]["categoria"]} · {cfg_g.get("desconto_minimo", 40)}% · '
                f'{cfg_g.get("vendas_minimas", 500)} vendidos · {cfg_g.get("intervalo_minutos", 5)} min</p>'
                f'<p class="muted">{len(pend_g)} para aprovar · {len(aprov_g)} em divulgação · {len(post_g)} já postados</p>'
                f'<a href="/?tela=grupo&grupo={g}"><button class="btn violeta peq" type="button">Abrir configurações</button></a></div>')
        conteudo = f'''<div class="hero-tela menta">
          <div class="orb-mini">{icone("config", 30)}</div>
          <div class="olho">Configurações · todos os grupos</div>
          <h2>Ajuste fino</h2>
          <p>Desconto mínimo, vendas, intervalo entre mensagens e modo automático de cada grupo.</p>
        </div>
        <div class="grade g2">{cartoes_cfg}</div>
        <div class="grade g2" style="margin-top: 14px;">
          <div class="cartao borda-grad"><h2>{icone("calendario", 18)} Agendador de Tarefas</h2>
          <p class="muted">Para o bot publicar sozinho, crie uma tarefa no Agendador de Tarefas do Windows por grupo: <b>py main.py --grupo casa</b> — troque o grupo em cada tarefa.</p></div>
          <div class="cartao borda-grad"><h2>{icone("dica", 18)} Dica</h2>
          <p class="muted">Deixe o painel em “Rodando” e o PC ligado no horário das tarefas. Itens confirmados em “Para aprovar” entram na fila e saem em rodízio, sem repetir por 3 dias.</p></div>
        </div>'''

    else:
        titulo = "Início"
        conteudo = '<p class="muted">Tela não encontrada.</p>'

    config_atual = carregar_config(grupo)
    status_geral = "Rodando" if config_atual.get("rodando") else "Parado"
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AureonBot — {escapar(titulo)}</title>
<style>{CSS}</style>
</head>
<body>
{sidebar}
<div class="main">
  <div class="topo"><h1>{escapar(titulo)}</h1><span class="pill {"on" if config_atual.get("rodando") else "off"}">{status_geral}</span></div>
  {aviso}{aviso_erro}
  {conteudo}
</div>
<script>
  var CATEGORIA_BOT = {json.dumps(config_atual.get("categoria", ""), ensure_ascii=False)};
  var DESCONTO_MINIMO = {int(config_atual.get("desconto_minimo", 40))};
  // --- Não perder a rolagem: ações sem AJAX salvam a posição antes de
  // enviar e a página volta para o mesmo lugar depois de carregar. ---
  (function () {{
    var salvo = sessionStorage.getItem("aureon_scroll");
    if (salvo !== null) {{
      sessionStorage.removeItem("aureon_scroll");
      window.scrollTo(0, parseInt(salvo, 10) || 0);
    }}
    document.querySelectorAll("form:not(.ajax-form)").forEach(function (form) {{
      form.addEventListener("submit", function () {{
        sessionStorage.setItem("aureon_scroll", String(window.scrollY));
      }});
    }});
  }})();
  function mostrarToast(mensagem, ehErro) {{
    var aviso = document.createElement("div");
    aviso.className = "toast" + (ehErro ? " erro" : "");
    aviso.textContent = mensagem;
    document.body.appendChild(aviso);
    setTimeout(function () {{ aviso.remove(); }}, 4000);
  }}
  function copiarLink(texto, botao) {{
    if (!texto) {{ mostrarToast("Nada para copiar.", true); return; }}
    function pronto() {{
      mostrarToast("Link copiado!");
      if (botao) {{
        var original = botao.textContent;
        botao.textContent = "Copiado!";
        setTimeout(function () {{ botao.textContent = original; }}, 1500);
      }}
    }}
    if (navigator.clipboard && navigator.clipboard.writeText) {{
      navigator.clipboard.writeText(texto).then(pronto, function () {{ mostrarToast("Não consegui copiar. Copie à mão.", true); }});
    }} else {{
      var campo = document.createElement("textarea");
      campo.value = texto;
      document.body.appendChild(campo);
      campo.select();
      try {{ document.execCommand("copy"); pronto(); }} catch (erro) {{ mostrarToast("Não consegui copiar. Copie à mão.", true); }}
      campo.remove();
    }}
  }}
  function ajustarContagem(h2, delta) {{
    if (!h2) return;
    h2.textContent = h2.textContent.replace(/\\((\\d+)\\)/, function (m, n) {{
      return "(" + Math.max(0, parseInt(n, 10) + delta) + ")";
    }});
  }}
  async function atualizarResumoGrupo(grupo) {{
    var resumo = document.getElementById("resumo-grupo");
    if (!resumo) return;
    try {{
      var resposta = await fetch("/api/status?grupo=" + encodeURIComponent(grupo));
      var dados = await resposta.json();
      var intervalo = resumo.textContent.split("·").pop().trim();
      resumo.textContent = dados.pendentes + " para aprovar · " + dados.aprovados + " em divulgação · " + dados.postados + " já postados · " + intervalo;
      ajustarContagem(document.getElementById("titulo-aprovar"), 0);
      document.getElementById("titulo-aprovar").textContent = "Para aprovar (" + dados.pendentes + ")";
      document.getElementById("titulo-divulgacao").textContent = "Em divulgação (" + dados.aprovados + ")";
    }} catch (erro) {{}}
  }}
  // --- Confirmar / Cancelar / Remover / Reativar sem recarregar a página.
  // O item some da lista na hora e a rolagem fica onde estava. ---
  document.querySelectorAll("form.ajax-form").forEach(function (form) {{
    form.addEventListener("submit", async function (evento) {{
      evento.preventDefault();
      var botao = form.querySelector("button");
      if (botao) botao.disabled = true;
      try {{
        var resposta = await fetch(form.action, {{
          method: "POST",
          headers: {{ "X-Requested-With": "fetch", "Content-Type": "application/x-www-form-urlencoded" }},
          body: new URLSearchParams(new FormData(form))
        }});
        var dados = await resposta.json();
        if (!dados.ok) {{ mostrarToast(dados.erro || dados.mensagem || "Não consegui fazer isso agora.", true); return; }}
        var grupo = (new FormData(form)).get("grupo") || "";
        var linha = form.closest("tr");
        var cartao = form.closest(".prod");
        if (cartao) {{
          var grade = cartao.closest(".grade");
          var h2 = grade ? grade.previousElementSibling : null;
          cartao.remove();
          if (h2 && h2.tagName === "H2") ajustarContagem(h2, -1);
          if (grade && !grade.querySelector(".prod")) {{
            var vazio = document.createElement("p");
            vazio.className = "muted";
            vazio.textContent = "Nenhum item aqui.";
            grade.replaceWith(vazio);
          }}
          if (document.getElementById("resumo-grupo")) await atualizarResumoGrupo(grupo);
        }} else if (linha) {{
          linha.remove();
        }}
        mostrarToast(dados.mensagem || "Pronto!");
      }} catch (erro) {{
        mostrarToast("Não consegui fazer isso agora. Tente de novo.", true);
      }} finally {{
        if (botao) botao.disabled = false;
      }}
    }});
  }});
  function formatarPreco(valor) {{
    if (valor === null || valor === undefined || valor === "") return "";
    return Number(valor).toFixed(2).replace(".", ",");
  }}
  function textoSeguro(texto) {{
    var div = document.createElement("div");
    div.textContent = texto || "";
    return div.innerHTML;
  }}
  async function buscarProduto() {{
    var link = document.getElementById("link_busca").value.trim();
    var caixa = document.getElementById("resultado_busca");
    if (!link) {{ caixa.innerHTML = '<div class="erro">Cole o link de afiliado primeiro.</div>'; return; }}
    caixa.innerHTML = '<p class="muted">Buscando o produto na Shopee...</p>';
    try {{
      var resposta = await fetch("/buscar-produto", {{ method: "POST", headers: {{ "Content-Type": "application/json" }}, body: JSON.stringify({{ link: link }}) }});
      var dados = await resposta.json();
      if (!dados.ok) {{ caixa.innerHTML = '<div class="erro">' + textoSeguro(dados.erro || "Não consegui buscar esse produto.") + '</div>'; return; }}
      document.getElementById("nome").value = dados.nome || "";
      document.getElementById("preco_novo").value = formatarPreco(dados.preco_novo);
      document.getElementById("preco_antigo").value = formatarPreco(dados.preco_antigo !== null && dados.preco_antigo !== undefined ? dados.preco_antigo : dados.preco_novo);
      document.getElementById("link_afiliado").value = dados.link_afiliado || link;
      if (dados.categoria) document.getElementById("categoria_item").value = dados.categoria;
      document.getElementById("vendidos").value = (dados.vendidos !== null && dados.vendidos !== undefined) ? dados.vendidos : "";
      document.getElementById("imagem").value = dados.imagem || "";
      document.getElementById("comissao_percentual").value = (dados.comissao_percentual !== null && dados.comissao_percentual !== undefined) ? dados.comissao_percentual : "";
      var htmlPrevia = '<div class="cartao" style="margin-top:10px;"><strong>' + textoSeguro(dados.nome) + '</strong><br>';
      if (dados.preco_antigo) htmlPrevia += '<s>' + formatarPreco(dados.preco_antigo) + '</s> ';
      if (dados.preco_novo) htmlPrevia += '<b style="color:#2fe6a7;">R$ ' + formatarPreco(dados.preco_novo) + '</b><br>';
      if (dados.vendidos !== null && dados.vendidos !== undefined) htmlPrevia += 'Vendidos: ' + dados.vendidos + '<br>';
      if (dados.comissao_percentual) htmlPrevia += 'Comissão: ' + String(dados.comissao_percentual).replace('.', ',') + '%<br>';
      htmlPrevia += '<small class="muted">Confira e corrija no formulário, se precisar.</small></div>';
      caixa.innerHTML = htmlPrevia;
      var detalhes = document.querySelector("details.manual");
      if (detalhes) detalhes.open = true;
    }} catch (erro) {{
      caixa.innerHTML = '<div class="erro">Não consegui buscar esse produto. Preencha os campos abaixo à mão.</div>';
    }}
  }}
</script>
</body>
</html>"""


# ---------------------------------------------------------------------------
# Servidor HTTP
# ---------------------------------------------------------------------------

class Painel(BaseHTTPRequestHandler):
    """Atende as páginas e os botões do painel."""

    def _ler_formulario(self):
        """Lê os campos de um formulário POST.

        Aceita os dois formatos que o navegador envia:
        - application/x-www-form-urlencoded (formulário normal)
        - multipart/form-data (quando o JavaScript envia new FormData)

        Antes só o primeiro era lido: o FormData do AJAX chegava como
        multipart, o parse_qs não achava nenhum campo (id, grupo,
        indice...) e toda ação AJAX caía em "Não achei esse item".
        """
        tamanho = int(self.headers.get("Content-Length", 0) or 0)
        corpo = self.rfile.read(tamanho)
        tipo = self.headers.get("Content-Type", "") or ""
        if "multipart/form-data" in tipo:
            # Extrai o boundary: multipart/form-data; boundary=----...
            partes_tipo = [p.strip() for p in tipo.split(";")]
            boundary = ""
            for parte in partes_tipo:
                if parte.startswith("boundary="):
                    boundary = parte.split("=", 1)[1].strip().strip('"')
            dados = {}
            if boundary:
                separador = ("--" + boundary).encode("utf-8")
                for bloco in corpo.split(separador):
                    if b'Content-Disposition: form-data; name="' not in bloco:
                        continue
                    cabecalho, _, valor = bloco.partition(b"\r\n\r\n")
                    if not valor:
                        continue
                    nome = cabecalho.split(b'name="', 1)[1].split(b'"', 1)[0].decode("utf-8", errors="ignore")
                    # Tira o \r\n final de cada parte.
                    if valor.endswith(b"\r\n"):
                        valor = valor[:-2]
                    dados[nome] = [valor.decode("utf-8", errors="ignore")]
            return dados
        return urllib.parse.parse_qs(corpo.decode("utf-8", errors="ignore"))

    def _responder_pagina(self, tela="inicio", grupo="casa", periodo=30,
                          mensagem="", erro=""):
        corpo = pagina(tela, grupo, periodo, mensagem, erro).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def _voltar(self, campo, padrao="/"):
        destino = (campo.get("voltar", [padrao])[0] if isinstance(campo, dict) else padrao) or padrao
        if not destino.startswith("/"):
            destino = padrao
        # A mensagem vai na URL para aparecer na página de destino.
        mensagem = campo.get("_msg", [""])[0] if isinstance(campo, dict) else ""
        if mensagem:
            sep = "&" if "?" in destino else "?"
            destino = destino + sep + "ok=" + urllib.parse.quote(mensagem)
        self.send_response(303)
        self.send_header("Location", destino)
        self.end_headers()

    def _responder_json(self, dados, codigo=200):
        corpo = json.dumps(dados, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def _params_url(self):
        partes = urllib.parse.urlsplit(self.path)
        return partes.path, urllib.parse.parse_qs(partes.query)

    def do_GET(self):
        caminho, query = self._params_url()
        if caminho.startswith("/r/"):
            # Link curto do painel: conta 1 clique e manda para a Shopee.
            # Só funciona neste PC (localhost) — por isso o bot continua
            # postando o link direto da Shopee no grupo.
            codigo = caminho[3:].strip("/").split("/")[0]
            destino = registrar_clique(codigo) if codigo else None
            if destino:
                self.send_response(302)
                self.send_header("Location", destino)
                self.end_headers()
                return
            corpo = ("<!DOCTYPE html><html lang=\"pt-BR\"><head><meta charset=\"utf-8\">"
                     "<title>Link não encontrado — AureonBot</title></head><body style=\"background:#05080a;color:#f2f5f3;"
                     "font-family:system-ui,Arial,sans-serif;padding:40px;\">"
                     "<h1>Link não encontrado</h1>"
                     "<p>Esse link curto não existe mais ou o código está errado.</p>"
                     "<p><a style=\"color:#2fe6a7;\" href=\"/\">Voltar ao painel</a></p>"
                     "</body></html>").encode("utf-8")
            self.send_response(404)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(corpo)))
            self.end_headers()
            self.wfile.write(corpo)
            return
        if caminho.startswith("/api/status"):
            grupo = grupo_valido(query.get("grupo", ["casa"])[0])
            config = carregar_config(grupo)
            pend, aprov, post, _paus = listas_grupo(grupo)
            dados = {
                "grupo": grupo,
                "rodando": bool(config.get("rodando", True)),
                "categoria": config.get("categoria"),
                "desconto_minimo": config.get("desconto_minimo"),
                "vendas_minimas": config.get("vendas_minimas"),
                "intervalo_minutos": config.get("intervalo_minutos"),
                "ofertas_por_rodada": config.get("ofertas_por_rodada"),
                "telegram_chat_id": config.get("telegram_chat_id", ""),
                "pendentes": len(pend),
                "aprovados": len(aprov),
                "postados": len(post),
            }
            corpo = json.dumps(dados, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(corpo)))
            self.end_headers()
            self.wfile.write(corpo)
            return
        tela = query.get("tela", ["inicio"])[0]
        grupo = grupo_valido(query.get("grupo", ["casa"])[0])
        try:
            periodo = int(query.get("periodo", ["30"])[0])
        except ValueError:
            periodo = 30
        periodo = max(1, min(periodo, 90))
        mensagem = query.get("ok", [""])[0]
        erro = query.get("erro", [""])[0]
        atualizar = query.get("atualizar", [""])[0] == "1"
        if tela == "estatisticas" and atualizar:
            buscar_estatisticas(periodo, atualizar=True)
        self._responder_pagina(tela, grupo, periodo, mensagem, erro)

    def do_POST(self):
        if self.path == "/buscar-produto":
            try:
                tamanho = int(self.headers.get("Content-Length", 0) or 0)
                corpo = self.rfile.read(tamanho).decode("utf-8", errors="ignore")
                dados = json.loads(corpo) if corpo.strip() else {}
            except (ValueError, json.JSONDecodeError):
                self._responder_json({"ok": False, "erro": "Link inválido. Cole o link de afiliado da Shopee."}, 400)
                return
            try:
                produto = buscar_produto_shopee(dados.get("link", ""))
                produto["ok"] = True
                self._responder_json(produto)
            except ValueError as erro:
                self._responder_json({"ok": False, "erro": str(erro)}, 400)
            except Exception:
                self._responder_json({"ok": False, "erro": "Não consegui buscar esse produto. Preencha os campos à mão."}, 400)
            return

        dados = self._ler_formulario()
        campo = {chave: valores[0] for chave, valores in dados.items()}
        grupo = grupo_valido(campo.get("grupo", "casa"))
        voltar = campo.get("voltar", "/?tela=grupo&grupo=" + grupo)
        config = carregar_config(grupo)

        def voltar_com(msg, erro_msg=""):
            destino = voltar
            if erro_msg:
                sep = "&" if "?" in destino else "?"
                destino += sep + "erro=" + urllib.parse.quote(erro_msg)
            self._voltar({"voltar": [destino], "_msg": [msg]})

        def responder_acao(mensagem, erro_msg=""):
            """Se o pedido veio por fetch (AJAX), responde JSON sem recarregar.

            Devolve True quando já respondeu; senão False e o fluxo normal
            (redirecionar e recarregar) continua.
            """
            if self.headers.get("X-Requested-With") != "fetch":
                return False
            self._responder_json({"ok": not erro_msg,
                                  "mensagem": mensagem, "erro": erro_msg})
            return True

        if self.path == "/ligar":
            config["rodando"] = True
            salvar_config(grupo, config)
            voltar_com("Bot ligado! Ele volta a publicar.")
            return

        if self.path == "/desligar":
            config["rodando"] = False
            salvar_config(grupo, config)
            voltar_com("Bot parado. Ele não vai publicar até você ligar de novo.")
            return

        if self.path == "/salvar":
            config["categoria"] = campo.get("categoria", config["categoria"]).strip() or GRUPOS[grupo]["categoria"]
            config["desconto_minimo"] = inteiro(campo.get("desconto_minimo"), 40)
            config["vendas_minimas"] = inteiro(campo.get("vendas_minimas"), 500)
            config["intervalo_minutos"] = inteiro(campo.get("intervalo_minutos"), 5)
            config["ofertas_por_rodada"] = inteiro(campo.get("ofertas_por_rodada"), 1)
            config["pausar_sem_venda"] = campo.get("pausar_sem_venda") == "1"
            config["pausar_sem_venda_dias"] = inteiro(campo.get("pausar_sem_venda_dias"), 7)
            config["auto_aprovar"] = campo.get("auto_aprovar") == "1"
            config["modelo_mensagem"] = (campo.get("modelo_mensagem", "") or "")[:2000]
            if config["ofertas_por_rodada"] < 1:
                config["ofertas_por_rodada"] = 1
            if config["intervalo_minutos"] < 1:
                config["intervalo_minutos"] = 1
            salvar_config(grupo, config)
            voltar_com("Configurações salvas!")
            return

        if self.path == "/salvar-convite":
            config["link_convite"] = (campo.get("link_convite", "") or "").strip()[:500]
            salvar_config(grupo, config)
            voltar_com("Link de convite salvo!", "")
            return

        if self.path == "/adicionar":
            item = {
                "nome": campo.get("nome", "").strip(),
                "categoria": campo.get("categoria_item", config["categoria"]).strip() or config["categoria"],
                "preco_antigo": numero(campo.get("preco_antigo"), 0),
                "preco_novo": numero(campo.get("preco_novo"), 0),
                "link_afiliado": campo.get("link_afiliado", "").strip(),
            }
            try:
                vendidos = int(float(str(campo.get("vendidos", "")).strip()))
                if vendidos >= 0:
                    item["vendidos"] = vendidos
            except (TypeError, ValueError):
                pass
            if campo.get("imagem", "").strip():
                item["imagem"] = campo.get("imagem", "").strip()
            try:
                comissao = float(str(campo.get("comissao_percentual", "")).replace(",", "."))
                if comissao > 0:
                    item["comissao_percentual"] = round(comissao, 2)
            except (TypeError, ValueError):
                pass
            if item["nome"] and item["link_afiliado"] and item["preco_antigo"] > 0:
                if adicionar_pendente(grupo, item):
                    voltar_com("Item adicionado em Para aprovar! Confirme ele para entrar em divulgação.")
                else:
                    voltar_com("Esse item já está em Para aprovar, em divulgação ou já foi postado.")
            else:
                voltar_com("Preencha nome, preços e link para adicionar.")
            return

        if self.path == "/confirmar":
            try:
                indice = int(campo.get("indice", -1))
            except ValueError:
                indice = None
            nome = confirmar_pendente(grupo, campo.get("id") or None, indice)
            if not responder_acao(f"Item confirmado e em divulgação: {nome}" if nome else "Não achei esse item para confirmar.",
                                  "" if nome else "Não achei esse item para confirmar."):
                voltar_com(f"Item confirmado e em divulgação: {nome}" if nome else "Não achei esse item para confirmar.")
            return

        if self.path == "/cancelar":
            try:
                indice = int(campo.get("indice", -1))
            except ValueError:
                indice = None
            nome = cancelar_pendente(grupo, campo.get("id") or None, indice)
            if not responder_acao(f"Item cancelado: {nome}" if nome else "Não achei esse item para cancelar.",
                                  "" if nome else "Não achei esse item para cancelar."):
                voltar_com(f"Item cancelado: {nome}" if nome else "Não achei esse item para cancelar.")
            return

        if self.path == "/remover_aprovado":
            try:
                indice = int(campo.get("indice", -1))
            except ValueError:
                indice = None
            nome = remover_aprovado(grupo, campo.get("id") or None, indice)
            if not responder_acao(f"Item removido da divulgação: {nome}" if nome else "Não achei esse item em divulgação.",
                                  "" if nome else "Não achei esse item em divulgação."):
                voltar_com(f"Item removido da divulgação: {nome}" if nome else "Não achei esse item em divulgação.")
            return

        if self.path == "/reativar":
            try:
                indice = int(campo.get("indice", -1))
            except ValueError:
                indice = None
            nome = reativar_pausado(grupo, campo.get("id") or None, indice)
            if not responder_acao(f"Item voltou para divulgação: {nome}" if nome else "Não achei esse item pausado.",
                                  "" if nome else "Não achei esse item pausado."):
                voltar_com(f"Item voltou para divulgação: {nome}" if nome else "Não achei esse item pausado.")
            return

        if self.path == "/testar-conexao":
            ok, msg = testar_conexao_telegram(grupo, campo.get("telegram_chat_id", ""))
            if ok:
                voltar_com(msg)
            else:
                voltar_com("", msg)
            return

        if self.path == "/buscar":
            try:
                resultado = subprocess.run(
                    [sys.executable, os.path.join(PASTA, "main.py"),
                     "--buscar", "--grupo", grupo],
                    capture_output=True, text=True, timeout=300, cwd=PASTA,
                )
                saida = (resultado.stdout or "").strip().splitlines()
                resumo = saida[-1] if saida else "Busca terminada."
                if resultado.returncode == 0:
                    voltar_com(f"Busca terminada! {resumo}")
                else:
                    voltar_com("", f"A busca deu erro. {resumo}")
            except Exception:
                voltar_com("", "Não consegui rodar a busca agora. Tente de novo.")
            return

        if self.path == "/limpar_postados":
            arqs = arquivos_grupo(grupo)
            salvar_lista(arqs["postados"], [])
            voltar_com("Histórico de já postados limpo.")
            return

        self.send_response(404)
        self.end_headers()

    def log_message(self, formato, *args):
        # Não enche o terminal com mensagens a cada clique.
        pass


if __name__ == "__main__":
    servidor = ThreadingHTTPServer(("127.0.0.1", 8000), Painel)
    print("Painel do Aureon Bot no ar!")
    print("Abra no navegador: http://localhost:8000")
    print("Para parar, aperte Ctrl + C no terminal.")
    servidor.serve_forever()
