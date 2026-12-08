# Aureon Bot

Bot do Telegram que divulga ofertas da Shopee no grupo **GRUPO TESTE**.

- Bot: **@AureonBot** (nome: Joaquim)
- Categoria: **Casa, Cozinha e Decoração**
- Desconto mínimo: **40%**
- Grupo: GRUPO TESTE

## Como funciona

1. O bot busca ofertas na Shopee.
2. Primeiro publica os itens que você colocou à mão no painel.
3. Depois publica as ofertas da API da Shopee.
4. Filtra só a categoria que você escolheu, com o desconto mínimo que você escolheu.
5. Monta a mensagem com nome do produto, preço antigo, preço novo, desconto e link de afiliado.
6. Envia a mensagem no grupo do Telegram.

Você não precisa mexer no código para mudar nada. Tudo se muda no painel.

## O painel de controle (o jeito fácil)

O painel é uma página que abre no seu navegador, com botões grandes e bordas arredondadas. Por ele você:

- **Liga e desliga o bot** (botão Começar a rodar / Parar o bot)
- **Muda o tempo entre uma mensagem e outra** (em minutos, padrão 5)
- **Muda quantas ofertas por rodada** (padrão 1)
- **Muda o desconto mínimo** (padrão 40%)
- **Muda a categoria**
- **Adiciona itens manualmente**, com nome, preço antigo, preço novo e link de afiliado
- **Cola só o link de afiliado** e o painel busca o produto sozinho (veja abaixo)

### Colar só o link de afiliado (novo)

No painel, na parte de adicionar item manualmente, tem um campo **“Colar link de afiliado”**:

1. Cole o link da Shopee (pode ser o link curto `s.shopee.com.br/...`).
2. Clique em **Buscar produto**.
3. O painel mostra uma prévia com a foto, o nome, o preço, o desconto e quantos já venderam — e já preenche os campos do formulário para você conferir e corrigir, se precisar.
4. Clique em **Adicionar na fila**.

Se o produto for de outra categoria, o painel avisa que ele não vai passar no filtro do bot, a menos que você mude a categoria. Se não houver preço antigo nem desconto, o painel avisa que o desconto fica 0% e não passa no filtro de 40% — nesse caso, preencha o preço antigo à mão, se o produto tiver desconto.

> A Shopee às vezes bloqueia a leitura automática do produto. Nesse caso o painel avisa e você preenche os campos à mão, como antes. Nada é inventado: sem os dados da Shopee, o painel não cria nome nem preço.

Exemplo testado: o link `https://s.shopee.com.br/qlfWPMPjZ` é de uma **Memória RAM Kingston Fury Renegade RGB, 256GB, DDR4** (loja Kabum), por **R$ 38.823,52** (R$ 36.823,52 no Pix). A categoria dela é **Computadores e Acessórios**, não Casa, Cozinha e Decoração, e ela não tinha preço antigo nem desconto — então ela **não seria publicada automaticamente** pelo bot, que só publica Casa, Cozinha e Decoração com 40% de desconto ou mais.
- **Vê a fila manual** e remove itens dela
- **Vê quantos itens já foram postados**

### Como abrir o painel

1. Abra o terminal na pasta do bot.
2. Rode:

```bash
py painel.py
```

3. Abra no navegador:

```
http://localhost:8000
```

4. Para fechar o painel, volte no terminal e aperte **Ctrl + C**.

O que você muda no painel fica salvo nos arquivos `config.json` e `fila.json`, na mesma pasta. O `main.py` lê esses arquivos toda vez que roda. O arquivo `posted.json` guarda o que já foi publicado, para o bot não repetir a mesma oferta.

> O painel só funciona no seu computador. Não tem token nem senha nele.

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

No Windows, pode copiar o arquivo no Explorador e renomear para `.env`.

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
2. Adicione o bot `@getmyid_bot` no grupo e mande `/myid` marcando ele.
3. Ele responde com o ID do grupo (o número com o sinal de menos, começando com `-100...`). Esse é o `TELEGRAM_CHAT_ID`.

## Como rodar o bot

Testar sem a API da Shopee (publica uma oferta de exemplo no grupo):

```bash
py main.py --teste
```

Rodar de verdade (publica os itens da fila manual e, quando a API liberar, as ofertas da Shopee):

```bash
py main.py
```

Cada vez que roda, o bot publica só o número de ofertas que está no painel (padrão 1 por rodada). Se o bot estiver parado no painel, ele não publica nada. O modo `--teste` continua funcionando, porque é um teste feito à mão.

## Deixar rodando sozinho a cada 5 minutos (Windows)

O bot sozinho não fica ligado o tempo todo. Quem faz ele rodar de tempos em tempos é o **Agendador de Tarefas do Windows**:

1. Abra o **Agendador de Tarefas** no Windows.
2. Clique em **Criar Tarefa Básica**.
3. Nome: `Aureon Bot`.
4. Gatilho: **Diariamente**, e marque **Repetir a tarefa a cada 5 minutos**, até o fim do dia.
5. Ação: **Iniciar um programa**.
   - Programa: `py`
   - Argumentos: `main.py`
   - Iniciar em: a pasta onde está o `main.py` (por exemplo, `B:\Downloads\aureon-bot-main\aureon-bot-main`).
6. Salve a tarefa.

Com o tempo de **5 minutos no painel** e a tarefa repetindo a **cada 5 minutos**, o bot publica 1 oferta a cada 5 minutos — 12 por hora. Para mudar o tempo, mude nos dois lugares: no painel e no Agendador de Tarefas.

> O computador precisa estar ligado para a tarefa rodar. Se o bot estiver parado no painel, a tarefa roda mas não publica nada.

## O que já funciona e o que falta

**Já pronto:**

- Leitura das configurações pelo `.env`.
- Painel de controle (`painel.py`) com ligar/desligar, tempo, desconto, categoria e fila manual.
- Colar só o link de afiliado: o painel busca nome, foto, preço, desconto, vendidos e categoria na Shopee e já preenche o formulário (com aviso se a categoria não for a do bot ou se não houver desconto).
- Filtro de categoria e desconto mínimo.
- Mensagem da oferta com preços, desconto e link.
- Envio no Telegram.
- Modo de teste (`--teste`), que publica uma oferta de exemplo sem precisar da API.
- Controle para não repetir ofertas já publicadas (`posted.json`).

**Só quando a API da Shopee liberar:**

- A busca real de ofertas na Shopee. Hoje a função `buscar_ofertas_shopee()` em `main.py` avisa que a API não está liberada e não inventa ofertas. Quando liberar, é só preencher o `TODO` dentro dela com a chamada oficial da Open API, usando `SHOPEE_APP_ID` e `SHOPEE_APP_SECRET`, e preencher `SHOPEE_APP_ID` e `SHOPEE_APP_SECRET` no `.env`.

## Arquivos

- `main.py` — o código do bot.
- `painel.py` — o painel de controle (abre em http://localhost:8000).
- `config.json` — as configurações que você muda no painel (local, não vai para o GitHub).
- `fila.json` — os itens que você adicionou à mão no painel (local, não vai para o GitHub).
- `posted.json` — o que já foi publicado, para não repetir (local, não vai para o GitHub).
- `.env.example` — modelo do arquivo de configuração (sem valores reais).
- `.gitignore` — impede que o `.env` e os arquivos locais vão para o GitHub.
- `README.md` — este arquivo.
