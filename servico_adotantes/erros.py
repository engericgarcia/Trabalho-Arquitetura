class RegraDeNegocioError(Exception):
    """Erro esperado de regra de negócio. Vira resposta HTTP 400."""


class ServicoIndisponivelError(Exception):
    """O serviço não consegue atender agora (usado na falha simulada). Vira resposta HTTP 503."""
