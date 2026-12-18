import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app import create_app  # noqa: E402


@pytest.fixture()
def client(tmp_path):
    app = create_app(str(tmp_path / "teste.db"))
    app.config["TESTING"] = True
    return app.test_client()


def criar(client, **kwargs):
    dados = {"nome": "Parafuso sextavado", "sku": "PAR-001",
             "quantidade": 100, "estoque_minimo": 20, "preco": 0.85}
    dados.update(kwargs)
    return client.post("/produtos", json=dados)


def test_criar_e_listar_produto(client):
    resp = criar(client)
    assert resp.status_code == 201
    assert resp.get_json()["estoque_baixo"] is False
    lista = client.get("/produtos").get_json()
    assert len(lista) == 1 and lista[0]["sku"] == "PAR-001"


def test_sku_duplicado_retorna_409(client):
    criar(client)
    assert criar(client).status_code == 409


def test_validacao_campos_obrigatorios(client):
    assert client.post("/produtos", json={"nome": "x"}).status_code == 400
    assert criar(client, quantidade=-1).status_code == 400


def test_busca_por_nome_e_sku(client):
    criar(client)
    criar(client, nome="Porca M8", sku="POR-002")
    assert len(client.get("/produtos?busca=porca").get_json()) == 1
    assert len(client.get("/produtos?busca=PAR").get_json()) == 1


def test_atualizar_e_excluir(client):
    pid = criar(client).get_json()["id"]
    resp = client.put(f"/produtos/{pid}", json={"preco": 1.10})
    assert resp.get_json()["preco"] == 1.10
    assert client.delete(f"/produtos/{pid}").status_code == 200
    assert client.get(f"/produtos/{pid}").status_code == 404


def test_movimentacao_entrada_e_saida(client):
    pid = criar(client).get_json()["id"]
    r = client.post(f"/produtos/{pid}/movimentacoes",
                    json={"tipo": "entrada", "quantidade": 50, "motivo": "compra"})
    assert r.status_code == 201
    assert r.get_json()["produto"]["quantidade"] == 150
    r = client.post(f"/produtos/{pid}/movimentacoes",
                    json={"tipo": "saida", "quantidade": 30})
    assert r.get_json()["produto"]["quantidade"] == 120
    movs = client.get(f"/produtos/{pid}/movimentacoes").get_json()
    assert len(movs) == 2


def test_saida_maior_que_estoque_e_bloqueada(client):
    pid = criar(client, quantidade=5).get_json()["id"]
    r = client.post(f"/produtos/{pid}/movimentacoes",
                    json={"tipo": "saida", "quantidade": 10})
    assert r.status_code == 409


def test_alerta_estoque_minimo(client):
    criar(client, quantidade=10, estoque_minimo=20)  # abaixo do mínimo
    criar(client, nome="Arruela", sku="ARR-003", quantidade=500, estoque_minimo=50)
    alertas = client.get("/alertas/estoque-minimo").get_json()
    assert [a["sku"] for a in alertas] == ["PAR-001"]
    assert alertas[0]["estoque_baixo"] is True
