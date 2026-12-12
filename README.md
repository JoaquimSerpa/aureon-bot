# Aureon Bot

Bot do Telegram que divulga ofertas da Shopee em **4 grupos**, todos
controlados por **um painel só** em http://localhost:8000.

- Bot: **@AureonBot**
- Grupos: 🏠 **Casa e Cozinha**, 🔌 **Eletrodomésticos**, 💻 **Eletrônicos**, 👕 **Roupas**
- Desconto mínimo: **40%** (padrão, muda por grupo)
- Vendas mínimas: **500** (padrão, muda por grupo)

## Como funciona

1. O bot busca ofertas na Shopee — mas **não publica direto**.
2. Tudo que ele acha e passa no filtro vai para **"Para aprovar"** no painel.
3. Você vê cada item com foto inteira em alta resolução, nome, preços, desconto, vendidos, avaliação e a comissão que você ganha nele, e clica em **Confirmar** ou **Cancelar**.
4. Confirmar move o item para **"Em divulgação"**. Cancelar apaga o item da lista.
5. O bot só publica itens de "Em divulgação", **em rodízio**: publica 1 por rodada, depois o próximo, e quando acaba a lista volta ao primeiro. O item **não sai** da divulgação depois de publicar.
6. Para tirar um item da divulgação, clique em **Remover**. Para pausar sem apagar, use a pausa automática (abaixo) ou Remover.
7. Filtro: só entra em "Para aprovar" produto com desconto igual ou maior que o mínimo e com vendidos igual ou maior que as **vendas mínimas** (padrão 500). Em Casa e Cozinha, a categoria também é filtrada pelo código confirmado da Shopee (100636). Nos outros grupos o código da categoria ainda não foi confirmado na API, então a busca é por palavra-chave do grupo — não inventamos código de categoria.
8. Item manual também vai para "Para aprovar" primeiro — nunca direto para divulgação.
9. O bot nunca repete um item que já está em pendentes, em divulgação, pausado ou já postado.

Você não precisa mexer no código para mudar nada. Tudo se muda no painel.

### Passo a passo no dia a dia

1. Abra o painel (`py painel.py` e `http://localhost:8000`).
2. Clique num grupo na tela inicial.
3. Clique em **🔍 Buscar novas ofertas** (ou rode `py main.py --buscar --grupo eletronicos` no terminal). Espere a busca terminar — ela não publica nada.
4. Em **"Para aprovar"**, confirme só os produtos que você gostar e cancele o resto.
5. Deixe o bot em **"Rodando"** no painel. O Agendador de Tarefas do Windows roda `py main.py --grupo <grupo>` a cada 5 minutos e ele publica 1 item aprovado por vez, em rodízio.
6. Se um item não estiver vendendo ou você não quiser mais divulgar, clique em **Remover** em "Em divulgação".
7. Quando quiser mais itens, clique em **Buscar novas ofertas** de novo e aprove mais.

## O painel de controle

Visual novo: dashboard de tela cheia, menu lateral à esquerda
(Início, 4 grupos, Para aprovar, Em divulgação, Estatísticas,
Configurações), fundo preto profundo com verde menta, minimalista e
clean. Cartões de produtos no padrão "Produtos quentes": fundo branco,
foto grande e inteira (sem corte e sem serrilhado), foguinho de "em alta",
abinha verde com a comissão que você ganha no item e só os botões
Confirmar/Cancelar.

Por ele você:

