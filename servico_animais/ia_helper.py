"""Integração com IA: escreve um anúncio de adoção usando a API do Claude (Anthropic).

É opcional. Sem a variável de ambiente ANTHROPIC_API_KEY, ou se a IA falhar,
o serviço monta um texto-modelo e continua funcionando normalmente.
"""
import json
import os

MODELO = os.environ.get("CLAUDE_MODEL", "claude-opus-5-5")

INSTRUCOES = (
    "Você escreve anúncios curtos e acolhedores para adoção responsável de animais de abrigo no Brasil. "
    "Escreva em português do Brasil, em um único parágrafo de no máximo 80 palavras. "
    "Use somente as informações recebidas: não invente saúde, comportamento ou história do animal. "
    "Termine convidando a pessoa a conhecer o animal no abrigo."
)


def gerar_anuncio(animal):
    """Recebe o animal (com os dados do abrigo) e devolve (texto, quem_gerou)."""
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return _texto_modelo(animal), "texto-modelo (sem ANTHROPIC_API_KEY)"

    print(f"[ANIMAIS]   >>> ligando para a IA (Claude, modelo {MODELO})", flush=True)
    try:
        import anthropic
    except ImportError:
        print("[ANIMAIS]   <<< pacote 'anthropic' não instalado: uso o texto-modelo", flush=True)
        return _texto_modelo(animal), "texto-modelo (pacote anthropic não instalado)"

    dados = {chave: animal.get(chave) for chave in
             ("nome", "especie", "raca", "sexo", "idade_meses", "porte", "castrado", "vacinado", "descricao")}
    if animal.get("abrigo"):
        dados["abrigo"] = {"nome": animal["abrigo"]["nome"], "cidade": animal["abrigo"]["cidade"]}

    try:
        cliente = anthropic.Anthropic(timeout=30.0, max_retries=1)
        resposta = cliente.beta.messages.create(
            model=MODELO,
            max_tokens=2048,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",  # se o modelo recusar, a própria API tenta outro modelo
            output_config={"effort": "low"},  # tarefa simples: resposta rápida e barata
            system=INSTRUCOES,
            messages=[{"role": "user", "content": "Dados do animal:\n" + json.dumps(dados, ensure_ascii=False)}],
        )
    except anthropic.APIConnectionError:
        print("[ANIMAIS]   <<< IA não atendeu (sem internet?): uso o texto-modelo", flush=True)
        return _texto_modelo(animal), "texto-modelo (IA fora do ar)"
    except anthropic.APIStatusError as erro:
        print(f"[ANIMAIS]   <<< IA respondeu erro {erro.status_code}: uso o texto-modelo", flush=True)
        return _texto_modelo(animal), f"texto-modelo (IA respondeu erro {erro.status_code})"
    except Exception as erro:  # ex.: versão antiga do pacote anthropic
        print(f"[ANIMAIS]   <<< IA falhou ({erro}): uso o texto-modelo", flush=True)
        return _texto_modelo(animal), "texto-modelo (falha ao chamar a IA)"

    texto = "".join(bloco.text for bloco in resposta.content if bloco.type == "text").strip()
    if resposta.stop_reason == "refusal" or not texto:
        print("[ANIMAIS]   <<< IA não gerou texto: uso o texto-modelo", flush=True)
        return _texto_modelo(animal), "texto-modelo (IA não gerou texto)"
    print("[ANIMAIS]   <<< IA respondeu com o anúncio", flush=True)
    return texto, resposta.model


def _idade(meses):
    anos, resto = divmod(meses, 12)
    partes = []
    if anos:
        partes.append(f"{anos} ano{'s' if anos > 1 else ''}")
    if resto:
        partes.append(f"{resto} {'meses' if resto > 1 else 'mês'}")
    return " e ".join(partes) or "menos de 1 mês"


def _texto_modelo(animal):
    porte = {"P": "pequeno", "M": "médio", "G": "grande"}.get(animal["porte"], animal["porte"])
    artigo = "uma" if animal["sexo"] == "F" else "um"
    final = "a" if animal["sexo"] == "F" else "o"
    especie = {"cachorro": "cachorr" + final, "gato": "gat" + final}.get(animal["especie"], "bichinho")
    cuidados = []
    if animal.get("castrado"):
        cuidados.append(f"castrad{final}")
    if animal.get("vacinado"):
        cuidados.append(f"vacinad{final}")
    abrigo = animal.get("abrigo") or {}
    local = f" Onde conhecer: {abrigo['nome']} ({abrigo['cidade']})." if abrigo else ""

    texto = f"{animal['nome']} é {artigo} {especie} de porte {porte}, com {_idade(animal['idade_meses'])}"
    if cuidados:
        texto += f", já {' e '.join(cuidados)}"
    texto += ". "
    if animal.get("descricao"):
        texto += animal["descricao"].rstrip(".") + ". "
    return texto + f"Está à espera de uma família!{local}"
