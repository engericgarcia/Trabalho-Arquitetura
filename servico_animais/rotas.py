from flask import Blueprint, jsonify, request

import regras

rotas = Blueprint("animais", __name__, url_prefix="/api")


def nao_encontrado():
    return jsonify(erro="Animal não encontrado."), 404


@rotas.post("/animais")
def criar():
    animal = regras.criar(request.get_json(silent=True) or {})
    return jsonify(animal.para_dict()), 201


@rotas.get("/animais")
def listar():
    return jsonify([a.para_dict() for a in regras.listar(request.args)])


@rotas.get("/animais/<int:animal_id>")
def buscar(animal_id):
    animal = regras.buscar(animal_id)
    return jsonify(regras.detalhar(animal)) if animal else nao_encontrado()


@rotas.put("/animais/<int:animal_id>")
def editar(animal_id):
    animal = regras.buscar(animal_id)
    if not animal:
        return nao_encontrado()
    return jsonify(regras.editar(animal, request.get_json(silent=True) or {}).para_dict())


@rotas.delete("/animais/<int:animal_id>")
def remover(animal_id):
    animal = regras.buscar(animal_id)
    if not animal:
        return nao_encontrado()
    regras.remover(animal)
    return "", 204


# ---- Integração com IA ----

@rotas.get("/animais/<int:animal_id>/anuncio")
def anuncio(animal_id):
    animal = regras.buscar(animal_id)
    return jsonify(regras.gerar_anuncio(animal)) if animal else nao_encontrado()


# ---- Rotas que o serviço de ADOÇÕES vai chamar ----

@rotas.get("/animais/<int:animal_id>/disponibilidade")
def disponibilidade(animal_id):
    animal = regras.buscar(animal_id)
    return jsonify(regras.disponibilidade(animal)) if animal else nao_encontrado()


@rotas.patch("/animais/<int:animal_id>/status")
def alterar_status(animal_id):
    animal = regras.buscar(animal_id)
    if not animal:
        return nao_encontrado()
    dados = request.get_json(silent=True) or {}
    return jsonify(regras.alterar_status(animal, dados.get("status")).para_dict())
