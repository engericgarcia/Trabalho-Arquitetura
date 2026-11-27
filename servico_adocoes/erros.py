class RegraDeNegocioError(Exception):
    """Erro esperado de regra de negócio. Vira resposta HTTP 400."""


class ServicoIndisponivelError(Exception):
    """Outro microsserviço não atendeu (fora do ar, timeout ou erro 5xx). Vira resposta HTTP 503."""