- **Vê os 4 grupos** na tela inicial, com quantos estão para aprovar, em divulgação e se o bot está rodando
- **Liga e desliga o bot de cada grupo**
- **Busca novas ofertas** por grupo — enche "Para aprovar", sem publicar
- **Aprova ou cancela itens** em "Para aprovar" (botões Confirmar / Cancelar)
- **Vê e remove itens** em "Em divulgação" (botão Remover), com quantas vezes cada um já foi postado
- **Muda o tempo entre mensagens** (em minutos, padrão 5), **ofertas por rodada** (padrão 1), **desconto mínimo** (padrão 40%), **vendas mínimas** (padrão 500) e **categoria** — tudo por grupo
- **Adiciona itens manualmente** — eles vão para "Para aprovar"
- **Cola só o link de afiliado** e o painel busca o produto sozinho (veja abaixo)
- **Conecta o grupo no Telegram** com o ID do grupo e o botão Testar conexão
- **Vê as Estatísticas** de vendas e comissão estimada
- **Liga a pausa automática** por falta de venda (desligada por padrão)

### Colar só o link de afiliado

No painel de cada grupo, na parte de adicionar item:

1. Cole o link da Shopee (pode ser o link curto `s.shopee.com.br/...`).
2. Clique em **Buscar produto**.
3. O painel mostra uma prévia com a foto, o nome, o preço, o desconto e quantos já venderam — e já preenche os campos do formulário para você conferir e corrigir, se precisar.
4. Clique em **Adicionar para aprovar**.

> Como funciona por dentro: o painel segue o link curto até a página do produto, tira o código da loja e do item, e busca os dados na **API oficial de afiliados** (`productOfferV2` com shopId + itemId), usando o App ID e o Secret do `.env`. Sem credencial no `.env`, ou se o produto não tiver oferta de afiliado, ele tenta ler a página como antes — e a Shopee às vezes bloqueia essa leitura (erro 403). Nesse caso o painel avisa e você preenche os campos à mão. Nada é inventado: sem os dados da Shopee, o painel não cria nome nem preço.

Exemplo testado: o link `https://s.shopee.com.br/5VXWC6tYD5` foi testado no painel real em 2026-12-08 e buscou certo pela API. O link `https://s.shopee.com.br/qlfWPMPjZ` é de uma **Memória RAM Kingston Fury Renegade RGB, 256GB, DDR4** (loja Kabum), por **R$ 38.823,52** (R$ 36.823,52 no Pix). A categoria dela é **Computadores e Acessórios**, não Casa, Cozinha e Decoração, e ela não tinha preço antigo nem desconto — então ela **não seria publicada automaticamente** pelo bot, que só publica Casa, Cozinha e Decoração com 40% de desconto ou mais.

### Conectar ao grupo no Telegram

Em cada grupo, na seção "Conectar ao grupo no Telegram":

1. Coloque o **@AureonBot como administrador** do grupo.
2. Pegue o **ID do grupo** com o **@getmyid_bot** dentro do grupo (o número começa com `-100...`).
3. Cole só o ID no campo e clique em **Testar conexão**. O painel salva o ID e manda uma mensagem de teste no grupo.
4. Se der erro, a mensagem diz o motivo em português (bot não é admin, ID errado, token faltando no `.env`).

Não há campo de link do grupo — o link sozinho não conecta nada, só o ID conecta. O ID fica salvo na config do grupo (`telegram_chat_id`).

### Estatísticas

Aba **Estatísticas** no menu lateral, com seletor Hoje / 7 / 30 / 90 dias:

- **Métricas principais:** Cliques, Pedido, Comissão est. (R$), Itens vendidos, Valor do pedido (R$), Novos compradores
- **Detalhes de cliques**
- **Meus Top 5 produtos:** Produto, Itens vendidos, Comissão est. (R$)

Os dados vêm da API de afiliados (`conversionReport`, no máximo os últimos 90 dias), agregados no painel. **Valores são estimados** — a Shopee atualiza 1x por dia, com até 24h de atraso, e um pedido pode ser cancelado ou devolvido depois. Para o valor final que vai cair na conta, confira o painel de pagamento da Shopee.

**Cliques não funcionam pela API:** a Shopee não devolve cliques na API de afiliados. O cartão de Cliques mostra "—" / "não disponível pela API", sem inventar número. Para saber os cliques, use o Relatório de cliques no portal da Shopee.

