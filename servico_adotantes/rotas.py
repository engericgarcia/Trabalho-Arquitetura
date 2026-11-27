from flask import Blueprint, jsonify, request

import regras

rotas = Blueprint("adotantes", __name__, url_prefix="/api")


def nao_encontrado():
    return jsonify(erro="Adotante não encontrado."), 404


@rotas.post("/adotantes")
def criar():
    adotante = regras.criar(request.get_json(silent=True) or {})
    return jsonify(adotante.para_dict()), 201


@rotas.get("/adotantes")
def listar():
    return jsonify([a.para_dict() for a in regras.listar()])


@rotas.get("/adotantes/<int:adotante_id>")
def buscar(adotante_id):
    adotante = regras.buscar(adotante_id)
    return jsonify(adotante.para_dict()) if adotante else nao_encontrado()


@rotas.put("/adotantes/<int:adotante_id>")
def editar(adotante_id):
    adotante = regras.buscar(adotante_id)
    if not adotante:
        return nao_encontrado()
    return jsonify(regras.editar(adotante, request.get_json(silent=True) or {}).para_dict())


@rotas.patch("/adotantes/<int:adotante_id>/inativar")
def inativar(adotante_id):
    adotante = regras.buscar(adotante_id)
    if not adotante:
        return nao_encontrado()
    regras.inativar(adotante)
    return "", 204


@rotas.get("/adotantes/<int:adotante_id>/historico")
def historico(adotante_id):
    adotante = regras.buscar(adotante_id)
    if not adotante:
        return nao_encontrado()
    return jsonify([r.para_dict() for r in regras.historico(adotante)])


# ---- Rotas que o serviço de ADOÇÕES vai chamar ----

@rotas.get("/adotantes/<int:adotante_id>/apto")
def apto(adotante_id):
    adotante = regras.buscar(adotante_id)
    return jsonify(regras.situacao(adotante)) if adotante else nao_encontrado()


@rotas.post("/adotantes/<int:adotante_id>/adocoes")
def registrar_adocao(adotante_id):
    adotante = regras.buscar(adotante_id)
    if not adotante:
        return nao_encontrado()
    registro = regras.registrar_adocao(adotante, request.get_json(silent=True) or {})
    return jsonify(registro.para_dict()), 201


@rotas.delete("/adotantes/<int:adotante_id>/adocoes/<int:adocao_id>")
def remover_adocao(adotante_id, adocao_id):
    adotante = regras.buscar(adotante_id)
    if not adotante:
        return nao_encontrado()
    regras.remover_adocao(adotante, adocao_id)
    return "", 204


# ---- Teste de falha: faz o registro de adoção falhar de propósito ----

@rotas.put("/simulacao/falha")
def simular_falha():
    return jsonify(regras.ligar_falha(request.get_json(silent=True) or {}))
