"""O "telefone" do serviço de Animais para falar com o serviço de Abrigos."""
import os
import time

import requests

from erros import RegraDeNegocioError, ServicoIndisponivelError

# Usamos 127.0.0.1 e não "localhost" (no Windows, "localhost" pode ficar lento).
# No Render, troque pela URL pública do serviço na variável ABRIGOS_URL.
ABRIGOS_URL = os.environ.get("ABRIGOS_URL", "http://127.0.0.1:5001").rstrip("/")
TIMEOUT = float(os.environ.get("TIMEOUT_SEGUNDOS", 5))  # não esperar para sempre
TENTATIVAS = 3  # se o outro serviço não atender, tenta de novo antes de desistir


def _chamar(metodo, caminho, tentativas=TENTATIVAS, **kwargs):
    erro = "O serviço de Abrigos está indisponível. Tente mais tarde."
    for tentativa in range(1, tentativas + 1):
        extra = f" (tentativa {tentativa}/{tentativas})" if tentativa > 1 else ""
        print(f"[ANIMAIS]   >>> ligando para ABRIGOS: {metodo} {caminho}{extra}", flush=True)
        try:
            resposta = requests.request(metodo, ABRIGOS_URL + caminho, timeout=TIMEOUT, **kwargs)
        except requests.exceptions.ConnectionError:
            print("[ANIMAIS]   <<< ABRIGOS não atendeu (fora do ar?)", flush=True)
            erro = "O serviço de Abrigos está indisponível. Tente mais tarde."
        except requests.exceptions.Timeout:
            print("[ANIMAIS]   <<< ABRIGOS demorou demais (timeout)", flush=True)
            erro = f"O serviço de Abrigos demorou mais de {TIMEOUT:g} s para responder (timeout)."
        else:
            print(f"[ANIMAIS]   <<< ABRIGOS respondeu {resposta.status_code}", flush=True)
            if resposta.status_code < 500 or tentativa == tentativas:
                return resposta
        if tentativa < tentativas:
            espera = 0.5 * tentativa
            print(f"[ANIMAIS]   ... tento de novo em {espera:g} s", flush=True)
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
    if resposta.status_code == 400:
        raise RegraDeNegocioError(f"Abrigos recusou: {_motivo(resposta)}")
    if resposta.status_code >= 500:
        raise ServicoIndisponivelError(
            f"O serviço de Abrigos respondeu com erro {resposta.status_code}: {_motivo(resposta)}")
    raise RegraDeNegocioError(f"O serviço de Abrigos respondeu com erro {resposta.status_code}.")


def buscar_abrigo(abrigo_id):
    """Devolve os dados do abrigo (dict) ou None se ele não existir."""
    resposta = _chamar("GET", f"/api/abrigos/{abrigo_id}")
    if resposta.status_code == 404:
        return None
    _garantir_sucesso(resposta)
    return resposta.json()
