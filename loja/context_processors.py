"""Variáveis disponíveis em TODOS os templates."""
from django.conf import settings
from django.utils import timezone


def loja(request):
    carrinho = request.session.get("carrinho", {})
    return {
        "NOME_LOJA": settings.NOME_LOJA,
        "ano_atual": timezone.localdate().year,
        "qtd_carrinho": sum(carrinho.values()),
        "horario_funcionamento": f"{settings.HORA_ABERTURA}h às {settings.HORA_FECHAMENTO}h",
        "FRETE_GRATIS_MINIMO": settings.FRETE_GRATIS_MINIMO,
        "TAXA_ENTREGA": settings.TAXA_ENTREGA,
    }
