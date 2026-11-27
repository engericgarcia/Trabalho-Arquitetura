from datetime import datetime

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


def _data(valor):
    return valor.isoformat(timespec="seconds") if valor else None


class Adocao(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    # Repare: são só números. Animal, adotante e abrigo ficam em OUTROS
    # microsserviços, com OUTROS bancos de dados (sem ForeignKey).
    animal_id = db.Column(db.Integer, nullable=False, index=True)
    adotante_id = db.Column(db.Integer, nullable=False, index=True)
    abrigo_id = db.Column(db.Integer, nullable=False)

    status = db.Column(db.String(10), nullable=False, default="pendente")  # pendente, concluida, cancelada
    compatibilidade = db.Column(db.Integer, nullable=False)  # pontuação de 0 a 100
    observacao = db.Column(db.String(200))
    data = db.Column(db.DateTime, nullable=False, default=datetime.now)
    cancelada_em = db.Column(db.DateTime)
    motivo_cancelamento = db.Column(db.String(200))

    def para_dict(self):
        return {
            "id": self.id,
            "animal_id": self.animal_id,
            "adotante_id": self.adotante_id,
            "abrigo_id": self.abrigo_id,
            "status": self.status,
            "compatibilidade": self.compatibilidade,
            "observacao": self.observacao,
            "data": _data(self.data),
            "cancelada_em": _data(self.cancelada_em),
            "motivo_cancelamento": self.motivo_cancelamento,
        }


class Evento(db.Model):
    """Fila de saída (outbox): eventos que ainda serão entregues ao serviço de ABRIGOS."""

    id = db.Column(db.Integer, primary_key=True)
    evento_id = db.Column(db.String(40), nullable=False, unique=True)
    tipo = db.Column(db.String(30), nullable=False)  # adocao.concluida ou adocao.cancelada
    abrigo_id = db.Column(db.Integer, nullable=False)
    adocao_id = db.Column(db.Integer, nullable=False)
    animal_id = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(10), nullable=False, default="pendente")  # pendente, entregue, falhou
    tentativas = db.Column(db.Integer, nullable=False, default=0)
    ultimo_erro = db.Column(db.String(300))
    criado_em = db.Column(db.DateTime, nullable=False, default=datetime.now)
    entregue_em = db.Column(db.DateTime)

    def para_envio(self):
        return {
            "evento_id": self.evento_id,
            "tipo": self.tipo,
            "abrigo_id": self.abrigo_id,
            "adocao_id": self.adocao_id,
            "animal_id": self.animal_id,
        }

    def para_dict(self):
        return {
            "id": self.id,
            **self.para_envio(),
            "status": self.status,
            "tentativas": self.tentativas,
            "ultimo_erro": self.ultimo_erro,
            "criado_em": _data(self.criado_em),
            "entregue_em": _data(self.entregue_em),
        }


def carregar_exemplos():
    """Cadastro de exemplo para a demonstração (no Render o disco é apagado a cada reinício)."""
    if Adocao.query.first():
        return
    # Ana (adotante 1) adotou o Bob (animal 5) do Abrigo Patinhas Felizes (abrigo 1)
    db.session.add(Adocao(id=1, animal_id=5, adotante_id=1, abrigo_id=1, status="concluida",
                          compatibilidade=90, observacao="Adoção de exemplo"))
    db.session.commit()
    print("[ADOCOES] banco vazio: cadastrei 1 adoção de exemplo", flush=True)
