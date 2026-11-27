"""O "telefone" do serviço de Adoções para falar com o serviço de Animais."""
import os
import time

import requests

from erros import RegraDeNegocioError, ServicoIndisponivelError

# Usamos 127.0.0.1 e não "localhost" (no Windows, "localhost" pode ficar lento).
# No Render, troque pela URL pública do serviço na variável ANIMAIS_URL.
ANIMAIS_URL = os.environ.get("ANIMAIS_URL", "http://127.0.0.1:5002").rstrip("/")
TIMEOUT = float(os.environ.get("TIMEOUT_SEGUNDOS", 5))  # não esperar para sempre
TENTATIVAS = 3  # se o outro serviço não atender, tenta de novo antes de desistir


def _chamar(metodo, caminho, tentativas=TENTATIVAS, **kwargs):
    erro = "O serviço de Animais está indisponível. Tente mais tarde."
    for tentativa in range(1, tentativas + 1):
        extra = f" (tentativa {tentativa}/{tentativas})" if tentativa > 1 else ""
        print(f"[ADOCOES]   >>> ligando para ANIMAIS: {metodo} {caminho}{extra}", flush=True)
        try:
            resposta = requests.request(metodo, ANIMAIS_URL + caminho, timeout=TIMEOUT, **kwargs)
        except requests.exceptions.ConnectionError:
            print("[ADOCOES]   <<< ANIMAIS não atendeu (fora do ar?)", flush=True)
            erro = "O serviço de Animais está indisponível. Tente mais tarde."
        except requests.exceptions.Timeout:
            print("[ADOCOES]   <<< ANIMAIS demorou demais (timeout)", flush=True)
            erro = f"O serviço de Animais demorou mais de {TIMEOUT:g} s para responder (timeout)."
        else:
            print(f"[ADOCOES]   <<< ANIMAIS respondeu {resposta.status_code}", flush=True)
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
        raise RegraDeNegocioError(f"Animais recusou: {_motivo(resposta)}")
    if resposta.status_code >= 500:
        raise ServicoIndisponivelError(
            f"O serviço de Animais respondeu com erro {resposta.status_code}: {_motivo(resposta)}")
    raise RegraDeNegocioError(f"O serviço de Animais respondeu com erro {resposta.status_code}.")


def disponibilidade(animal_id):
    """Devolve os dados do animal (com "disponivel": true/false) ou None se ele não existir."""
    resposta = _chamar("GET", f"/api/animais/{animal_id}/disponibilidade")
    if resposta.status_code == 404:
        return None
    _garantir_sucesso(resposta)
    return resposta.json()


def alterar_status(animal_id, status):
    resposta = _chamar("PATCH", f"/api/animais/{animal_id}/status", json={"status": status})
    _garantir_sucesso(resposta)
    return resposta.json()
