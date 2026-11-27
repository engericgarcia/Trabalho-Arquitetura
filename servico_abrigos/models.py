from datetime import datetime

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class Abrigo(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(120), nullable=False)
    cidade = db.Column(db.String(80), nullable=False)
    telefone = db.Column(db.String(20))
    capacidade = db.Column(db.Integer, nullable=False, default=20)  # quantos animais cabem
    ativo = db.Column(db.Boolean, nullable=False, default=True)
    # Atualizado pelos eventos que chegam (de forma assíncrona) do serviço de ADOÇÕES
    total_adocoes = db.Column(db.Integer, nullable=False, default=0)

    def para_dict(self):
        return {
            "id": self.id,
            "nome": self.nome,
            "cidade": self.cidade,
            "telefone": self.telefone,
            "capacidade": self.capacidade,
            "ativo": self.ativo,
            "total_adocoes": self.total_adocoes,
        }


class EventoRecebido(db.Model):
    """Eventos da fila já aplicados. Serve para não contar a mesma adoção duas vezes."""

    id = db.Column(db.Integer, primary_key=True)
    evento_id = db.Column(db.String(40), nullable=False, unique=True)
    tipo = db.Column(db.String(30), nullable=False)  # adocao.concluida ou adocao.cancelada
    abrigo_id = db.Column(db.Integer, nullable=False)
    adocao_id = db.Column(db.Integer)  # só o número: a adoção fica em OUTRO serviço
    recebido_em = db.Column(db.DateTime, nullable=False, default=datetime.now)

    def para_dict(self):
        return {
            "id": self.id,
            "evento_id": self.evento_id,
            "tipo": self.tipo,
            "abrigo_id": self.abrigo_id,
            "adocao_id": self.adocao_id,
            "recebido_em": self.recebido_em.isoformat(timespec="seconds"),
        }


def carregar_exemplos():
    """Cadastro de exemplo para a demonstração (no Render o disco é apagado a cada reinício)."""
    if Abrigo.query.first():
        return
    db.session.add_all([
        Abrigo(id=1, nome="Abrigo Patinhas Felizes", cidade="Criciúma", telefone="(48) 3433-1000",
               capacidade=30, total_adocoes=1),
        Abrigo(id=2, nome="ONG Focinho Amigo", cidade="Içara", telefone="(48) 3432-2000", capacidade=15),
        Abrigo(id=3, nome="Lar Temporário Esperança", cidade="Araranguá", telefone="(48) 3522-3000",
               capacidade=5, ativo=False),
        Abrigo(id=4, nome="Cantinho dos Bichos", cidade="Tubarão", telefone="(48) 3622-4000", capacidade=2),
    ])
    db.session.commit()
    print("[ABRIGOS] banco vazio: cadastrei 4 abrigos de exemplo", flush=True)
