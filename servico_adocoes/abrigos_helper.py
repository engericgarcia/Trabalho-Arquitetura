"""O "telefone" do serviço de Adoções para falar com o serviço de Abrigos (usado pela fila)."""
import os

import requests

from erros import RegraDeNegocioError, ServicoIndisponivelError

# Usamos 127.0.0.1 e não "localhost" (no Windows, "localhost" pode ficar lento).
# No Render, troque pela URL pública do serviço na variável ABRIGOS_URL.
ABRIGOS_URL = os.environ.get("ABRIGOS_URL", "http://127.0.0.1:5001").rstrip("/")
TIMEOUT = float(os.environ.get("TIMEOUT_SEGUNDOS", 5))  # não esperar para sempre


def _chamar(metodo, caminho, **kwargs):
    # Aqui não há "tentar de novo" imediato: quem tenta de novo é a fila, a cada ciclo.
    print(f"[ADOCOES]   [fila] >>> ligando para ABRIGOS: {metodo} {caminho}", flush=True)
    try:
        resposta = requests.request(metodo, ABRIGOS_URL + caminho, timeout=TIMEOUT, **kwargs)
    except requests.exceptions.ConnectionError:
        print("[ADOCOES]   [fila] <<< ABRIGOS não atendeu (fora do ar?)", flush=True)
        raise ServicoIndisponivelError("O serviço de Abrigos está indisponível.")
    except requests.exceptions.Timeout:
        print("[ADOCOES]   [fila] <<< ABRIGOS demorou demais (timeout)", flush=True)
        raise ServicoIndisponivelError(f"O serviço de Abrigos demorou mais de {TIMEOUT:g} s (timeout).")
    print(f"[ADOCOES]   [fila] <<< ABRIGOS respondeu {resposta.status_code}", flush=True)
    return resposta


def _motivo(resposta):
    try:
        return resposta.json().get("erro", "pedido inválido")
    except ValueError:
        return resposta.text[:200]


def publicar_evento(evento):
    resposta = _chamar("POST", "/api/eventos", json=evento)
    if resposta.ok:
        return
    if resposta.status_code >= 500:
        raise ServicoIndisponivelError(f"O serviço de Abrigos respondeu com erro {resposta.status_code}.")
    raise RegraDeNegocioError(f"Abrigos recusou o evento: {_motivo(resposta)}")
