import abrigos_helper
import ia_helper
from erros import RegraDeNegocioError, ServicoIndisponivelError
from models import Animal, db

ESPECIES = ("cachorro", "gato", "outro")
PORTES = ("P", "M", "G")
SEXOS = ("M", "F")
STATUS = ("disponivel", "reservado", "adotado")
# Para onde cada status pode ir (adotado -> disponivel acontece no cancelamento/compensação)
TRANSICOES = {
    "disponivel": ("reservado", "adotado"),
    "reservado": ("disponivel", "adotado"),
    "adotado": ("disponivel",),
}


def _escolha(dados, campo, opcoes, transformar=str.lower):
    valor = transformar(str(dados.get(campo) or "").strip())
    if valor not in opcoes:
        raise RegraDeNegocioError(f"O campo '{campo}' deve ser um destes: {', '.join(opcoes)}.")
    return valor


def _inteiro(dados, campo, minimo=0):
    valor = dados.get(campo)
    if not isinstance(valor, int) or isinstance(valor, bool) or valor < minimo:
        raise RegraDeNegocioError(f"O campo '{campo}' deve ser um número inteiro (mínimo {minimo}).")
    return valor


def _booleano(dados, campo):
    valor = dados.get(campo, False)
    if not isinstance(valor, bool):
        raise RegraDeNegocioError(f"O campo '{campo}' deve ser true ou false.")
    return valor


def _conferir_abrigo(abrigo_id, ignorar_animal_id=None):
    """Busca 1 (GET em ABRIGOS): o abrigo existe, está ativo e tem vaga?"""
    print(f"[ANIMAIS] passo 1: pergunto ao ABRIGOS se o abrigo {abrigo_id} existe, "
          f"está ativo e tem vaga", flush=True)
    abrigo = abrigos_helper.buscar_abrigo(abrigo_id)
    if abrigo is None:
        raise RegraDeNegocioError(f"O abrigo {abrigo_id} não existe.")
    if not abrigo["ativo"]:
        raise RegraDeNegocioError(f"O abrigo '{abrigo['nome']}' está inativo e não pode receber animais.")

    # A lotação é calculada com o MEU banco (animais) + a capacidade que veio do ABRIGOS
    ocupacao = Animal.query.filter(Animal.abrigo_id == abrigo_id, Animal.status != "adotado",
                                   Animal.id != ignorar_animal_id).count()
    if ocupacao >= abrigo["capacidade"]:
        raise RegraDeNegocioError(
            f"O abrigo '{abrigo['nome']}' está lotado ({ocupacao} de {abrigo['capacidade']} vagas ocupadas).")
    return abrigo


def criar(dados):
    nome = (dados.get("nome") or "").strip()
    if not nome:
        raise RegraDeNegocioError("O nome do animal é obrigatório.")
    especie = _escolha(dados, "especie", ESPECIES)
    sexo = _escolha(dados, "sexo", SEXOS, str.upper)
    porte = _escolha(dados, "porte", PORTES, str.upper)
    idade_meses = _inteiro(dados, "idade_meses")
    abrigo_id = _inteiro(dados, "abrigo_id", minimo=1)
    castrado = _booleano(dados, "castrado")
    vacinado = _booleano(dados, "vacinado")

    _conferir_abrigo(abrigo_id)

    print("[ANIMAIS] passo 2: gravo o animal no MEU banco (animais.db)", flush=True)
    animal = Animal(nome=nome, especie=especie, raca=(dados.get("raca") or "SRD").strip(), sexo=sexo,
                    idade_meses=idade_meses, porte=porte, castrado=castrado, vacinado=vacinado,
                    descricao=(dados.get("descricao") or "").strip() or None, abrigo_id=abrigo_id)
    db.session.add(animal)
    db.session.commit()
    print(f"[ANIMAIS] pronto: animal {animal.id} ({animal.nome}) cadastrado", flush=True)
    return animal


def buscar(animal_id):
    return db.session.get(Animal, animal_id)