Se a API falhar ou não houver dados, a tela mostra zeros e traços com a mensagem do erro — nada é inventado.

### Pausa automática por falta de venda

**Desligada por padrão.** Para ligar, marque "Pausar item sem venda" nas configurações do grupo e escolha o prazo (padrão: 7 dias).

Quando ligada, na busca e no rodízio o bot verifica as vendas pela API e **pausa** (move para a lista "Pausados", sem apagar os dados) o item aprovado que:
- está aprovado há mais dias que o prazo, **e**
- já foi postado pelo menos 3 vezes, **e**
- não vendeu nenhuma unidade no período.

Item novo não é pausado — ele ainda não teve tempo de vender. Item sem `itemid` (manual antigo) nunca é pausado. Se a API falhar, **nada é pausado** (falha segura). Para voltar a divulgar um item pausado, clique em "Voltar a divulgar" na lista de Pausados.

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

4. Para fechar o painel, volte no terminal e aperte **Ctrl + C**. Se fechar o terminal, o site para de abrir — é preciso rodar `py painel.py` de novo.

O que você muda no painel fica salvo nos arquivos `config-<grupo>.json`, `pendentes-<grupo>.json`, `aprovados-<grupo>.json` e `posted-<grupo>.json`, na mesma pasta. Casa e Cozinha usa os arquivos sem sufixo (`config.json` etc), que já existiam.

> O painel só funciona no seu computador. Não tem token nem senha nele.

## O que precisa para rodar

- Python 3.10 ou mais novo (só a biblioteca padrão, não precisa instalar nada).
- O token do bot do Telegram.
- O ID de cada grupo no Telegram.
- App ID e Secret da API de afiliados da Shopee.

## Como configurar

1. Copie o arquivo de exemplo e crie o seu `.env`:

```bash
cp .env.example .env
```

No Windows, pode copiar o arquivo no Explorador e renomear para `.env`.

2. Abra o `.env` e preencha:

```bash
TELEGRAM_BOT_TOKEN=cole_o_token_do_bot_aqui
TELEGRAM_CHAT_ID=cole_o_id_do_grupo_de_casa_e_cozinha_aqui
SHOPEE_APP_ID=
SHOPEE_APP_SECRET=
```

> Nunca mande o token, o App ID ou o Secret em chat, grupo ou print. O arquivo `.env` já está no `.gitignore` e não vai para o GitHub.

### Como descobrir o ID do grupo

1. Com o bot já no grupo como admin, mande qualquer mensagem no grupo.
2. Adicione o bot `@getmyid_bot` no grupo e mande `/myid` marcando ele.
3. Ele responde com o ID do grupo (o número com o sinal de menos, começando com `-100...`). Cole esse ID no painel, na seção "Conectar ao grupo no Telegram" daquele grupo.

## Como atualizar no seu PC (quando receber os arquivos novos)

Os arquivos `config.json`, `config-<grupo>.json`, `fila.json`, `posted.json`, `pendentes.json`, `aprovados.json`, `pausados.json` e `.env` são só seus — eles não vão para o GitHub. Só `main.py`, `painel.py`, `README.md` e `.gitignore` mudaram.

1. Feche o painel (Ctrl + C no terminal do painel).
2. Copie `main.py` e `painel.py` novos para a pasta do bot no seu PC (a mesma pasta onde já estão `config.json` e `.env`). **Não apague** `config.json`, `.env`, `fila.json`, `posted.json`, `pendentes.json` nem `aprovados.json`.
3. Abra o painel (`py painel.py`) e confira que aparecem os 4 grupos na tela inicial, com o visual novo escuro e verde.
4. Casa e Cozinha mantém tudo que já tinha (config, pendentes, aprovados e postados). Os outros 3 grupos começam vazios, com 40% de desconto, 500 vendas mínimas e 5 minutos.
5. Clique em **Buscar novas ofertas**, aprove os itens que gostar e deixe o bot em **Rodando**.

