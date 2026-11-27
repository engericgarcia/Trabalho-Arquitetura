from datetime import datetime

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class Adotante(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), nullable=False, unique=True)
    telefone = db.Column(db.String(20))
    cidade = db.Column(db.String(80))
    tipo_moradia = db.Column(db.String(12), nullable=False)  # casa ou apartamento
    tem_quintal = db.Column(db.Boolean, nullable=False, default=False)
    outros_pets = db.Column(db.Boolean, nullable=False, default=False)
    ativo = db.Column(db.Boolean, nullable=False, default=True)

    def total_adocoes(self):
        return AdocaoRegistrada.query.filter_by(adotante_id=self.id).count()

    def para_dict(self):
        return {
            "id": self.id,
            "nome": self.nome,
            "email": self.email,
            "telefone": self.telefone,
            "cidade": self.cidade,
            "tipo_moradia": self.tipo_moradia,
            "tem_quintal": self.tem_quintal,
            "outros_pets": self.outros_pets,
            "ativo": self.ativo,
            "adocoes_realizadas": self.total_adocoes(),
        }


class AdocaoRegistrada(db.Model):
    """Histórico de adoções do adotante, preenchido a pedido do serviço de ADOÇÕES."""

    id = db.Column(db.Integer, primary_key=True)
    adotante_id = db.Column(db.Integer, nullable=False, index=True)
    # adocao_id e animal_id são só números: esses dados ficam em OUTROS serviços.
    adocao_id = db.Column(db.Integer, nullable=False, unique=True)
    animal_id = db.Column(db.Integer, nullable=False)
    data = db.Column(db.DateTime, nullable=False, default=datetime.now)

    def para_dict(self):
        return {
            "id": self.id,
            "adotante_id": self.adotante_id,
            "adocao_id": self.adocao_id,
            "animal_id": self.animal_id,
            "data": self.data.isoformat(timespec="seconds"),
        }


def carregar_exemplos():
    """Cadastro de exemplo para a demonstração (no Render o disco é apagado a cada reinício)."""
    if Adotante.query.first():
        return
    db.session.add_all([
        Adotante(id=1, nome="Ana Souza", email="ana.souza@example.com", telefone="(48) 99999-0001",
                 cidade="Criciúma", tipo_moradia="casa", tem_quintal=True, outros_pets=True),
        Adotante(id=2, nome="Bruno Lima", email="bruno.lima@example.com", telefone="(48) 99999-0002",
                 cidade="Içara", tipo_moradia="apartamento", tem_quintal=False, outros_pets=False),
        Adotante(id=3, nome="Carla Mendes", email="carla.mendes@example.com", telefone="(48) 99999-0003",
                 cidade="Criciúma", tipo_moradia="casa", tem_quintal=True, outros_pets=False, ativo=False),
        # Ana já adotou o Bob (animal 5) na adoção 1
        AdocaoRegistrada(adotante_id=1, adocao_id=1, animal_id=5),
    ])
    db.session.commit()
    print("[ADOTANTES] banco vazio: cadastrei 3 adotantes de exemplo", flush=True)
