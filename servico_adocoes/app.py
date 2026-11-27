import logging
import os

from flask import Flask, jsonify, request

import fila
from erros import RegraDeNegocioError, ServicoIndisponivelError
from models import carregar_exemplos, db
from rotas import rotas

NOME = "ADOCOES"
PORTA = 5004

logging.getLogger("werkzeug").setLevel(logging.ERROR)  # esconde o log padrão do Flask


def criar_app(iniciar_fila=True):
    app = Flask(__name__)
    app.json.ensure_ascii = False
    app.json.sort_keys = False

    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///adocoes.db"
    db.init_app(app)
    with app.app_context():
        db.create_all()
        carregar_exemplos()

    app.register_blueprint(rotas)

    @app.get("/api/health")
    def health():
        return jsonify(status="no ar", servico=NOME)

    @app.after_request
    def mostrar_no_terminal(resposta):
        print(f"[{NOME}] recebi {request.method} {request.path} "
              f"-> respondi {resposta.status_code}", flush=True)
        return resposta

    @app.errorhandler(RegraDeNegocioError)
    def erro_de_regra(erro):
        print(f"[{NOME}] regra violada: {erro}", flush=True)
        return jsonify(erro=str(erro)), 400

    @app.errorhandler(ServicoIndisponivelError)
    def servico_indisponivel(erro):
        print(f"[{NOME}] outro serviço não atendeu: {erro}", flush=True)
        return jsonify(erro=str(erro)), 503

    if iniciar_fila:
        fila.iniciar(app)

    return app


if __name__ == "__main__":
    print(f"[{NOME}] iniciando na porta {PORTA}...", flush=True)
    # O modo debug inicia o programa duas vezes; a fila só deve rodar no processo
    # que atende os pedidos (o Flask marca esse processo com WERKZEUG_RUN_MAIN).
    criar_app(iniciar_fila=os.environ.get("WERKZEUG_RUN_MAIN") == "true").run(port=PORTA, debug=True)
