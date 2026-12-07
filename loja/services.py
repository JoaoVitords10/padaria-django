"""Regras de negócio e funções auxiliares (carrinho, agendamento, fornadas e relatórios).

Contempla estruturas Python (lambda, dict, set, listas, Counter) e lógica de domínio
para eliminar filas no balcão e evitar rupturas de estoque.
"""
from collections import Counter, defaultdict
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.conf import settings
from django.utils import timezone

from .models import Pedido, Produto


class Carrinho:
    """Carrinho guardado na sessão do visitante: {"id_do_produto": quantidade}."""

    CHAVE = "carrinho"
    MAXIMO_POR_ITEM = 20

    def __init__(self, request):
        self.sessao = request.session
        self.itens = self.sessao.setdefault(self.CHAVE, {})

    def _salvar(self):
        self.sessao.modified = True

    def adicionar(self, produto_id, quantidade=1, limite_estoque=None):
        chave = str(produto_id)
        teto = self.MAXIMO_POR_ITEM if limite_estoque is None else min(self.MAXIMO_POR_ITEM, max(1, limite_estoque))
        self.itens[chave] = min(self.itens.get(chave, 0) + quantidade, teto)
        self._salvar()

    def definir(self, produto_id, quantidade, limite_estoque=None):
        if quantidade <= 0:
            self.remover(produto_id)
            return
        teto = self.MAXIMO_POR_ITEM if limite_estoque is None else min(self.MAXIMO_POR_ITEM, max(1, limite_estoque))
        self.itens[str(produto_id)] = min(quantidade, teto)
        self._salvar()

    def remover(self, produto_id):
        self.itens.pop(str(produto_id), None)
        self._salvar()

    def limpar(self):
        self.sessao[self.CHAVE] = {}
        self.itens = self.sessao[self.CHAVE]

    def __len__(self):
        return sum(self.itens.values())

    def resumo(self):
        """Devolve (linhas, subtotal). Produtos indisponíveis ou esgotados ficam de fora."""
        ids = [int(chave) for chave in self.itens]
        por_id = {
            p.pk: p
            for p in Produto.objects.filter(pk__in=ids, disponivel=True, estoque__gt=0)
        }
        linhas = []
        for chave, qtd in self.itens.items():
            pid = int(chave)
            if pid not in por_id:
                continue
            produto = por_id[pid]
            qtd_valida = min(qtd, produto.estoque, self.MAXIMO_POR_ITEM)
            linhas.append({
                "produto": produto,
                "quantidade": qtd_valida,
                "subtotal": produto.preco * qtd_valida,
            })
        linhas.sort(key=lambda linha: linha["produto"].nome)
        subtotal = sum((linha["subtotal"] for linha in linhas), Decimal("0.00"))
        return linhas, subtotal


def calcular_taxa_entrega(tipo, subtotal):
    """Calcula a taxa de entrega considerando frete grátis acima do valor mínimo."""
    if tipo != Pedido.Tipo.ENTREGA:
        return Decimal("0.00")
    if subtotal >= settings.FRETE_GRATIS_MINIMO:
        return Decimal("0.00")
    return settings.TAXA_ENTREGA


def horarios_base():
    """Gera os horários de retirada (06:00, 06:30 ... 19:30) a partir do settings."""
    inicio = settings.HORA_ABERTURA * 60
    fim = settings.HORA_FECHAMENTO * 60
    passo = settings.INTERVALO_RETIRADA_MIN
    return [f"{minutos // 60:02d}:{minutos % 60:02d}" for minutos in range(inicio, fim, passo)]


def vagas_por_horario(data):
    """Retorna um dict {HH:MM: vagas_restantes} para os pedidos ativos na data informada."""
    capacidade = settings.CAPACIDADE_POR_HORARIO
    ocupados = Counter()
    retiradas = (
        Pedido.objects.filter(retirada_em__date=data)
        .exclude(status=Pedido.Status.CANCELADO)
        .values_list("retirada_em", flat=True)
    )
    for dt in retiradas:
        hora = timezone.localtime(dt).strftime("%H:%M")
        ocupados[hora] += 1
    return {hora: max(0, capacidade - ocupados[hora]) for hora in horarios_base()}


def horarios_disponiveis_para_data(data, agora=None):
    """Lista os horários do dia com vagas restantes e disponibilidade pelo prazo mínimo."""
    agora = agora or timezone.now()
    limite = agora + timedelta(minutes=settings.ANTECEDENCIA_MIN)
    vagas = vagas_por_horario(data)
    fornadas = set(getattr(settings, "HORARIOS_FORNADA", []))
    resultado = []
    for hora_str in horarios_base():
        hora, minuto = (int(parte) for parte in hora_str.split(":"))
        momento = timezone.make_aware(datetime.combine(data, time(hora, minuto)))
        vagas_livres = vagas[hora_str]
        resultado.append({
            "hora": hora_str,
            "vagas": vagas_livres,
            "disponivel": momento >= limite and vagas_livres > 0,
            "lotado": vagas_livres == 0,
            "fornada": hora_str in fornadas,
        })
    return resultado


def proxima_fornada(agora=None):
    """Informa qual é a próxima fornada de pão francês quentinho."""
    agora_local = timezone.localtime(agora or timezone.now())
    fornadas = getattr(settings, "HORARIOS_FORNADA", ["06:00", "08:00", "10:00", "12:00", "15:00", "17:00", "18:30"])
    for hora_str in fornadas:
        hora, minuto = (int(parte) for parte in hora_str.split(":"))
        momento = agora_local.replace(hour=hora, minute=minuto, second=0, microsecond=0)
        if momento > agora_local:
            minutos = int((momento - agora_local).total_seconds() // 60)
            return {"horario": hora_str, "hoje": True, "minutos_restantes": minutos}
    return {"horario": fornadas[0], "hoje": False, "minutos_restantes": None}


def agrupar_por_categoria(produtos):
    """Agrupa os produtos por categoria: [{"categoria": ..., "produtos": [...]}, ...]."""
    grupos = defaultdict(list)
    for produto in produtos:
        grupos[produto.categoria].append(produto)
    ordenados = sorted(grupos.items(), key=lambda par: (par[0].ordem, par[0].nome))
    return [{"categoria": categoria, "produtos": lista} for categoria, lista in ordenados]


def ranking_mais_vendidos(itens, limite=5):
    """Conta as unidades vendidas por produto e devolve o top N."""
    contagem = Counter()
    for item in itens:
        contagem[item.produto.nome] += item.quantidade
    return sorted(contagem.items(), key=lambda par: par[1], reverse=True)[:limite]


def pedidos_por_horario(pedidos):
    """Quantos pedidos há em cada horário de retirada: [("07:30", 3), ...]."""
    contagem = {}
    for pedido in pedidos:
        hora = timezone.localtime(pedido.retirada_em).strftime("%H:%M")
        contagem[hora] = contagem.get(hora, 0) + 1
    return sorted(contagem.items())


def pedidos_por_horario_detalhado(pedidos):
    """Retorna lista com percentual relativo para barras visuais no painel da equipe."""
    pares = pedidos_por_horario(pedidos)
    if not pares:
        return []
    maximo = max(qtd for _, qtd in pares)
    return [
        {"hora": hora, "qtd": qtd, "percentual": round((qtd / maximo) * 100)}
        for hora, qtd in pares
    ]


def categorias_vendidas(itens):
    """set com os nomes das categorias que tiveram venda (sem repetição)."""
    return {item.produto.categoria.nome for item in itens}
