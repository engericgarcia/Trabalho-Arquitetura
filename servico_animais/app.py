import logging

from flask import Flask, jsonify, request

from erros import RegraDeNegocioError, ServicoIndisponivelError
from models import carregar_exemplos, db
from rotas import rotas

NOME = "ANIMAIS"
PORTA = 5002

logging.getLogger("werkzeug").setLevel(logging.ERROR)  # esconde o log padrão do Flask
logging.getLogger("httpx").setLevel(logging.WARNING)  # esconde o log da biblioteca da IA


def criar_app():
    app = Flask(__name__)
    app.json.ensure_ascii = False
    app.json.sort_keys = False

    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///animais.db"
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

    return app


if __name__ == "__main__":
    print(f"[{NOME}] iniciando na porta {PORTA}...", flush=True)
    criar_app().run(port=PORTA, debug=True)
