"""API REST de controle de estoque (Flask + SQLite).

Projeto de estudo/portfólio: produtos (CRUD), movimentações de
entrada/saída e alerta de estoque mínimo.
"""
import sqlite3

from flask import Flask, g, jsonify, request

SCHEMA = """
CREATE TABLE IF NOT EXISTS produtos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    sku TEXT NOT NULL UNIQUE,
    quantidade INTEGER NOT NULL DEFAULT 0 CHECK (quantidade >= 0),
    estoque_minimo INTEGER NOT NULL DEFAULT 0 CHECK (estoque_minimo >= 0),
    preco REAL NOT NULL DEFAULT 0 CHECK (preco >= 0)
);
CREATE TABLE IF NOT EXISTS movimentacoes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    produto_id INTEGER NOT NULL REFERENCES produtos(id),
    tipo TEXT NOT NULL CHECK (tipo IN ('entrada', 'saida')),
    quantidade INTEGER NOT NULL CHECK (quantidade > 0),
    motivo TEXT,
    criado_em TEXT NOT NULL DEFAULT (datetime('now'))
);
"""


def create_app(db_path="estoque.db"):
    app = Flask(__name__)
    app.config["DB_PATH"] = db_path

    def get_db():
        if "db" not in g:
            g.db = sqlite3.connect(app.config["DB_PATH"])
            g.db.row_factory = sqlite3.Row
            g.db.executescript(SCHEMA)
        return g.db

    @app.teardown_appcontext
    def close_db(_exc):
        db = g.pop("db", None)
        if db is not None:
            db.close()

    def produto_dict(row):
        d = dict(row)
        d["estoque_baixo"] = d["quantidade"] <= d["estoque_minimo"]
        return d

    def erro(mensagem, status=400):
        return jsonify({"erro": mensagem}), status

    @app.get("/")
    def index():
        return jsonify({
            "api": "api-estoque-flask",
            "rotas": [
                "GET /produtos", "POST /produtos",
                "GET /produtos/<id>", "PUT /produtos/<id>",
                "DELETE /produtos/<id>",
                "POST /produtos/<id>/movimentacoes",
                "GET /produtos/<id>/movimentacoes",
                "GET /alertas/estoque-minimo",
            ],
        })

    @app.get("/produtos")
    def listar_produtos():
        busca = request.args.get("busca", "").strip()
        db = get_db()
        if busca:
            rows = db.execute(
                "SELECT * FROM produtos WHERE nome LIKE ? OR sku LIKE ? ORDER BY nome",
                (f"%{busca}%", f"%{busca}%"),
            ).fetchall()
        else:
            rows = db.execute("SELECT * FROM produtos ORDER BY nome").fetchall()
        return jsonify([produto_dict(r) for r in rows])

    @app.post("/produtos")
    def criar_produto():
        dados = request.get_json(silent=True) or {}
        nome = (dados.get("nome") or "").strip()
        sku = (dados.get("sku") or "").strip()
        if not nome or not sku:
            return erro("nome e sku são obrigatórios")
        try:
            quantidade = int(dados.get("quantidade", 0))
            estoque_minimo = int(dados.get("estoque_minimo", 0))
            preco = float(dados.get("preco", 0))
        except (TypeError, ValueError):
            return erro("quantidade, estoque_minimo e preco devem ser números")
        if quantidade < 0 or estoque_minimo < 0 or preco < 0:
            return erro("valores não podem ser negativos")
        db = get_db()
        try:
            cur = db.execute(
                "INSERT INTO produtos (nome, sku, quantidade, estoque_minimo, preco)"
                " VALUES (?, ?, ?, ?, ?)",
                (nome, sku, quantidade, estoque_minimo, preco),
            )
            db.commit()
        except sqlite3.IntegrityError:
            return erro("já existe produto com esse sku", 409)
        row = db.execute("SELECT * FROM produtos WHERE id = ?", (cur.lastrowid,)).fetchone()
        return jsonify(produto_dict(row)), 201

    @app.get("/produtos/<int:produto_id>")
    def obter_produto(produto_id):
        row = get_db().execute(
            "SELECT * FROM produtos WHERE id = ?", (produto_id,)
        ).fetchone()
        if row is None:
            return erro("produto não encontrado", 404)
        return jsonify(produto_dict(row))

    @app.put("/produtos/<int:produto_id>")
    def atualizar_produto(produto_id):
        db = get_db()
        row = db.execute("SELECT * FROM produtos WHERE id = ?", (produto_id,)).fetchone()
        if row is None:
            return erro("produto não encontrado", 404)
        dados = request.get_json(silent=True) or {}
        atual = dict(row)
        for campo in ("nome", "sku"):
            if campo in dados:
                valor = str(dados[campo]).strip()
                if not valor:
                    return erro(f"{campo} não pode ser vazio")
                atual[campo] = valor
        try:
            for campo in ("quantidade", "estoque_minimo"):
                if campo in dados:
                    atual[campo] = int(dados[campo])
            if "preco" in dados:
                atual["preco"] = float(dados["preco"])
        except (TypeError, ValueError):
            return erro("quantidade, estoque_minimo e preco devem ser números")
        if atual["quantidade"] < 0 or atual["estoque_minimo"] < 0 or atual["preco"] < 0:
            return erro("valores não podem ser negativos")
        try:
            db.execute(
                "UPDATE produtos SET nome=?, sku=?, quantidade=?, estoque_minimo=?, preco=?"
                " WHERE id=?",
                (atual["nome"], atual["sku"], atual["quantidade"],
                 atual["estoque_minimo"], atual["preco"], produto_id),
            )
            db.commit()
        except sqlite3.IntegrityError:
            return erro("já existe produto com esse sku", 409)
        row = db.execute("SELECT * FROM produtos WHERE id = ?", (produto_id,)).fetchone()
        return jsonify(produto_dict(row))

    @app.delete("/produtos/<int:produto_id>")
    def excluir_produto(produto_id):
        db = get_db()
        cur = db.execute("DELETE FROM produtos WHERE id = ?", (produto_id,))
        db.commit()
        if cur.rowcount == 0:
            return erro("produto não encontrado", 404)
        return jsonify({"ok": True})

    @app.post("/produtos/<int:produto_id>/movimentacoes")
    def registrar_movimentacao(produto_id):
        db = get_db()
        row = db.execute("SELECT * FROM produtos WHERE id = ?", (produto_id,)).fetchone()
        if row is None:
            return erro("produto não encontrado", 404)
        dados = request.get_json(silent=True) or {}
        tipo = dados.get("tipo")
        if tipo not in ("entrada", "saida"):
            return erro("tipo deve ser 'entrada' ou 'saida'")
        try:
            quantidade = int(dados.get("quantidade", 0))
        except (TypeError, ValueError):
            return erro("quantidade deve ser um número inteiro")
        if quantidade <= 0:
            return erro("quantidade deve ser maior que zero")
        nova_qtd = row["quantidade"] + quantidade if tipo == "entrada" \
            else row["quantidade"] - quantidade
        if nova_qtd < 0:
            return erro("estoque insuficiente para essa saída", 409)
        db.execute("UPDATE produtos SET quantidade = ? WHERE id = ?",
                   (nova_qtd, produto_id))
        cur = db.execute(
            "INSERT INTO movimentacoes (produto_id, tipo, quantidade, motivo)"
            " VALUES (?, ?, ?, ?)",
            (produto_id, tipo, quantidade, dados.get("motivo")),
        )
        db.commit()
        mov = db.execute("SELECT * FROM movimentacoes WHERE id = ?",
                         (cur.lastrowid,)).fetchone()
        produto = db.execute("SELECT * FROM produtos WHERE id = ?",
                             (produto_id,)).fetchone()
        return jsonify({"movimentacao": dict(mov),
                        "produto": produto_dict(produto)}), 201

    @app.get("/produtos/<int:produto_id>/movimentacoes")
    def listar_movimentacoes(produto_id):
        db = get_db()
        if db.execute("SELECT 1 FROM produtos WHERE id = ?",
                      (produto_id,)).fetchone() is None:
            return erro("produto não encontrado", 404)
        rows = db.execute(
            "SELECT * FROM movimentacoes WHERE produto_id = ? ORDER BY id DESC",
            (produto_id,),
        ).fetchall()
        return jsonify([dict(r) for r in rows])

    @app.get("/alertas/estoque-minimo")
    def alertas_estoque_minimo():
        rows = get_db().execute(
            "SELECT * FROM produtos WHERE quantidade <= estoque_minimo ORDER BY nome"
        ).fetchall()
        return jsonify([produto_dict(r) for r in rows])

    # CORS simples para o front-end de estudo (estoque-web) consumir a API.
    @app.after_request
    def cors(resp):
        resp.headers["Access-Control-Allow-Origin"] = "*"
        resp.headers["Access-Control-Allow-Headers"] = "Content-Type"
        resp.headers["Access-Control-Allow-Methods"] = "GET,POST,PUT,DELETE,OPTIONS"
        return resp

    return app
