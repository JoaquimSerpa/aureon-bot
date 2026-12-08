"""
Aureon Bot — bot do Telegram que divulga ofertas da Shopee.

O que ele faz, em poucas palavras:
1. Busca ofertas na Shopee (pela API de afiliados, quando ela liberar).
2. Primeiro publica os itens que você colocou à mão no painel (fila.json).
3. Depois publica as ofertas da API.
4. Filtra só a categoria que você escolheu, com o desconto mínimo que
   você escolheu no painel.
5. Monta a mensagem da oferta e envia no grupo do Telegram.

Tudo que você muda no painel fica salvo em config.json, fila.json
e posted.json. Você não precisa mexer neste código para mudar nada.

Segurança: nenhum token ou senha fica neste código.
Tudo vem das variáveis de ambiente, que você coloca no arquivo .env
(veja o arquivo .env.example). O .env nunca vai para o GitHub.
"""

import hashlib
import json
import os
import sys
import time
import urllib.parse
import urllib.request

# ---------------------------------------------------------------------------
# Arquivos de configuração — são eles que o painel muda para você
# ---------------------------------------------------------------------------

# Pasta onde estão os arquivos (a mesma pasta deste código).
PASTA = os.path.dirname(os.path.abspath(__file__))
ARQUIVO_CONFIG = os.path.join(PASTA, "config.json")
ARQUIVO_FILA = os.path.join(PASTA, "fila.json")
ARQUIVO_POSTADOS = os.path.join(PASTA, "posted.json")

# Valores padrão, usados se o config.json não existir ou estiver incompleto.
PADRAO = {
    "categoria": "Casa, Cozinha e Decoração",
    "desconto_minimo": 40,
    "intervalo_minutos": 5,
    "ofertas_por_rodada": 1,
    "rodando": True,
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


# Configuração lida do painel (config.json). É lida quando o bot começa.
CONFIG = carregar_config()
CATEGORIA = CONFIG["categoria"]
DESCONTO_MINIMO = CONFIG["desconto_minimo"]
OFERTAS_POR_RODADA = CONFIG["ofertas_por_rodada"]

# ---------------------------------------------------------------------------
# Configuração do Telegram e da Shopee — tudo vem do .env
# ---------------------------------------------------------------------------

# Carrega o arquivo .env (se existir) sem precisar instalar nada.
# Cada linha do .env é "NOME=valor".
if os.path.exists(".env"):
    with open(".env", encoding="utf-8") as arquivo:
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
# Só entram aqui os códigos confirmados na API; o resto cai em "Outros"
# e o filtro do bot descarta, em vez de inventar uma categoria.
CATEGORIAS_SHOPEE = {
    100636: "Casa, Cozinha e Decoração",
}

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
    """Gera um link curto de afiliado para um produto (generateShortLink)."""
    consulta = (
        "mutation { generateShortLink(input: { originUrl: "
        f"{json.dumps(link_produto, ensure_ascii=False)}, subIds: [] }} "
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
        }
        imagem = (no.get("imageUrl") or "").strip()
        if imagem:
            oferta["imagem"] = imagem
        return oferta
    except (TypeError, ValueError):
        return None


def _buscar_por_categoria(codigo_categoria, limite=50):
    """Busca os mais vendidos de uma categoria (sortType 2 = mais vendidos)."""
    consulta = (
        "query { productOfferV2(productCatId: "
        f"{codigo_categoria}, sortType: 2, page: 1, limit: {limite}) "
        f"{{ nodes {{ {_CAMPOS_OFERTA} }} pageInfo {{ hasNextPage }} }} }}"
    )
    dados = _chamar_api_shopee(consulta)
    if not dados:
        return []
    return (dados.get("productOfferV2") or {}).get("nodes") or []


def _buscar_por_palavra(palavra, limite=20):
    """Busca produtos por palavra-chave, ordenados por mais vendidos."""
    consulta = (
        "query { productOfferV2(keyword: "
        f"{json.dumps(palavra, ensure_ascii=False)}, sortType: 2, "
        f"page: 1, limit: {limite}) "
        f"{{ nodes {{ {_CAMPOS_OFERTA} }} pageInfo {{ hasNextPage }} }} }}"
    )
    dados = _chamar_api_shopee(consulta)
    if not dados:
        return []
    return (dados.get("productOfferV2") or {}).get("nodes") or []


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
        codigo_categoria = None
        for codigo, nome in CATEGORIAS_SHOPEE.items():
            if nome == CATEGORIA:
                codigo_categoria = codigo
                break
        if codigo_categoria is not None:
            _adicionar(_buscar_por_categoria(codigo_categoria))

        # 2) Reserva: busca por palavra, só se a busca por categoria
        #    não trouxe nada (ou se a categoria não é conhecida).
        if not ofertas:
            for palavra in PALAVRAS_BUSCA:
                _adicionar(_buscar_por_palavra(palavra))
                if ofertas:
                    break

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
    }


# ---------------------------------------------------------------------------
# 2) Filtrar: só a categoria certa e desconto mínimo ou mais
# ---------------------------------------------------------------------------

def desconto_percentual(oferta):
    """Calcula o desconto em % a partir do preço antigo e do novo."""
    antigo = oferta["preco_antigo"]
    novo = oferta["preco_novo"]
    if antigo <= 0:
        return 0
    return round((1 - novo / antigo) * 100)


