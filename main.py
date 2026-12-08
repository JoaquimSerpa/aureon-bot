"""
Aureon Bot — bot do Telegram que divulga ofertas da Shopee.

O que ele faz, em poucas palavras:
1. Busca ofertas na Shopee (pela API de afiliados, quando ela liberar).
2. Filtra só Casa, Cozinha e Decoração, com 40% de desconto ou mais.
3. Monta a mensagem da oferta e envia no grupo do Telegram.

Segurança: nenhum token ou senha fica neste código.
Tudo vem das variáveis de ambiente, que você coloca no arquivo .env
(veja o arquivo .env.example). O .env nunca vai para o GitHub.
"""

import json
import os
import sys
import urllib.parse
import urllib.request

# ---------------------------------------------------------------------------
# Configuração — tudo vem do .env, nada fica fixo no código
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

# Regras do projeto (combinadas com o Joaquim)
CATEGORIA = "Casa, Cozinha e Decoração"
DESCONTO_MINIMO = 40  # só publica com 40% de desconto ou mais

# Valores que ainda são só exemplo — troque quando a API liberar.
PLACEHOLDERS = {"", "SEU_TOKEN_AQUI", "SEU_CHAT_ID_AQUI", "SEU_APP_ID_AQUI", "SEU_APP_SECRET_AQUI"}


def api_shopee_liberada():
    """Diz se a API da Shopee já está configurada de verdade."""
    return SHOPEE_APP_ID not in PLACEHOLDERS and SHOPEE_APP_SECRET not in PLACEHOLDERS


# ---------------------------------------------------------------------------
# 1) Buscar ofertas na Shopee
# ---------------------------------------------------------------------------

def buscar_ofertas_shopee():
    """
    Busca ofertas na Shopee pela Open API de afiliados.

    ATENÇÃO — esta parte só funciona quando a Shopee liberar a API:
    hoje o acesso está solicitado e aguardando liberação.

    Quando liberar, é aqui que entra o código da chamada oficial:
    - usar SHOPEE_APP_ID e SHOPEE_APP_SECRET para assinar a requisição
      (a Shopee explica a assinatura na documentação da Open API);
    - pedir produtos da categoria Casa, Cozinha e Decoração;
    - gerar o link de afiliado de cada produto aprovado.

    Por enquanto, a função avisa que a API ainda não está liberada
    e devolve uma lista vazia — o bot não inventa ofertas.
    """
    if not api_shopee_liberada():
        print("A API da Shopee ainda não foi liberada.")
        print("Configure SHOPEE_APP_ID e SHOPEE_APP_SECRET no arquivo .env")
        print("e rode de novo. Para testar sem a API, use: python main.py --teste")
        return []

    # TODO: quando a API liberar, colocar aqui a chamada real à Open API
    # da Shopee, usando SHOPEE_APP_ID e SHOPEE_APP_SECRET.
    # Cada item devolvido precisa ter: nome, categoria, preco_antigo,
    # preco_novo e link_afiliado — no mesmo formato da oferta de exemplo.
    raise NotImplementedError(
        "API liberada, mas a chamada à Open API da Shopee ainda não foi "
        "preenchida. Veja o TODO dentro de buscar_ofertas_shopee() em main.py."
    )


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
# 2) Filtrar: só a categoria certa e desconto de 40% ou mais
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
    - categoria é Casa, Cozinha e Decoração
    - desconto é 40% ou mais
    E anota o desconto calculado em cada oferta aprovada.
    """
    aprovadas = []
    for oferta in ofertas:
        desconto = desconto_percentual(oferta)
        if oferta.get("categoria") == CATEGORIA and desconto >= DESCONTO_MINIMO:
            oferta["desconto"] = desconto
            aprovadas.append(oferta)
    return aprovadas


# ---------------------------------------------------------------------------
# 3) Montar a mensagem da oferta
# ---------------------------------------------------------------------------

def montar_mensagem(oferta):
    """Monta o texto que vai para o grupo, com preços e link."""
    return (
        "🔥 OFERTA!\n\n"
        f"🛒 {oferta['nome']}\n"
        f"💰 De R$ {oferta['preco_antigo']:.2f} por R$ {oferta['preco_novo']:.2f}\n"
        f"📉 Desconto: {oferta['desconto']}% OFF\n\n"
        f"👉 Compre aqui: {oferta['link_afiliado']}"
    )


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

    if modo_teste:
        print("Modo de teste: publicando uma oferta de exemplo, sem usar a API.")
        ofertas = filtrar_ofertas([oferta_de_exemplo()])
    else:
        ofertas = filtrar_ofertas(buscar_ofertas_shopee())

    if not ofertas:
        print("Nenhuma oferta aprovada para publicar.")
        return

    for oferta in ofertas:
        enviar_telegram(montar_mensagem(oferta))


if __name__ == "__main__":
    main()
