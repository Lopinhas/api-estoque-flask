# 📦 API de Controle de Estoque (Flask + SQLite)

API REST para controle de estoque de um almoxarifado: cadastro de produtos, movimentações de entrada/saída e alerta de estoque mínimo.

> Projeto de estudo/portfólio, inspirado na minha experiência prática como Auxiliar de Almoxarifado. Não é um sistema em produção — é a aplicação do que venho estudando em Engenharia de Software a um problema real que conheço de perto.

## O que faz

- **Produtos (CRUD completo)**: criar, listar (com busca por nome/SKU), consultar, atualizar e excluir
- **Movimentações**: registrar entrada e saída de estoque, com histórico por produto
- **Regra de negócio**: saída maior que o estoque disponível é bloqueada (HTTP 409)
- **Alerta de estoque mínimo**: lista os produtos que atingiram o nível mínimo de reposição
- **Validações**: SKU único, campos obrigatórios, valores não negativos

## Tecnologias

- Python 3 · Flask · SQLite (biblioteca padrão, sem ORM) · pytest

## Como rodar

```bash
git clone https://github.com/Lopinhas/api-estoque-flask.git
cd api-estoque-flask
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python run.py
```

A API sobe em `http://127.0.0.1:5000` e cria o banco `estoque.db` automaticamente.

### Exemplos de uso

```bash
# Criar produto
curl -X POST http://127.0.0.1:5000/produtos -H "Content-Type: application/json" \
  -d '{"nome":"Parafuso sextavado","sku":"PAR-001","quantidade":100,"estoque_minimo":20,"preco":0.85}'

# Registrar saída
curl -X POST http://127.0.0.1:5000/produtos/1/movimentacoes \
  -H "Content-Type: application/json" -d '{"tipo":"saida","quantidade":30,"motivo":"produção"}'

# Produtos em nível de reposição
curl http://127.0.0.1:5000/alertas/estoque-minimo
```

## Rotas

| Método | Rota | Descrição |
|---|---|---|
| GET | `/produtos?busca=` | Lista produtos (busca opcional por nome/SKU) |
| POST | `/produtos` | Cria produto |
| GET | `/produtos/<id>` | Consulta um produto |
| PUT | `/produtos/<id>` | Atualiza campos do produto |
| DELETE | `/produtos/<id>` | Exclui produto |
| POST | `/produtos/<id>/movimentacoes` | Registra entrada/saída |
| GET | `/produtos/<id>/movimentacoes` | Histórico de movimentações |
| GET | `/alertas/estoque-minimo` | Produtos no nível mínimo ou abaixo |

## Testes

```bash
python -m pytest -q
```

Os testes cobrem CRUD, SKU duplicado, validações, busca, movimentações, bloqueio de saída sem estoque e alerta de estoque mínimo.

## Estrutura

```
api-estoque-flask/
├── app/__init__.py   # aplicação Flask (rotas + banco SQLite)
├── run.py            # ponto de entrada
├── tests/test_api.py # testes automatizados (pytest)
└── requirements.txt
```

## O que este projeto demonstra

- Construção de API REST com verbos HTTP e códigos de status corretos (201, 400, 404, 409)
- Modelagem de banco relacional simples (produtos × movimentações)
- Regras de negócio e validação de entrada
- Testes automatizados desde o início

## Próximos passos (estudo)

- [ ] Autenticação simples (token)
- [ ] Paginação na listagem
- [ ] Relatório de movimentações por período

---

Feito por [Lucas Pereira Lopes](https://github.com/Lopinhas) · Estudante de Engenharia de Software
