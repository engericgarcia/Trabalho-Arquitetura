from datetime import datetime

import adotantes_helper
import animais_helper
import fila
from erros import RegraDeNegocioError, ServicoIndisponivelError
from models import Adocao, db

COMPATIBILIDADE_MINIMA = 40  # abaixo disso a adoção não é recomendada


def _ids(dados):
    animal_id, adotante_id = dados.get("animal_id"), dados.get("adotante_id")
    for nome, valor in (("animal_id", animal_id), ("adotante_id", adotante_id)):
        if not isinstance(valor, int) or isinstance(valor, bool):
            raise RegraDeNegocioError(f"O {nome} deve ser um número inteiro.")
    return animal_id, adotante_id


def _com_aviso(erro, aviso):
    """Mantém o tipo do erro (400 ou 503) e avisa o cliente que houve compensação."""
    if isinstance(erro, (RegraDeNegocioError, ServicoIndisponivelError)):
        return type(erro)(f"{erro} {aviso}")
    return erro


def calcular_compatibilidade(animal, adotante):
    """Pontuação de 0 a 100 usando dados dos DOIS serviços (animal + moradia do adotante)."""
    pontos, motivos = 50, ["50 pontos de partida"]
    porte, moradia, quintal = animal["porte"], adotante["tipo_moradia"], adotante["tem_quintal"]

    if porte == "P":
        pontos += 20
        motivos.append("+20 porte pequeno se adapta a qualquer moradia")
    elif porte == "M" and moradia == "casa":
        pontos += 15
        motivos.append("+15 porte médio em casa")
    elif porte == "M":
        motivos.append("+0 porte médio em apartamento (precisa de passeios diários)")
    elif moradia == "casa" and quintal:
        pontos += 20
        motivos.append("+20 porte grande em casa com quintal")
    elif moradia == "casa":
        motivos.append("+0 porte grande em casa sem quintal")
    else:
        pontos -= 30
        motivos.append("-30 porte grande em apartamento")

    if animal["especie"] == "cachorro" and quintal:
        pontos += 10
        motivos.append("+10 cachorro com quintal para gastar energia")
    if animal["especie"] == "gato" and moradia == "apartamento":
        pontos += 10
        motivos.append("+10 gatos se adaptam bem a apartamento")
    if adotante["outros_pets"]:
        pontos += 5
        motivos.append("+5 adotante já tem experiência com pets")
    if animal["castrado"]:
        pontos += 5
        motivos.append("+5 animal já castrado")

    return max(0, min(100, pontos)), motivos


def _buscar_adotante_apto(adotante_id):
    adotante = adotantes_helper.situacao(adotante_id)
    if adotante is None:
        raise RegraDeNegocioError("O adotante não existe.")
    if not adotante["apto"]:
        raise RegraDeNegocioError(f"{adotante['nome']} não pode adotar agora: {adotante['motivo']}.")
    return adotante


def _buscar_animal_disponivel(animal_id):
    animal = animais_helper.disponibilidade(animal_id)
    if animal is None:
        raise RegraDeNegocioError("O animal não existe.")
    if not animal["disponivel"]:
        raise RegraDeNegocioError(f"{animal['nome']} não está disponível para adoção (status: {animal['status']}).")
    return animal


def _devolver_animal(animal_id, status="disponivel"):
    """Compensação: desfaz a mudança de status feita no serviço de ANIMAIS."""
    try:
        animais_helper.alterar_status(animal_id, status)
    except Exception as erro:
        print(f"[ADOCOES] ATENÇÃO: não consegui voltar o animal {animal_id} para '{status}' ({erro}). "
              f"Corrigir manualmente.", flush=True)


