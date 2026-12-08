# Aureon Bot

Bot do Telegram que divulga ofertas da Shopee no grupo **GRUPO TESTE**.

- Bot: **@AureonBot** (nome: Joaquim)
- Categoria: **Casa, Cozinha e Decoração**
- Desconto mínimo: **40%**
- Grupo: GRUPO TESTE

## Como funciona

1. O bot busca ofertas na Shopee.
2. Filtra só Casa, Cozinha e Decoração, com 40% de desconto ou mais.
3. Monta a mensagem com nome do produto, preço antigo, preço novo, desconto e link de afiliado.
4. Envia a mensagem no grupo do Telegram.

## O que precisa para rodar

- Python 3.10 ou mais novo (só a biblioteca padrão, não precisa instalar nada).
- O token do bot do Telegram.
- O ID do grupo no Telegram.
- App ID e Secret da API de afiliados da Shopee (só quando a Shopee liberar).

## Como configurar

1. Copie o arquivo de exemplo e crie o seu `.env`:

```bash
cp .env.example .env
```

2. Abra o `.env` e preencha:

```bash
TELEGRAM_BOT_TOKEN=cole_o_token_do_bot_aqui
TELEGRAM_CHAT_ID=cole_o_id_do_grupo_aqui
SHOPEE_APP_ID=
SHOPEE_APP_SECRET=
```

Deixe `SHOPEE_APP_ID` e `SHOPEE_APP_SECRET` vazios enquanto a API não liberar.

> Nunca mande o token, o App ID ou o Secret em chat, grupo ou print. O arquivo `.env` já está no `.gitignore` e não vai para o GitHub.

### Como descobrir o ID do grupo (TELEGRAM_CHAT_ID)

1. Com o bot já no grupo como admin, mande qualquer mensagem no grupo.
2. No navegador, abra: `https://api.telegram.org/botSEU_TOKEN/getUpdates`
3. Procure o `"chat":{"id": -100...}` do grupo. Esse número (com o sinal de menos) é o `TELEGRAM_CHAT_ID`.

## Como rodar

Testar sem a API da Shopee (publica uma oferta de exemplo no grupo):

```bash
python main.py --teste
```

Rodar de verdade (só funciona quando a API da Shopee liberar):

```bash
python main.py
```

## O que já funciona e o que falta

**Já pronto:**

- Leitura das configurações pelo `.env`.
- Filtro de categoria e desconto mínimo de 40%.
- Mensagem da oferta com preços, desconto e link.
- Envio no Telegram.
- Modo de teste (`--teste`), que publica uma oferta de exemplo sem precisar da API.

**Só quando a API da Shopee liberar:**

- A busca real de ofertas na Shopee. Hoje a função `buscar_ofertas_shopee()` em `main.py` avisa que a API não está liberada e não inventa ofertas. Quando liberar, é só preencher o `TODO` dentro dela com a chamada oficial da Open API, usando `SHOPEE_APP_ID` e `SHOPEE_APP_SECRET`, e preencher `SHOPEE_APP_ID` e `SHOPEE_APP_SECRET` no `.env`.

## Arquivos

- `main.py` — o código do bot.
- `.env.example` — modelo do arquivo de configuração (sem valores reais).
- `.gitignore` — impede que o `.env` vá para o GitHub.
- `README.md` — este arquivo.
