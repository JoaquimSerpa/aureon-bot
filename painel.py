"""
Painel de controle do Aureon Bot — só biblioteca padrão, sem instalar nada.

Para usar:
    py painel.py
Depois abra no navegador:
    http://localhost:8000

O painel muda os arquivos config.json e fila.json, que o main.py lê.
Nenhum token ou senha aparece aqui. O token fica só no arquivo .env.
"""

import html
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PASTA = os.path.dirname(os.path.abspath(__file__))
ARQUIVO_CONFIG = os.path.join(PASTA, "config.json")
ARQUIVO_FILA = os.path.join(PASTA, "fila.json")
ARQUIVO_POSTADOS = os.path.join(PASTA, "posted.json")

PADRAO = {
    "categoria": "Casa, Cozinha e Decoração",
    "desconto_minimo": 40,
    "intervalo_minutos": 5,
    "ofertas_por_rodada": 1,
    "rodando": True,
}


def carregar_config():
    """Lê o config.json. Se faltar algo, usa o valor padrão."""
    config = dict(PADRAO)
    try:
        with open(ARQUIVO_CONFIG, encoding="utf-8") as arquivo:
            dados = json.load(arquivo)
        if isinstance(dados, dict):
            for chave, valor in dados.items():
                if chave in config:
                    config[chave] = valor
    except (FileNotFoundError, json.JSONDecodeError):
        pass
    return config


def salvar_config(config):
    """Salva o config.json."""
    with open(ARQUIVO_CONFIG, "w", encoding="utf-8") as arquivo:
        json.dump(config, arquivo, ensure_ascii=False, indent=2)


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
    """Salva uma lista num arquivo .json."""
    with open(caminho, "w", encoding="utf-8") as arquivo:
        json.dump(lista, arquivo, ensure_ascii=False, indent=2)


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