def registrar(dados):
    animal_id, adotante_id = _ids(dados)
    observacao = str(dados.get("observacao") or "").strip()[:200] or None

    print(f"[ADOCOES] passo 1: pergunto ao ADOTANTES se o adotante {adotante_id} está apto", flush=True)
    adotante = _buscar_adotante_apto(adotante_id)

    print(f"[ADOCOES] passo 2: pergunto ao ANIMAIS se o animal {animal_id} está disponível", flush=True)
    animal = _buscar_animal_disponivel(animal_id)

    print("[ADOCOES] passo 3: calculo a compatibilidade entre o animal e a moradia do adotante", flush=True)
    pontos, motivos = calcular_compatibilidade(animal, adotante)
    print(f"[ADOCOES] compatibilidade: {pontos}/100 (mínimo {COMPATIBILIDADE_MINIMA})", flush=True)
    if pontos < COMPATIBILIDADE_MINIMA:
        raise RegraDeNegocioError(
            f"Adoção não recomendada: compatibilidade {pontos}/100 (mínimo {COMPATIBILIDADE_MINIMA}). "
            f"Motivos: {'; '.join(motivos)}.")

    print("[ADOCOES] passo 4: gravo a adoção no MEU banco (adocoes.db) como 'pendente'", flush=True)
    adocao = Adocao(animal_id=animal_id, adotante_id=adotante_id, abrigo_id=animal["abrigo_id"],
                    status="pendente", compatibilidade=pontos, observacao=observacao)
    db.session.add(adocao)
    db.session.commit()

    print("[ADOCOES] passo 5: peço ao ANIMAIS para marcar o animal como 'adotado'", flush=True)
    try:
        animais_helper.alterar_status(animal_id, "adotado")
    except Exception as erro:
        # Cada serviço tem seu banco: não existe "desfazer tudo" automático.
        print("[ADOCOES] deu errado: apago a adoção gravada (compensação)", flush=True)
        if isinstance(erro, ServicoIndisponivelError):
            _devolver_animal(animal_id)  # num timeout o ANIMAIS pode ter mudado o status mesmo assim
        db.session.delete(adocao)
        db.session.commit()
        raise _com_aviso(erro, "A adoção foi desfeita (compensação).")

    print("[ADOCOES] passo 6: peço ao ADOTANTES para registrar a adoção no histórico", flush=True)
    try:
        adotantes_helper.registrar_adocao(adotante_id, adocao.id, animal_id)
    except Exception as erro:
        print("[ADOCOES] deu errado: devolvo o animal para 'disponivel' e apago a adoção (compensação)",
              flush=True)
        _devolver_animal(animal_id)
        db.session.delete(adocao)
        db.session.commit()
        raise _com_aviso(erro, "O animal voltou a ficar disponível e a adoção foi desfeita (compensação).")

    print("[ADOCOES] passo 7: confirmo a adoção e aviso o ABRIGOS pela fila (assíncrono)", flush=True)
    adocao.status = "concluida"
    fila.enfileirar("adocao.concluida", adocao)
    db.session.commit()

    print(f"[ADOCOES] pronto: adoção {adocao.id} concluída ({animal['nome']} -> {adotante['nome']})",
          flush=True)
    return adocao, motivos


def simular(dados):
    """Só calcula a compatibilidade, sem gravar nada (usa as duas buscas)."""
    animal_id, adotante_id = _ids(dados)
    adotante = adotantes_helper.situacao(adotante_id)
    animal = animais_helper.disponibilidade(animal_id)
    if adotante is None or animal is None:
        raise RegraDeNegocioError("O animal ou o adotante não existe.")
    pontos, motivos = calcular_compatibilidade(animal, adotante)
    return {
        "animal": animal["nome"],
        "adotante": adotante["nome"],
        "compatibilidade": pontos,
        "minimo": COMPATIBILIDADE_MINIMA,
        "recomendada": pontos >= COMPATIBILIDADE_MINIMA,
        "animal_disponivel": animal["disponivel"],
        "adotante_apto": adotante["apto"],
        "motivos": motivos,
    }


def buscar(adocao_id):
    return db.session.get(Adocao, adocao_id)


def listar(filtros):
    consulta = Adocao.query
    for campo in ("animal_id", "adotante_id", "abrigo_id"):
        if filtros.get(campo, "").isdigit():
            consulta = consulta.filter_by(**{campo: int(filtros[campo])})
    if filtros.get("status"):
        consulta = consulta.filter_by(status=filtros["status"].lower())
    return consulta.order_by(Adocao.id).all()


def detalhar(adocao):
    """A adoção com os dados do animal e do adotante (buscados nos outros serviços)."""
    dados = adocao.para_dict()
    avisos = []
    for chave, buscar_dados, identificador in (
        ("animal", animais_helper.disponibilidade, adocao.animal_id),
        ("adotante", adotantes_helper.situacao, adocao.adotante_id),
    ):
        try:
            dados[chave] = buscar_dados(identificador)
        except (ServicoIndisponivelError, RegraDeNegocioError) as erro:
            dados[chave] = None
            avisos.append(str(erro))
    if avisos:
        dados["avisos"] = avisos
    return dados


def cancelar(adocao, dados):
    if adocao.status != "concluida":
        raise RegraDeNegocioError(f"Só é possível cancelar uma adoção concluída (esta está '{adocao.status}').")
    motivo = str(dados.get("motivo") or "").strip()[:200] or "não informado"

    print(f"[ADOCOES] passo 1: peço ao ANIMAIS para o animal {adocao.animal_id} voltar a 'disponivel'",
          flush=True)
    animais_helper.alterar_status(adocao.animal_id, "disponivel")

    print("[ADOCOES] passo 2: peço ao ADOTANTES para tirar a adoção do histórico", flush=True)
    try:
        adotantes_helper.remover_adocao(adocao.adotante_id, adocao.id)
    except Exception as erro:
        print("[ADOCOES] deu errado: o animal volta para 'adotado' (compensação)", flush=True)
        _devolver_animal(adocao.animal_id, "adotado")
        raise _com_aviso(erro, "O cancelamento foi desfeito (compensação).")

    print("[ADOCOES] passo 3: marco a adoção como cancelada e aviso o ABRIGOS pela fila", flush=True)
    adocao.status = "cancelada"
    adocao.cancelada_em = datetime.now()
    adocao.motivo_cancelamento = motivo
    fila.enfileirar("adocao.cancelada", adocao)
    db.session.commit()
    print(f"[ADOCOES] pronto: adoção {adocao.id} cancelada", flush=True)
    return adocao