## Como criar um grupo novo no Telegram

Para cada grupo novo (Eletrodomésticos, Eletrônicos e Roupas já estão no painel, mas o grupo no Telegram ainda precisa existir):

1. Crie o grupo no Telegram.
2. Coloque o **@AureonBot como administrador** do grupo.
3. Pegue o **ID do grupo** com o @getmyid_bot e cole no painel daquele grupo (Testar conexão).
4. Crie uma **nova tarefa no Agendador de Tarefas do Windows** para esse grupo (veja abaixo) — uma tarefa por grupo, porque cada grupo roda separado.

## Como rodar o bot

Testar sem a API da Shopee (publica uma oferta de exemplo no grupo):

```bash
py main.py --teste --grupo casa
```

Buscar ofertas novas sem publicar (enche "Para aprovar" no painel):

```bash
py main.py --buscar --grupo eletronicos
```

Rodar de verdade (publica só os itens aprovados, em rodízio):

```bash
py main.py --grupo roupas
```

Ver as estatísticas no terminal (últimos 30 dias, ou `--dias=7`):

```bash
py main.py --estatisticas --dias=30
```

Rodar a pausa automática à mão:

```bash
py main.py --pausar-sem-venda --grupo eletronicos
```

Sem `--grupo`, o grupo é **casa** (Casa e Cozinha). Cada vez que roda, o bot publica só o número de ofertas que está no painel (padrão 1 por rodada). Se o bot estiver parado no painel daquele grupo, ele não publica nada. O modo `--teste` continua funcionando, porque é um teste feito à mão. O modo `--buscar` também funciona com o bot parado, porque ele não publica nada — só busca.

## Deixar rodando sozinho a cada 5 minutos (Windows)

O bot sozinho não fica ligado o tempo todo. Quem faz ele rodar de tempos em tempos é o **Agendador de Tarefas do Windows**. Agora é **uma tarefa por grupo**:

1. Abra o **Agendador de Tarefas** no Windows.
2. Clique em **Criar Tarefa Básica**.
3. Nome: `Aureon Bot - Casa` (repita para cada grupo, trocando o nome e o grupo).
4. Gatilho: **Diariamente**, e marque **Repetir a tarefa a cada 5 minutos**, até o fim do dia.
5. Ação: **Iniciar um programa**.
   - Programa: caminho completo do `py.exe` (ex.: `C:\Users\Joaquim Serpa\AppData\Local\Microsoft\WindowsApps\py.exe` — o `py` sozinho já deu erro de arquivo não encontrado antes)
   - Argumentos: `main.py --grupo casa`
   - Iniciar em: a pasta onde está o `main.py`.
6. Salve a tarefa. Repita para `eletrodomesticos`, `eletronicos` e `roupas`, trocando o `--grupo` em cada uma.

Com o tempo de **5 minutos no painel** e a tarefa repetindo a **cada 5 minutos**, o bot publica 1 oferta a cada 5 minutos por grupo — 12 por hora por grupo. Para mudar o tempo, mude nos dois lugares: no painel daquele grupo e no Agendador de Tarefas.

> O computador precisa estar ligado para a tarefa rodar. Se o bot estiver parado no painel, a tarefa roda mas não publica nada.

## O que já funciona e o que falta

**Já pronto:**