# ---------------------------------------------------------------------------
# Buscar um produto só pelo link de afiliado da Shopee
# ---------------------------------------------------------------------------
# Como funciona: o link curto (s.shopee.com.br/...) redireciona para a
# página do produto, que tem o código da loja (shopid) e do item (itemid)
# no endereço. Com esses dois códigos, a gente tenta a API pública da
# Shopee (api/v4/item/get). Se a Shopee bloquear essa API, tenta ler os
# dados direto da página do produto (og:title, og:image, preço).
# A Shopee às vezes bloqueia a leitura automática (erro 403). Nesse caso,
# o painel avisa e a pessoa preenche os campos à mão — nada é inventado.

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
    # Formatos: /product/<shopid>/<itemid>, /<slug>/<shopid>/<itemid>,
    # /i.<shopid>.<itemid> e ?shopid=...&itemid=...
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
    """A API da Shopee devolve o preço em centavos x 1000 (ex.: 3882352000)."""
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

    Devolve um dicionário com nome, imagem, preco_novo, preco_antigo,
    desconto, vendidos, categoria, link_afiliado, shopid e itemid.
    Se não der para ler o produto, levanta ValueError com a mensagem
    em português para mostrar no painel.
    """
    link = (link or "").strip()
    if not link:
        raise ValueError("Cole o link de afiliado da Shopee.")
    if "shopee.com.br" not in link:
        raise ValueError("Esse link não parece ser da Shopee. Cole um link da Shopee (s.shopee.com.br ou shopee.com.br).")

    # 1) Segue o redirecionamento do link curto até a página do produto.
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

    # 2) Tenta a API pública da Shopee com os códigos do produto.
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
            "nome": nome,
            "imagem": imagem,
            "preco_novo": preco_novo,
            "preco_antigo": preco_antigo,
            "desconto": desconto,
            "vendidos": vendidos,
            "categoria": categoria,
            "link_afiliado": link,
            "shopid": shopid,
            "itemid": itemid,
        }

    # 3) Se a API falhou (a Shopee bloqueia às vezes, erro 403), tenta
    # ler os dados direto da página do produto.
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
                "nome": nome,
                "imagem": imagem,
                "preco_novo": preco_novo,
                "preco_antigo": None,
                "desconto": None,
                "vendidos": vendidos,
                "categoria": None,
                "link_afiliado": link,
                "shopid": shopid,
                "itemid": itemid,
            }

    raise ValueError(
        "A Shopee bloqueou a leitura automática desse produto. "
        "O link está certo, mas a Shopee não deixou o painel ler nome e preço. "
        "Preencha os campos abaixo à mão — o nome, os preços e o link."
    )


def pagina(mensagem=""):
    """Monta a página do painel, com as configurações atuais."""
    config = carregar_config()
    fila = carregar_lista(ARQUIVO_FILA)
    postados = carregar_lista(ARQUIVO_POSTADOS)

    rodando = bool(config.get("rodando", True))
    status_texto = "🟢 Rodando" if rodando else "🔴 Parado"
    status_classe = "ligado" if rodando else "desligado"

    # Lista da fila manual, com botão de remover em cada item.
    if fila:
        itens_html = ""
        for i, item in enumerate(fila):
            foto = ""
            if item.get("imagem"):
                foto = f'<img src="{escapar(item.get("imagem", ""))}" alt="">'
            vendidos_txt = ""
            if item.get("vendidos") is not None:
                vendidos_txt = f" · {escapar(item.get('vendidos'))} vendidos"
            itens_html += f"""
            <li class="item-fila">
              {foto}
              <div>
                <strong>{escapar(item.get("nome", ""))}</strong><br>
                <span class="muted">De R$ {escapar(item.get("preco_antigo", ""))} por R$ {escapar(item.get("preco_novo", ""))} · {escapar(item.get("categoria", ""))}{vendidos_txt}</span>
              </div>
              <form method="post" action="/remover">
                <input type="hidden" name="indice" value="{i}">
                <button class="btn btn-remover" type="submit">Remover</button>
              </form>
            </li>"""
    else:
        itens_html = '<p class="muted">Nenhum item na fila. Adicione um item no formulário abaixo.</p>'

    aviso = ""
    if mensagem:
        aviso = f'<div class="aviso">✅ {escapar(mensagem)}</div>'

    botao_rodando = ""
    if rodando:
        botao_rodando = """
        <form method="post" action="/desligar">
          <button class="btn btn-parar btn-grande" type="submit">⏸️ Parar o bot</button>
        </form>"""
    else:
        botao_rodando = """
        <form method="post" action="/ligar">
          <button class="btn btn-ligar btn-grande" type="submit">▶️ Começar a rodar</button>
        </form>"""

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Painel do Aureon Bot</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: system-ui, -apple-system, "Segoe UI", Arial, sans-serif; background: #f2f4f8; color: #1f2937; }}
  .topo {{ background: linear-gradient(135deg, #ff6a00, #ee4d2d); color: white; padding: 28px 20px; text-align: center; border-radius: 0 0 24px 24px; }}
  .topo h1 {{ margin: 0; font-size: 28px; }}
  .topo p {{ margin: 8px 0 0; opacity: 0.95; }}
  .caixa {{ max-width: 720px; margin: 20px auto; padding: 0 16px 32px; }}
  .cartao {{ background: white; border-radius: 20px; padding: 22px; margin-bottom: 18px; box-shadow: 0 4px 16px rgba(0,0,0,0.06); }}
  .cartao h2 {{ margin-top: 0; font-size: 20px; }}
  .status {{ display: inline-block; padding: 8px 16px; border-radius: 999px; font-weight: bold; }}
  .status.ligado {{ background: #dcfce7; color: #166534; }}
  .status.desligado {{ background: #fee2e2; color: #991b1b; }}
  .linha {{ display: flex; gap: 12px; flex-wrap: wrap; align-items: center; justify-content: space-between; }}
  label {{ display: block; font-weight: bold; margin: 14px 0 6px; }}
  input, select {{ width: 100%; padding: 12px 14px; border: 2px solid #e5e7eb; border-radius: 14px; font-size: 16px; background: #f9fafb; }}
  input:focus {{ outline: none; border-color: #ff6a00; background: white; }}
  .btn {{ border: none; border-radius: 999px; padding: 12px 20px; font-size: 16px; font-weight: bold; cursor: pointer; }}
  .btn-grande {{ width: 100%; padding: 16px; font-size: 18px; }}
  .btn-ligar {{ background: #16a34a; color: white; }}
  .btn-parar {{ background: #dc2626; color: white; }}
  .btn-salvar {{ background: #ff6a00; color: white; width: 100%; padding: 14px; margin-top: 18px; }}
  .btn-adicionar {{ background: #2563eb; color: white; width: 100%; padding: 14px; margin-top: 18px; }}
  .btn-remover {{ background: #fee2e2; color: #991b1b; padding: 8px 14px; font-size: 14px; }}
  .btn-limpar {{ background: #f3f4f6; color: #374151; padding: 10px 16px; font-size: 14px; }}
  .aviso {{ background: #dcfce7; color: #166534; border-radius: 14px; padding: 14px; margin-bottom: 18px; font-weight: bold; text-align: center; }}
  .muted {{ color: #6b7280; }}
  .aviso-erro {{ background: #fee2e2; color: #991b1b; border-radius: 14px; padding: 14px; margin-bottom: 18px; font-weight: bold; text-align: center; }}
  .previa {{ display: flex; gap: 14px; background: #f9fafb; border-radius: 16px; padding: 14px; margin-top: 14px; align-items: flex-start; }}
  .previa img {{ width: 110px; height: 110px; object-fit: cover; border-radius: 14px; background: #e5e7eb; }}
  .previa .preco {{ font-size: 20px; font-weight: bold; color: #16a34a; }}
  .previa .preco-antigo {{ text-decoration: line-through; color: #6b7280; }}
  .alerta {{ background: #fef3c7; color: #92400e; border-radius: 14px; padding: 12px 14px; margin-top: 10px; }}
  .btn-buscar {{ background: #7c3aed; color: white; width: 100%; padding: 14px; margin-top: 12px; }}
  .item-fila img {{ width: 48px; height: 48px; object-fit: cover; border-radius: 12px; }}
  .item-fila {{ display: flex; justify-content: space-between; align-items: center; gap: 12px; background: #f9fafb; border-radius: 14px; padding: 12px 14px; margin-bottom: 10px; list-style: none; }}
  ul.fila {{ padding: 0; margin: 0; }}
  .numeros {{ display: flex; gap: 12px; flex-wrap: wrap; }}
  .numero {{ flex: 1; min-width: 140px; background: #f9fafb; border-radius: 16px; padding: 14px; text-align: center; }}
  .numero strong {{ font-size: 26px; display: block; }}
  small {{ color: #6b7280; }}
</style>
</head>
<body>
  <div class="topo">
    <h1>🤖 Painel do Aureon Bot</h1>
    <p>Controle o bot sem mexer no código</p>
  </div>
  <div class="caixa">
    {aviso}

    <div class="cartao">
      <h2>Status</h2>
      <div class="linha">
        <span class="status {status_classe}">{status_texto}</span>
        {botao_rodando}
      </div>
      <div class="numeros" style="margin-top: 16px;">
        <div class="numero"><strong>{len(fila)}</strong> na fila manual</div>
        <div class="numero"><strong>{len(postados)}</strong> já postados</div>
        <div class="numero"><strong>{escapar(config.get("intervalo_minutos", 5))} min</strong> entre mensagens</div>
      </div>
      <p class="muted">Parado = o bot não publica nada nas rodadas automáticas. O teste no computador continua funcionando.</p>
      <form method="post" action="/limpar_postados" onsubmit="return confirm('Limpar o histórico de já postados? O bot pode postar os mesmos itens de novo.')">
        <button class="btn btn-limpar" type="submit">Limpar histórico de já postados</button>
      </form>
    </div>

    <div class="cartao">
      <h2>⚙️ Configurações</h2>
      <form method="post" action="/salvar">
        <label for="categoria">Categoria</label>
        <input id="categoria" name="categoria" value="{escapar(config.get("categoria", ""))}">

        <label for="desconto_minimo">Desconto mínimo (%)</label>
        <input id="desconto_minimo" name="desconto_minimo" type="number" min="1" max="90" value="{escapar(config.get("desconto_minimo", 40))}">

        <label for="intervalo_minutos">Tempo entre uma mensagem e outra (minutos)</label>
        <input id="intervalo_minutos" name="intervalo_minutos" type="number" min="1" max="1440" value="{escapar(config.get("intervalo_minutos", 5))}">
        <small>Exemplo: 5 = 1 oferta a cada 5 minutos. Use esse mesmo número no Agendador de Tarefas do Windows.</small>

        <label for="ofertas_por_rodada">Ofertas por rodada</label>
        <input id="ofertas_por_rodada" name="ofertas_por_rodada" type="number" min="1" max="20" value="{escapar(config.get("ofertas_por_rodada", 1))}">
        <small>Quantas ofertas o bot publica cada vez que roda. Com 1 por rodada e 5 minutos, são 12 por hora.</small>

        <button class="btn btn-salvar" type="submit">💾 Salvar configurações</button>
      </form>
    </div>

    <div class="cartao">
      <h2>➕ Adicionar item manualmente</h2>
      <p class="muted">Cole só o link de afiliado e o painel busca o produto sozinho. Se não der para buscar, preencha os campos abaixo à mão.</p>

      <label for="link_busca">🔗 Colar link de afiliado</label>
      <input id="link_busca" placeholder="Ex.: https://s.shopee.com.br/..." autocomplete="off">
      <button class="btn btn-buscar" type="button" onclick="buscarProduto()">🔍 Buscar produto</button>
      <div id="resultado_busca"></div>

      <form method="post" action="/adicionar">
        <label for="nome">Nome do produto</label>
        <input id="nome" name="nome" placeholder="Ex.: Air Fryer 4L" required>

        <label for="preco_antigo">Preço antigo (R$)</label>
        <input id="preco_antigo" name="preco_antigo" placeholder="Ex.: 499,90" required>

        <label for="preco_novo">Preço novo (R$)</label>
        <input id="preco_novo" name="preco_novo" placeholder="Ex.: 279,90" required>

        <label for="link_afiliado">Link de afiliado</label>
        <input id="link_afiliado" name="link_afiliado" placeholder="Cole o link da Shopee aqui" required>

        <label for="categoria_item">Categoria</label>
        <input id="categoria_item" name="categoria_item" value="{escapar(config.get("categoria", ""))}">

        <input type="hidden" id="vendidos" name="vendidos" value="">
        <input type="hidden" id="imagem" name="imagem" value="">

        <button class="btn btn-adicionar" type="submit">➕ Adicionar na fila</button>
      </form>
    </div>

    <div class="cartao">
      <h2>📋 Fila manual ({len(fila)} itens)</h2>
      <ul class="fila">{itens_html}</ul>
    </div>

    <p class="muted" style="text-align: center;">Para rodar sozinho a cada 5 minutos, use o Agendador de Tarefas do Windows com o comando <strong>py main.py</strong> na pasta do bot. Veja o README.md.</p>
  </div>
<script>
  var CATEGORIA_BOT = {json.dumps(config.get("categoria", ""), ensure_ascii=False)};
  var DESCONTO_MINIMO = {int(config.get("desconto_minimo", 40))};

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
    if (!link) {{
      caixa.innerHTML = '<div class="aviso-erro">Cole o link de afiliado primeiro.</div>';
      return;
    }}
    caixa.innerHTML = '<p class="muted">🔍 Buscando o produto na Shopee...</p>';
    try {{
      var resposta = await fetch("/buscar-produto", {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify({{ link: link }})
      }});
      var dados = await resposta.json();
      if (!dados.ok) {{
        caixa.innerHTML = '<div class="aviso-erro">' + textoSeguro(dados.erro || "Não consegui buscar esse produto.") + '</div>';
        return;
      }}
      // Preenche os campos para a pessoa conferir e corrigir, se precisar.
      document.getElementById("nome").value = dados.nome || "";
      document.getElementById("preco_novo").value = formatarPreco(dados.preco_novo);
      document.getElementById("preco_antigo").value = formatarPreco(dados.preco_antigo !== null && dados.preco_antigo !== undefined ? dados.preco_antigo : dados.preco_novo);
      document.getElementById("link_afiliado").value = dados.link_afiliado || link;
      if (dados.categoria) document.getElementById("categoria_item").value = dados.categoria;
      document.getElementById("vendidos").value = (dados.vendidos !== null && dados.vendidos !== undefined) ? dados.vendidos : "";
      document.getElementById("imagem").value = dados.imagem || "";

      var htmlPrevia = '<div class="previa">';
      if (dados.imagem) htmlPrevia += '<img src="' + textoSeguro(dados.imagem) + '" alt="Foto do produto">';
      htmlPrevia += '<div><strong>' + textoSeguro(dados.nome) + '</strong><br>';
      if (dados.preco_antigo) htmlPrevia += '<span class="preco-antigo">De R$ ' + formatarPreco(dados.preco_antigo) + '</span> ';
      if (dados.preco_novo) htmlPrevia += '<span class="preco">R$ ' + formatarPreco(dados.preco_novo) + '</span><br>';
      if (dados.desconto !== null && dados.desconto !== undefined) htmlPrevia += '📉 Desconto: ' + dados.desconto + '% OFF<br>';
      if (dados.vendidos !== null && dados.vendidos !== undefined) htmlPrevia += '📦 Vendidos: ' + dados.vendidos + '<br>';
      if (dados.categoria) htmlPrevia += '🏷️ Categoria: ' + textoSeguro(dados.categoria) + '<br>';
      htmlPrevia += '<small>Confira os dados e corrija no formulário, se precisar.</small></div></div>';

      if (dados.categoria && CATEGORIA_BOT && dados.categoria.indexOf(CATEGORIA_BOT) === -1 && CATEGORIA_BOT.indexOf(dados.categoria) === -1) {{
        htmlPrevia += '<div class="alerta">⚠️ Este produto é da categoria <strong>' + textoSeguro(dados.categoria) + '</strong>, diferente da categoria do bot (<strong>' + textoSeguro(CATEGORIA_BOT) + '</strong>). Ele não vai passar no filtro, a menos que você mude a categoria no formulário acima ou nas configurações do bot.</div>';
      }}
      if (dados.desconto === null || dados.desconto === undefined || dados.desconto === 0) {{
        htmlPrevia += '<div class="alerta">⚠️ Não encontrei preço antigo nem desconto para este produto. O desconto vai ficar 0% e ele não vai passar no filtro de ' + DESCONTO_MINIMO + '%. Se o produto tem desconto, preencha o preço antigo à mão no formulário.</div>';
      }}
      caixa.innerHTML = htmlPrevia;
    }} catch (erro) {{
      caixa.innerHTML = '<div class="aviso-erro">Não consegui buscar esse produto. Preencha os campos abaixo à mão.</div>';
    }}
  }}
</script>
</body>
</html>"""


