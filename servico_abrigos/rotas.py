from flask import Blueprint, jsonify, request

import regras

rotas = Blueprint("abrigos", __name__, url_prefix="/api")


def nao_encontrado():
    return jsonify(erro="Abrigo não encontrado."), 404


@rotas.post("/abrigos")
def criar():
    abrigo = regras.criar(request.get_json(silent=True) or {})
    return jsonify(abrigo.para_dict()), 201


@rotas.get("/abrigos")
def listar():
    apenas_ativos = request.args.get("ativos", "").lower() in ("1", "true", "sim")
    return jsonify([a.para_dict() for a in regras.listar(apenas_ativos)])


@rotas.get("/abrigos/<int:abrigo_id>")
def buscar(abrigo_id):
    abrigo = regras.buscar(abrigo_id)
    return jsonify(abrigo.para_dict()) if abrigo else nao_encontrado()


@rotas.put("/abrigos/<int:abrigo_id>")
def editar(abrigo_id):
    abrigo = regras.buscar(abrigo_id)
    if not abrigo:
        return nao_encontrado()
    return jsonify(regras.editar(abrigo, request.get_json(silent=True) or {}).para_dict())


@rotas.patch("/abrigos/<int:abrigo_id>/inativar")
def inativar(abrigo_id):
    abrigo = regras.buscar(abrigo_id)
    if not abrigo:
        return nao_encontrado()
    regras.inativar(abrigo)
    return "", 204


# ---- Integração: o abrigo com os seus animais (busca no serviço de ANIMAIS) ----

@rotas.get("/abrigos/<int:abrigo_id>/animais")
def animais_do_abrigo(abrigo_id):
    abrigo = regras.buscar(abrigo_id)
    return jsonify(regras.animais_do_abrigo(abrigo)) if abrigo else nao_encontrado()


# ---- Rotas que a FILA do serviço de ADOÇÕES chama (comunicação assíncrona) ----

@rotas.post("/eventos")
def receber_evento():
    abrigo = regras.registrar_evento(request.get_json(silent=True) or {})
    if abrigo is None:
        return jsonify(mensagem="Evento já tinha sido aplicado; nada mudou.")
    return jsonify(mensagem="Evento aplicado.", abrigo=abrigo.para_dict()), 201


@rotas.get("/eventos")
def listar_eventos():
    return jsonify([e.para_dict() for e in regras.listar_eventos()])
