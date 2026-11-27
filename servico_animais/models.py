from datetime import datetime

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class Animal(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(80), nullable=False)
    especie = db.Column(db.String(10), nullable=False)  # cachorro, gato ou outro
    raca = db.Column(db.String(60), nullable=False, default="SRD")
    sexo = db.Column(db.String(1), nullable=False)  # M ou F
    idade_meses = db.Column(db.Integer, nullable=False)
    porte = db.Column(db.String(1), nullable=False)  # P, M ou G
    castrado = db.Column(db.Boolean, nullable=False, default=False)
    vacinado = db.Column(db.Boolean, nullable=False, default=False)
    descricao = db.Column(db.String(300))
    status = db.Column(db.String(12), nullable=False, default="disponivel")  # disponivel, reservado, adotado

    # Repare: abrigo_id é só um número. Não existe ForeignKey, porque a tabela de
    # abrigos fica em OUTRO microsserviço, com OUTRO banco de dados.
    abrigo_id = db.Column(db.Integer, nullable=False, index=True)

    cadastrado_em = db.Column(db.DateTime, nullable=False, default=datetime.now)

    def para_dict(self):
        return {
            "id": self.id,
            "nome": self.nome,
            "especie": self.especie,
            "raca": self.raca,
            "sexo": self.sexo,
            "idade_meses": self.idade_meses,
            "porte": self.porte,
            "castrado": self.castrado,
            "vacinado": self.vacinado,
            "descricao": self.descricao,
            "status": self.status,
            "abrigo_id": self.abrigo_id,
            "cadastrado_em": self.cadastrado_em.isoformat(timespec="seconds"),
        }


def carregar_exemplos():
    """Cadastro de exemplo para a demonstração (no Render o disco é apagado a cada reinício)."""
    if Animal.query.first():
        return
    db.session.add_all([
        Animal(id=1, nome="Thor", especie="cachorro", raca="SRD", sexo="M", idade_meses=36, porte="G",
               castrado=True, vacinado=True, abrigo_id=1,
               descricao="Brincalhão e protetor, adora correr e buscar a bolinha."),
        Animal(id=2, nome="Mel", especie="gato", raca="SRD", sexo="F", idade_meses=12, porte="P",
               castrado=True, vacinado=True, abrigo_id=1,
               descricao="Carinhosa, curiosa e muito tranquila com pessoas."),
        Animal(id=3, nome="Paçoca", especie="cachorro", raca="SRD", sexo="F", idade_meses=24, porte="M",
               castrado=True, vacinado=True, abrigo_id=2,
               descricao="Dócil, se dá bem com crianças e com outros cães."),
        Animal(id=4, nome="Luna", especie="gato", raca="Siamês", sexo="F", idade_meses=60, porte="P",
               castrado=True, vacinado=False, abrigo_id=2,
               descricao="Calma, gosta de colo e de lugares altos."),
        Animal(id=5, nome="Bob", especie="cachorro", raca="Labrador", sexo="M", idade_meses=84, porte="G",
               castrado=True, vacinado=True, abrigo_id=1, status="adotado",
               descricao="Já encontrou uma família (adoção 1)."),
        Animal(id=6, nome="Pipoca", especie="outro", raca="Coelho mini lop", sexo="M", idade_meses=10,
               porte="P", castrado=False, vacinado=False, abrigo_id=4,
               descricao="Coelho manso, come feno e verduras."),
        Animal(id=7, nome="Fumaça", especie="gato", raca="SRD", sexo="M", idade_meses=30, porte="M",
               castrado=True, vacinado=True, abrigo_id=4,
               descricao="Independente, mas adora um carinho no fim do dia."),
    ])
    db.session.commit()
    print("[ANIMAIS] banco vazio: cadastrei 7 animais de exemplo", flush=True)