- Multi-grupo: 4 grupos com config, pendentes, aprovados, postados e pausados separados; tela inicial com cartões dos grupos.
- Visual novo: dashboard de tela cheia, menu lateral, fundo preto, verde menta, minimalista, cartões de produtos compactos.
- Leitura das configurações pelo `.env` e pela config de cada grupo.
- Painel de controle (`painel.py`) com ligar/desligar, tempo, desconto, vendas mínimas, categoria, busca de ofertas, "Para aprovar" (Confirmar/Cancelar) e "Em divulgação" (Remover, com vezes postado) por grupo.
- Fluxo de aprovação: busca só enche pendentes (`py main.py --buscar --grupo <grupo>`); o bot normal só publica aprovados em rodízio, sem apagá-los; item manual vai para "Para aprovar".
- Migração automática: itens antigos da `fila.json` viram aprovados na primeira leitura (só Casa e Cozinha).
- Colar só o link de afiliado: o painel busca nome, foto, preço, desconto, vendidos e categoria na API oficial da Shopee (`productOfferV2` com shopId + itemId).
- Filtro de categoria (só Casa e Cozinha com código confirmado), desconto mínimo e vendas mínimas (padrão 500).
- Mensagem da oferta com preços, desconto, vendidos, avaliação e link.
- Envio no Telegram por grupo (ID salvo na config do grupo, ou TELEGRAM_CHAT_ID do .env para Casa).
- Testar conexão: salva o ID do grupo e manda mensagem de teste no Telegram.
- Estatísticas reais via `conversionReport`: pedidos, itens vendidos, valor, comissão estimada, novos compradores e Top 5.
- Pausa automática por falta de venda (desligada por padrão).
- Modo de teste (`--teste`), que publica uma oferta de exemplo sem precisar da API.
- Controle para não repetir ofertas já publicadas (`posted.json`) nem duplicar itens em pendentes/aprovados/pausados.

**Ainda não funciona / falta:**

- **Cliques:** a API de afiliados da Shopee não devolve cliques. O cartão mostra "—". Para saber os cliques, use o Relatório de cliques no portal da Shopee.
- **Códigos de categoria dos outros grupos:** só o código de Casa, Cozinha e Decoração (100636) foi confirmado na API. Eletrodomésticos, Eletrônicos e Roupas buscam por palavra-chave. Se a Shopee confirmar os códigos, é só adicionar em `CATEGORIAS_SHOPEE` no `main.py`.
- **Comissão final paga:** a API traz a comissão estimada. O valor final só aparece no painel de pagamento da Shopee (precisa do `validationId` de lá).
- **Busca por categoria nos outros grupos:** hoje é por palavra-chave; pode trazer produto de categoria vizinha. O filtro de desconto e vendas mínimas continua valendo.

## Arquivos

- `main.py` — o código do bot (com `--grupo`, `--estatisticas` e `--pausar-sem-venda`).
- `painel.py` — o painel de controle (abre em http://localhost:8000).
- `config.json` — config de Casa e Cozinha (local, não vai para o GitHub). Inclui `vendas_minimas`, `indice_rodizio`, `telegram_chat_id`, `pausar_sem_venda` e `pausar_sem_venda_dias`.
- `config-<grupo>.json` — config de cada outro grupo (local, não vai para o GitHub).
- `fila.json` — itens antigos adicionados à mão (local, não vai para o GitHub). Na primeira leitura, eles migram sozinhos para `aprovados.json` e a fila fica vazia.
- `pendentes.json` / `pendentes-<grupo>.json` — itens esperando aprovação (local, não vai para o GitHub).
- `aprovados.json` / `aprovados-<grupo>.json` — itens confirmados, em divulgação, em rodízio (local, não vai para o GitHub). Cada item guarda `vezes_postado` e `aprovado_em`.
- `pausados.json` / `pausados-<grupo>.json` — itens pausados pela pausa automática (local, não vai para o GitHub).
- `posted.json` / `posted-<grupo>.json` — o que já foi publicado, para não repetir (local, não vai para o GitHub).
- `estatisticas-<dias>d.json` — cache das estatísticas (1h, local, não vai para o GitHub).
- `.env.example` — modelo do arquivo de configuração (sem valores reais).
- `.gitignore` — impede que o `.env` e os arquivos locais vão para o GitHub.
- `README.md` — este arquivo.
