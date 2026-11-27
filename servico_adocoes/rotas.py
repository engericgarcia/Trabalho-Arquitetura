from flask import Blueprint, jsonify, request

import fila
import regras

rotas = Blueprint("adocoes", __name__, url_prefix="/api")


def nao_encontrada():
    return jsonify(erro="Adoção não encontrada."), 404


@rotas.post("/adocoes")
def registrar():
    adocao, motivos = regras.registrar(request.get_json(silent=True) or {})
    return jsonify(mensagem="Adoção concluída!", adocao=adocao.para_dict(),
                   motivos_compatibilidade=motivos), 201


@rotas.get("/adocoes")
def listar():
    return jsonify([a.para_dict() for a in regras.listar(request.args)])


@rotas.get("/adocoes/<int:adocao_id>")
def buscar(adocao_id):
    adocao = regras.buscar(adocao_id)
    return jsonify(regras.detalhar(adocao)) if adocao else nao_encontrada()


@rotas.patch("/adocoes/<int:adocao_id>/cancelar")
def cancelar(adocao_id):
    adocao = regras.buscar(adocao_id)
    if not adocao:
        return nao_encontrada()
    adocao = regras.cancelar(adocao, request.get_json(silent=True) or {})
    return jsonify(mensagem="Adoção cancelada.", adocao=adocao.para_dict())


@rotas.post("/adocoes/compatibilidade")
def compatibilidade():
    return jsonify(regras.simular(request.get_json(silent=True) or {}))


# ---- Fila de eventos (comunicação assíncrona com o ABRIGOS) ----

@rotas.get("/eventos")
def listar_eventos():
    return jsonify([e.para_dict() for e in fila.listar()])


@rotas.post("/eventos/processar")
def processar_eventos():
    """Entrega agora os eventos pendentes, sem esperar o próximo ciclo da fila."""
    return jsonify(fila.processar_pendentes())