class Painel(BaseHTTPRequestHandler):
    """Atende as páginas e os botões do painel."""

    def _ler_formulario(self):
        tamanho = int(self.headers.get("Content-Length", 0) or 0)
        corpo = self.rfile.read(tamanho).decode("utf-8", errors="ignore")
        return urllib.parse.parse_qs(corpo)

    def _responder_pagina(self, mensagem=""):
        corpo = pagina(mensagem).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def _voltar(self, mensagem):
        # Volta para a página inicial, com a mensagem de sucesso.
        destino = "/?ok=" + urllib.parse.quote(mensagem)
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

    def do_GET(self):
        if self.path.startswith("/api/status"):
            config = carregar_config()
            dados = {
                "rodando": bool(config.get("rodando", True)),
                "categoria": config.get("categoria"),
                "desconto_minimo": config.get("desconto_minimo"),
                "intervalo_minutos": config.get("intervalo_minutos"),
                "ofertas_por_rodada": config.get("ofertas_por_rodada"),
                "fila": len(carregar_lista(ARQUIVO_FILA)),
                "postados": len(carregar_lista(ARQUIVO_POSTADOS)),
            }
            corpo = json.dumps(dados, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(corpo)))
            self.end_headers()
            self.wfile.write(corpo)
            return
        mensagem = ""
        if self.path.startswith("/?ok="):
            mensagem = urllib.parse.unquote(self.path[5:])
        self._responder_pagina(mensagem)

    def do_POST(self):
        # Busca de produto: recebe JSON {link} e devolve JSON com os dados.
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
        # Pega o primeiro valor de cada campo do formulário.
        campo = {chave: valores[0] for chave, valores in dados.items()}
        config = carregar_config()

        if self.path == "/ligar":
            config["rodando"] = True
            salvar_config(config)
            self._voltar("Bot ligado! Ele volta a publicar.")
            return

        if self.path == "/desligar":
            config["rodando"] = False
            salvar_config(config)
            self._voltar("Bot parado. Ele não vai publicar até você ligar de novo.")
            return

        if self.path == "/salvar":
            config["categoria"] = campo.get("categoria", config["categoria"]).strip() or PADRAO["categoria"]
            config["desconto_minimo"] = inteiro(campo.get("desconto_minimo"), 40)
            config["intervalo_minutos"] = inteiro(campo.get("intervalo_minutos"), 5)
            config["ofertas_por_rodada"] = inteiro(campo.get("ofertas_por_rodada"), 1)
            if config["ofertas_por_rodada"] < 1:
                config["ofertas_por_rodada"] = 1
            if config["intervalo_minutos"] < 1:
                config["intervalo_minutos"] = 1
            salvar_config(config)
            self._voltar("Configurações salvas!")
            return

        if self.path == "/adicionar":
            fila = carregar_lista(ARQUIVO_FILA)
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
            if item["nome"] and item["link_afiliado"] and item["preco_antigo"] > 0:
                fila.append(item)
                salvar_lista(ARQUIVO_FILA, fila)
                self._voltar("Item adicionado na fila!")
            else:
                self._voltar("Preencha nome, preços e link para adicionar.")
            return

        if self.path == "/remover":
            fila = carregar_lista(ARQUIVO_FILA)
            try:
                indice = int(campo.get("indice", -1))
                if 0 <= indice < len(fila):
                    fila.pop(indice)
                    salvar_lista(ARQUIVO_FILA, fila)
            except ValueError:
                pass
            self._voltar("Item removido da fila.")
            return

        if self.path == "/limpar_postados":
            salvar_lista(ARQUIVO_POSTADOS, [])
            self._voltar("Histórico de já postados limpo.")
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