def filtrar_ofertas(ofertas):
    """
    Mantém só as ofertas que passam nas duas regras:
    - categoria é a que você escolheu no painel
    - desconto é o mínimo que você escolheu no painel, ou mais
    E anota o desconto calculado em cada oferta aprovada.
    """
    aprovadas = []
    for oferta in ofertas:
        try:
            desconto = desconto_percentual(oferta)
        except (KeyError, TypeError, ValueError):
            continue
        if oferta.get("categoria") == CATEGORIA and desconto >= DESCONTO_MINIMO:
            oferta["desconto"] = desconto
            aprovadas.append(oferta)
    return aprovadas


# ---------------------------------------------------------------------------
# 3) Montar a mensagem da oferta
# ---------------------------------------------------------------------------

def montar_mensagem(oferta):
    """Monta o texto que vai para o grupo, com preços, desconto e link.

    O Telegram aqui recebe só texto, então a foto do produto não vai
    junto — só o nome, os preços, o desconto, quantos já venderam
    (quando o painel conseguiu buscar esse dado) e o link.
    """
    texto = (
        "🔥 OFERTA!\n\n"
        f"🛒 {oferta['nome']}\n"
        f"💰 De R$ {oferta['preco_antigo']:.2f} por R$ {oferta['preco_novo']:.2f}\n"
        f"📉 Desconto: {oferta['desconto']}% OFF\n"
    )
    vendidos = oferta.get("vendidos")
    if vendidos is not None:
        try:
            texto += f"📦 Vendidos: {int(vendidos)}\n"
        except (TypeError, ValueError):
            pass
    texto += f"\n👉 Compre aqui: {oferta['link_afiliado']}"
    return texto


# ---------------------------------------------------------------------------
# 4) Enviar a mensagem no Telegram
# ---------------------------------------------------------------------------

def enviar_telegram(texto):
    """Envia um texto no grupo usando o token do bot (@AureonBot)."""
    if TELEGRAM_BOT_TOKEN in PLACEHOLDERS or TELEGRAM_CHAT_ID in PLACEHOLDERS:
        print("Falta configurar TELEGRAM_BOT_TOKEN e TELEGRAM_CHAT_ID no .env")
        return False

    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    dados = urllib.parse.urlencode(
        {"chat_id": TELEGRAM_CHAT_ID, "text": texto}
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


# ---------------------------------------------------------------------------
# Programa principal
# ---------------------------------------------------------------------------

def main():
    modo_teste = "--teste" in sys.argv

    # Se o bot está parado no painel, não publica nada nas rodadas normais.
    # O modo --teste continua funcionando, porque é um teste feito à mão.
    if not modo_teste and not CONFIG["rodando"]:
        print("O bot está parado no painel. Ligue ele no painel para voltar a publicar.")
        return

    if modo_teste:
        print("Modo de teste: publicando uma oferta de exemplo, sem usar a API.")
        ofertas = filtrar_ofertas([oferta_de_exemplo()])
        # No teste, publica só 1 oferta, como antes.
        for oferta in ofertas[:1]:
            enviar_telegram(montar_mensagem(oferta))
        return

    # Quantas ofertas desta vez? O número vem do painel.
    limite = OFERTAS_POR_RODADA
    postados = carregar_lista(ARQUIVO_POSTADOS)
    ja_postados = set(postados)

    publicadas = 0

    # Primeiro: os itens que você adicionou à mão no painel (fila.json).
    # Eles vão na ordem que você colocou. Depois de publicar, saem da fila.
    fila = carregar_lista(ARQUIVO_FILA)
    fila_restante = []
    for oferta in fila:
        if publicadas >= limite:
            fila_restante.append(oferta)
            continue
        aprovadas = filtrar_ofertas([oferta])
        if not aprovadas:
            print(f"Item pulado (não passou no filtro): {oferta.get('nome', '')}")
            fila_restante.append(oferta)
            continue
        oferta = aprovadas[0]
        if chave_oferta(oferta) in ja_postados:
            print(f"Item já publicado antes, pulando: {oferta.get('nome', '')}")
            continue
        if enviar_telegram(montar_mensagem(oferta)):
            ja_postados.add(chave_oferta(oferta))
            publicadas += 1
        else:
            # Se falhou, deixa na fila para tentar na próxima rodada.
            fila_restante.append(oferta)
    salvar_lista(ARQUIVO_FILA, fila_restante)
    salvar_lista(ARQUIVO_POSTADOS, sorted(ja_postados))

    # Depois: as ofertas da API da Shopee, se ainda sobrar vaga nesta rodada.
    if publicadas < limite:
        ofertas_api = filtrar_ofertas(buscar_ofertas_shopee())
        for oferta in ofertas_api:
            if publicadas >= limite:
                break
            if chave_oferta(oferta) in ja_postados:
                continue
            if enviar_telegram(montar_mensagem(oferta)):
                ja_postados.add(chave_oferta(oferta))
                publicadas += 1
        salvar_lista(ARQUIVO_POSTADOS, sorted(ja_postados))

    if publicadas == 0:
        print("Nenhuma oferta aprovada para publicar nesta rodada.")


if __name__ == "__main__":
    main()
