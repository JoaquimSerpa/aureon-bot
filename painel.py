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
import urllib.parse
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
            itens_html += f"""
            <li class="item-fila">
              <div>
                <strong>{escapar(item.get("nome", ""))}</strong><br>
                <span class="muted">De R$ {escapar(item.get("preco_antigo", ""))} por R$ {escapar(item.get("preco_novo", ""))} · {escapar(item.get("categoria", ""))}</span>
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
      <p class="muted">Itens daqui vão primeiro, na ordem, antes das ofertas da Shopee.</p>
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

        <button class="btn btn-adicionar" type="submit">➕ Adicionar na fila</button>
      </form>
    </div>

    <div class="cartao">
      <h2>📋 Fila manual ({len(fila)} itens)</h2>
      <ul class="fila">{itens_html}</ul>
    </div>

    <p class="muted" style="text-align: center;">Para rodar sozinho a cada 5 minutos, use o Agendador de Tarefas do Windows com o comando <strong>py main.py</strong> na pasta do bot. Veja o README.md.</p>
  </div>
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
