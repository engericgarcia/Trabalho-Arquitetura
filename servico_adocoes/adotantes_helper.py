"""O "telefone" do serviço de Adoções para falar com o serviço de Adotantes."""
import os
import time

import requests

from erros import RegraDeNegocioError, ServicoIndisponivelError

# Usamos 127.0.0.1 e não "localhost" (no Windows, "localhost" pode ficar lento).
# No Render, troque pela URL pública do serviço na variável ADOTANTES_URL.
ADOTANTES_URL = os.environ.get("ADOTANTES_URL", "http://127.0.0.1:5003").rstrip("/")
TIMEOUT = float(os.environ.get("TIMEOUT_SEGUNDOS", 5))  # não esperar para sempre
TENTATIVAS = 3  # se o outro serviço não atender, tenta de novo antes de desistir


def _chamar(metodo, caminho, tentativas=TENTATIVAS, **kwargs):
    erro = "O serviço de Adotantes está indisponível. Tente mais tarde."
    for tentativa in range(1, tentativas + 1):
        extra = f" (tentativa {tentativa}/{tentativas})" if tentativa > 1 else ""
        print(f"[ADOCOES]   >>> ligando para ADOTANTES: {metodo} {caminho}{extra}", flush=True)
        try:
            resposta = requests.request(metodo, ADOTANTES_URL + caminho, timeout=TIMEOUT, **kwargs)
        except requests.exceptions.ConnectionError:
            print("[ADOCOES]   <<< ADOTANTES não atendeu (fora do ar?)", flush=True)
            erro = "O serviço de Adotantes está indisponível. Tente mais tarde."
        except requests.exceptions.Timeout:
            print("[ADOCOES]   <<< ADOTANTES demorou demais (timeout)", flush=True)
            erro = f"O serviço de Adotantes demorou mais de {TIMEOUT:g} s para responder (timeout)."
        else:
            print(f"[ADOCOES]   <<< ADOTANTES respondeu {resposta.status_code}", flush=True)
            if resposta.status_code < 500 or tentativa == tentativas:
                return resposta
        if tentativa < tentativas:
            espera = 0.5 * tentativa
            print(f"[ADOCOES]   ... tento de novo em {espera:g} s", flush=True)
            time.sleep(espera)
    raise ServicoIndisponivelError(erro)


def _motivo(resposta):
    try:
        return resposta.json().get("erro", "pedido inválido")
    except ValueError:
        return resposta.text[:200]


def _garantir_sucesso(resposta):
    if resposta.ok:
        return
    if resposta.status_code in (400, 404):
        raise RegraDeNegocioError(f"Adotantes recusou: {_motivo(resposta)}")
    if resposta.status_code >= 500:
        raise ServicoIndisponivelError(
            f"O serviço de Adotantes respondeu com erro {resposta.status_code}: {_motivo(resposta)}")
    raise RegraDeNegocioError(f"O serviço de Adotantes respondeu com erro {resposta.status_code}.")


def situacao(adotante_id):
    """Devolve se a pessoa está apta a adotar (e onde mora) ou None se ela não existir."""
    resposta = _chamar("GET", f"/api/adotantes/{adotante_id}/apto")
    if resposta.status_code == 404:
        return None
    _garantir_sucesso(resposta)
    return resposta.json()


def registrar_adocao(adotante_id, adocao_id, animal_id):
    corpo = {"adocao_id": adocao_id, "animal_id": animal_id}
    resposta = _chamar("POST", f"/api/adotantes/{adotante_id}/adocoes", json=corpo)
    _garantir_sucesso(resposta)


def remover_adocao(adotante_id, adocao_id):
    resposta = _chamar("DELETE", f"/api/adotantes/{adotante_id}/adocoes/{adocao_id}")
    _garantir_sucesso(resposta)