def listar(filtros):
    consulta = Animal.query
    if filtros.get("abrigo_id", "").isdigit():
        consulta = consulta.filter_by(abrigo_id=int(filtros["abrigo_id"]))
    for campo in ("status", "especie"):
        if filtros.get(campo):
            consulta = consulta.filter_by(**{campo: filtros[campo].lower()})
    if filtros.get("porte"):
        consulta = consulta.filter_by(porte=filtros["porte"].upper())
    return consulta.order_by(Animal.id).all()


def detalhar(animal):
    """Busca 1 (GET em ABRIGOS): mostra o animal junto com os dados do abrigo dele."""
    dados = animal.para_dict()
    print(f"[ANIMAIS] pergunto ao ABRIGOS os dados do abrigo {animal.abrigo_id}", flush=True)
    try:
        dados["abrigo"] = abrigos_helper.buscar_abrigo(animal.abrigo_id)
    except (ServicoIndisponivelError, RegraDeNegocioError) as erro:
        # O ABRIGOS caiu, mas o ANIMAIS continua respondendo com o que é dele
        print("[ANIMAIS] sem os dados do abrigo: respondo só com o que está no MEU banco", flush=True)
        dados["abrigo"] = None
        dados["aviso"] = str(erro)
    return dados


def editar(animal, dados):
    if "nome" in dados:
        nome = (dados.get("nome") or "").strip()
        if not nome:
            raise RegraDeNegocioError("O nome do animal é obrigatório.")
        animal.nome = nome
    if "raca" in dados:
        animal.raca = (dados.get("raca") or "SRD").strip()
    if "descricao" in dados:
        animal.descricao = (dados.get("descricao") or "").strip() or None
    if "porte" in dados:
        animal.porte = _escolha(dados, "porte", PORTES, str.upper)
    if "idade_meses" in dados:
        animal.idade_meses = _inteiro(dados, "idade_meses")
    for campo in ("castrado", "vacinado"):
        if campo in dados:
            setattr(animal, campo, _booleano(dados, campo))
    if "abrigo_id" in dados and dados["abrigo_id"] != animal.abrigo_id:
        novo_abrigo = _inteiro(dados, "abrigo_id", minimo=1)
        _conferir_abrigo(novo_abrigo, ignorar_animal_id=animal.id)  # transferência de abrigo
        animal.abrigo_id = novo_abrigo
    db.session.commit()
    return animal


def remover(animal):
    if animal.status == "adotado":
        raise RegraDeNegocioError("Um animal adotado não pode ser removido (faz parte do histórico de adoções).")
    db.session.delete(animal)
    db.session.commit()


def disponibilidade(animal):
    """Resposta curta para o serviço de ADOÇÕES (não precisa chamar o ABRIGOS)."""
    return {
        "id": animal.id,
        "nome": animal.nome,
        "especie": animal.especie,
        "porte": animal.porte,
        "castrado": animal.castrado,
        "status": animal.status,
        "disponivel": animal.status == "disponivel",
        "abrigo_id": animal.abrigo_id,
    }


def alterar_status(animal, novo_status):
    """Alteração disparada pelo serviço de ADOÇÕES (adoção, cancelamento ou compensação)."""
    novo_status = (novo_status or "").strip().lower()
    if novo_status not in STATUS:
        raise RegraDeNegocioError(f"O status deve ser um destes: {', '.join(STATUS)}.")
    if novo_status == animal.status:
        print(f"[ANIMAIS] animal {animal.id} já está '{novo_status}': nada muda", flush=True)
        return animal  # pedir duas vezes dá o mesmo resultado (seguro para tentar de novo)
    if novo_status not in TRANSICOES[animal.status]:
        raise RegraDeNegocioError(f"{animal.nome} está '{animal.status}' e não pode passar para '{novo_status}'.")

    anterior = animal.status
    animal.status = novo_status
    db.session.commit()
    print(f"[ANIMAIS] status do animal {animal.id} ({animal.nome}): {anterior} -> {novo_status}", flush=True)
    return animal


def gerar_anuncio(animal):
    """Integração com IA: anúncio de adoção escrito pelo Claude (ou texto-modelo)."""
    dados = detalhar(animal)
    texto, origem = ia_helper.gerar_anuncio(dados)
    return {"animal_id": animal.id, "nome": animal.nome, "anuncio": texto, "gerado_por": origem}
