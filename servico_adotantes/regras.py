from erros import RegraDeNegocioError, ServicoIndisponivelError
from models import AdocaoRegistrada, Adotante, db

LIMITE_DE_ADOCOES = 3  # cada pessoa pode ter no máximo 3 adoções
MORADIAS = ("casa", "apartamento")

# Liga/desliga uma falha de propósito, para demonstrar a compensação no serviço de ADOÇÕES
FALHA_SIMULADA = {"ativa": False}


def _texto(dados, campo):
    return str(dados.get(campo) or "").strip()


def _booleano(dados, campo):
    valor = dados.get(campo, False)
    if not isinstance(valor, bool):
        raise RegraDeNegocioError(f"O campo '{campo}' deve ser true ou false.")
    return valor


def _moradia(dados):
    moradia = _texto(dados, "tipo_moradia").lower()
    if moradia not in MORADIAS:
        raise RegraDeNegocioError("O tipo_moradia deve ser 'casa' ou 'apartamento'.")
    return moradia


def criar(dados):
    nome = _texto(dados, "nome")
    email = _texto(dados, "email").lower()
    if not nome or not email:
        raise RegraDeNegocioError("Nome e e-mail são obrigatórios.")
    if "@" not in email:
        raise RegraDeNegocioError("E-mail inválido.")
    if Adotante.query.filter_by(email=email).first():
        raise RegraDeNegocioError("Já existe um adotante com esse e-mail.")

    adotante = Adotante(nome=nome, email=email, telefone=_texto(dados, "telefone") or None,
                        cidade=_texto(dados, "cidade") or None, tipo_moradia=_moradia(dados),
                        tem_quintal=_booleano(dados, "tem_quintal"),
                        outros_pets=_booleano(dados, "outros_pets"), ativo=True)
    db.session.add(adotante)
    db.session.commit()
    print(f"[ADOTANTES] adotante {adotante.id} cadastrado: {adotante.nome}", flush=True)
    return adotante


def buscar(adotante_id):
    return db.session.get(Adotante, adotante_id)


def listar():
    return Adotante.query.order_by(Adotante.id).all()


def editar(adotante, dados):
    if "nome" in dados:
        nome = _texto(dados, "nome")
        if not nome:
            raise RegraDeNegocioError("O nome é obrigatório.")
        adotante.nome = nome
    for campo in ("telefone", "cidade"):
        if campo in dados:
            setattr(adotante, campo, _texto(dados, campo) or None)
    if "tipo_moradia" in dados:
        adotante.tipo_moradia = _moradia(dados)
    for campo in ("tem_quintal", "outros_pets"):
        if campo in dados:
            setattr(adotante, campo, _booleano(dados, campo))
    db.session.commit()
    return adotante


def inativar(adotante):
    adotante.ativo = False
    db.session.commit()


def situacao(adotante):
    """Resposta para o serviço de ADOÇÕES: a pessoa pode adotar? E onde ela mora?"""
    total = adotante.total_adocoes()
    if not adotante.ativo:
        apto, motivo = False, "o cadastro está inativo"
    elif total >= LIMITE_DE_ADOCOES:
        apto, motivo = False, f"já atingiu o limite de {LIMITE_DE_ADOCOES} adoções"
    else:
        apto, motivo = True, None
    return {
        "id": adotante.id,
        "nome": adotante.nome,
        "apto": apto,
        "motivo": motivo,
        "tipo_moradia": adotante.tipo_moradia,
        "tem_quintal": adotante.tem_quintal,
        "outros_pets": adotante.outros_pets,
        "adocoes_realizadas": total,
    }


def registrar_adocao(adotante, dados):
    """Alteração disparada pelo serviço de ADOÇÕES: grava a adoção no histórico da pessoa."""
    if FALHA_SIMULADA["ativa"]:
        print("[ADOTANTES] FALHA SIMULADA ligada: recuso o pedido com erro 503", flush=True)
        raise ServicoIndisponivelError("Falha simulada no serviço de Adotantes (modo de teste ligado).")

    adocao_id, animal_id = dados.get("adocao_id"), dados.get("animal_id")
    for nome, valor in (("adocao_id", adocao_id), ("animal_id", animal_id)):
        if not isinstance(valor, int) or isinstance(valor, bool):
            raise RegraDeNegocioError(f"O {nome} deve ser um número inteiro.")

    ja_registrada = AdocaoRegistrada.query.filter_by(adocao_id=adocao_id).first()
    if ja_registrada:
        # Pedido repetido (por exemplo, numa nova tentativa): não conta duas vezes
        print(f"[ADOTANTES] adoção {adocao_id} já estava no histórico: nada muda", flush=True)
        return ja_registrada

    estado = situacao(adotante)
    if not estado["apto"]:
        raise RegraDeNegocioError(f"{adotante.nome} não pode adotar: {estado['motivo']}.")

    registro = AdocaoRegistrada(adotante_id=adotante.id, adocao_id=adocao_id, animal_id=animal_id)
    db.session.add(registro)
    db.session.commit()
    print(f"[ADOTANTES] adoção {adocao_id} registrada no histórico de {adotante.nome} "
          f"(total: {adotante.total_adocoes()})", flush=True)
    return registro


def remover_adocao(adotante, adocao_id):
    """Usado no cancelamento e na compensação do serviço de ADOÇÕES."""
    registro = AdocaoRegistrada.query.filter_by(adotante_id=adotante.id, adocao_id=adocao_id).first()
    if not registro:
        print(f"[ADOTANTES] adoção {adocao_id} não estava no histórico: nada muda", flush=True)
        return
    db.session.delete(registro)
    db.session.commit()
    print(f"[ADOTANTES] adoção {adocao_id} retirada do histórico de {adotante.nome}", flush=True)


def historico(adotante):
    return AdocaoRegistrada.query.filter_by(adotante_id=adotante.id).order_by(AdocaoRegistrada.id).all()


def ligar_falha(dados):
    ativa = dados.get("ativa")
    if not isinstance(ativa, bool):
        raise RegraDeNegocioError("Envie {\"ativa\": true} ou {\"ativa\": false}.")
    FALHA_SIMULADA["ativa"] = ativa
    print(f"[ADOTANTES] falha simulada {'LIGADA' if ativa else 'desligada'}", flush=True)
    return FALHA_SIMULADA
