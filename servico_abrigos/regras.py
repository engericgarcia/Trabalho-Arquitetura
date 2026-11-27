import animais_helper
from erros import RegraDeNegocioError
from models import Abrigo, EventoRecebido, db

TIPOS_DE_EVENTO = ("adocao.concluida", "adocao.cancelada")


def _texto(dados, campo):
    return (dados.get(campo) or "").strip()


def _capacidade(valor):
    if not isinstance(valor, int) or isinstance(valor, bool) or valor <= 0:
        raise RegraDeNegocioError("A capacidade deve ser um número inteiro maior que zero.")
    return valor


def criar(dados):
    nome = _texto(dados, "nome")
    cidade = _texto(dados, "cidade")
    if not nome or not cidade:
        raise RegraDeNegocioError("Nome e cidade são obrigatórios.")

    abrigo = Abrigo(nome=nome, cidade=cidade, telefone=_texto(dados, "telefone") or None,
                    capacidade=_capacidade(dados.get("capacidade", 20)), ativo=True)
    db.session.add(abrigo)
    db.session.commit()
    print(f"[ABRIGOS] abrigo {abrigo.id} cadastrado: {abrigo.nome}", flush=True)
    return abrigo


def buscar(abrigo_id):
    return db.session.get(Abrigo, abrigo_id)


def listar(apenas_ativos=False):
    consulta = Abrigo.query
    if apenas_ativos:
        consulta = consulta.filter_by(ativo=True)
    return consulta.order_by(Abrigo.id).all()


def editar(abrigo, dados):
    for campo in ("nome", "cidade"):
        if campo in dados:
            valor = _texto(dados, campo)
            if not valor:
                raise RegraDeNegocioError(f"O campo '{campo}' não pode ficar vazio.")
            setattr(abrigo, campo, valor)
    if "telefone" in dados:
        abrigo.telefone = _texto(dados, "telefone") or None
    if "capacidade" in dados:
        abrigo.capacidade = _capacidade(dados["capacidade"])
    db.session.commit()
    return abrigo


def inativar(abrigo):
    abrigo.ativo = False
    db.session.commit()


def animais_do_abrigo(abrigo):
    """Integração (GET): os animais ficam no serviço de ANIMAIS, então perguntamos a ele."""
    print(f"[ABRIGOS] pergunto ao ANIMAIS quais animais estão no abrigo {abrigo.id}", flush=True)
    animais = animais_helper.listar_por_abrigo(abrigo.id)
    return {
        "abrigo": abrigo.para_dict(),
        "total_animais": len(animais),
        "disponiveis": sum(1 for animal in animais if animal.get("status") == "disponivel"),
        "animais": animais,
    }


def registrar_evento(dados):
    """Aplica um evento vindo da fila do serviço de ADOÇÕES (comunicação assíncrona).

    Devolve None quando o evento já tinha sido aplicado (a fila pode reenviar).
    """
    evento_id = _texto(dados, "evento_id")
    tipo = dados.get("tipo")
    abrigo_id = dados.get("abrigo_id")
    if not evento_id or not isinstance(abrigo_id, int):
        raise RegraDeNegocioError("O evento precisa de evento_id e abrigo_id.")
    if tipo not in TIPOS_DE_EVENTO:
        raise RegraDeNegocioError(f"Tipo de evento desconhecido: {tipo}.")

    if EventoRecebido.query.filter_by(evento_id=evento_id).first():
        print(f"[ABRIGOS] evento {evento_id[:8]} repetido: já foi aplicado, ignoro", flush=True)
        return None

    abrigo = buscar(abrigo_id)
    if not abrigo:
        raise RegraDeNegocioError(f"O abrigo {abrigo_id} não existe.")

    if tipo == "adocao.concluida":
        abrigo.total_adocoes += 1
    else:
        abrigo.total_adocoes = max(0, abrigo.total_adocoes - 1)
    db.session.add(EventoRecebido(evento_id=evento_id, tipo=tipo, abrigo_id=abrigo_id,
                                  adocao_id=dados.get("adocao_id")))
    db.session.commit()
    print(f"[ABRIGOS] evento '{tipo}' chegou pela fila: o abrigo {abrigo_id} "
          f"agora tem {abrigo.total_adocoes} adoção(ões)", flush=True)
    return abrigo


def listar_eventos():
    return EventoRecebido.query.order_by(EventoRecebido.id.desc()).all()
