"""Comunicação assíncrona: fila de eventos no padrão Outbox.

1. Quando uma adoção é concluída ou cancelada, gravamos um "evento" na tabela
   Evento, junto com a própria adoção (mesmo banco, mesmo commit).
2. Um trabalhador em segundo plano (thread) olha a fila a cada poucos segundos e
   entrega os eventos pendentes ao serviço de ABRIGOS.
3. Se o ABRIGOS estiver fora do ar, o evento continua "pendente" e é reenviado
   no próximo ciclo. Quem fez a adoção não precisa esperar pelo ABRIGOS.
"""
import os
import threading
import time
import uuid
from datetime import datetime

import abrigos_helper
from erros import RegraDeNegocioError, ServicoIndisponivelError
from models import Evento, db

INTERVALO = float(os.environ.get("INTERVALO_FILA_SEGUNDOS", 3))
MAX_TENTATIVAS = 20  # depois disso o evento fica como "falhou" para análise manual

_trava = threading.Lock()


def enfileirar(tipo, adocao):
    """Coloca o evento na fila. O commit é feito por quem chamou (junto com a adoção)."""
    evento = Evento(evento_id=uuid.uuid4().hex, tipo=tipo, abrigo_id=adocao.abrigo_id,
                    adocao_id=adocao.id, animal_id=adocao.animal_id)
    db.session.add(evento)
    print(f"[ADOCOES] evento '{tipo}' colocado na fila (o ABRIGOS recebe em segundo plano)", flush=True)
    return evento


def processar_pendentes():
    """Entrega os eventos pendentes. Pode ser chamado pela thread ou pela rota /api/eventos/processar."""
    with _trava:
        pendentes = Evento.query.filter_by(status="pendente").order_by(Evento.id).all()
        entregues = 0
        for evento in pendentes:
            evento.tentativas += 1
            print(f"[ADOCOES] [fila] entregando evento {evento.evento_id[:8]} ({evento.tipo}) "
                  f"- tentativa {evento.tentativas}", flush=True)
            try:
                abrigos_helper.publicar_evento(evento.para_envio())
            except ServicoIndisponivelError as erro:
                evento.ultimo_erro = str(erro)[:300]
                if evento.tentativas >= MAX_TENTATIVAS:
                    evento.status = "falhou"
                print("[ADOCOES] [fila] ABRIGOS indisponível: o evento continua na fila", flush=True)
            except RegraDeNegocioError as erro:
                evento.status = "falhou"  # recusado por regra: tentar de novo não resolve
                evento.ultimo_erro = str(erro)[:300]
                print(f"[ADOCOES] [fila] evento recusado: {erro}", flush=True)
            else:
                evento.status = "entregue"
                evento.entregue_em = datetime.now()
                evento.ultimo_erro = None
                entregues += 1
                print(f"[ADOCOES] [fila] evento {evento.evento_id[:8]} entregue ao ABRIGOS", flush=True)
            db.session.commit()
        return {
            "processados": len(pendentes),
            "entregues": entregues,
            "ainda_pendentes": Evento.query.filter_by(status="pendente").count(),
        }


def iniciar(app):
    """Liga o trabalhador da fila em segundo plano."""

    def trabalhar():
        while True:
            time.sleep(INTERVALO)
            try:
                with app.app_context():
                    processar_pendentes()
            except Exception as erro:  # a fila nunca pode derrubar o serviço
                print(f"[ADOCOES] [fila] erro inesperado: {erro}", flush=True)

    threading.Thread(target=trabalhar, name="fila-de-eventos", daemon=True).start()
    print(f"[ADOCOES] fila de eventos ligada (olha a fila a cada {INTERVALO:g} s)", flush=True)


def listar():
    return Evento.query.order_by(Evento.id.desc()).all()
