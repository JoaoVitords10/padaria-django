"""Views (camada 'V' do MTV): recebem a requisição, usam os models/services e devolvem a resposta."""
import json
from datetime import date, timedelta
from decimal import Decimal

from django.conf import settings
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import F, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_POST

from .forms import CadastroForm, ContatoForm, PedidoForm
from .models import Categoria, ItemPedido, Mensagem, Pedido, Produto
from .services import (
    Carrinho,
    agrupar_por_categoria,
    calcular_taxa_entrega,
    categorias_vendidas,
    horarios_disponiveis_para_data,
    pedidos_por_horario,
    pedidos_por_horario_detalhado,
    proxima_fornada,
    ranking_mais_vendidos,
)

PASSOS_ACOMPANHAMENTO = [
    (Pedido.Status.RECEBIDO, "Recebido"),
    (Pedido.Status.PREPARO, "Em preparo"),
    (Pedido.Status.PRONTO, "Pronto"),
    (Pedido.Status.ENTREGUE, "Entregue"),
]


def _eh_ajax(request):
    return (
        request.headers.get("X-Requested-With") == "XMLHttpRequest"
        or "application/json" in request.headers.get("Accept", "")
    )


# --- Vitrine ----------------------------------------------------------------
def home(request):
    destaques = (
        Produto.objects.filter(disponivel=True, destaque=True, estoque__gt=0)
        .select_related("categoria")[:4]
    )
    hoje = timezone.localdate()
    slots_hoje = [h for h in horarios_disponiveis_para_data(hoje) if h["disponivel"]]
    horarios_eh_amanha = False
    if not slots_hoje:
        amanha = hoje + timedelta(days=1)
        slots_hoje = [h for h in horarios_disponiveis_para_data(amanha) if h["disponivel"]]
        horarios_eh_amanha = True

    contexto = {
        "destaques": destaques,
        "horarios": slots_hoje[:8],
        "horarios_eh_amanha": horarios_eh_amanha,
        "fornada": proxima_fornada(),
        "horarios_fornada": getattr(settings, "HORARIOS_FORNADA", []),
        "categorias": Categoria.objects.all(),
    }
    return render(request, "loja/home.html", contexto)


def _filtrar_produtos(busca="", categoria_slug=""):
    produtos = Produto.objects.filter(disponivel=True).select_related("categoria")
    if categoria_slug:
        produtos = produtos.filter(categoria__slug=categoria_slug)
    if busca:
        produtos = produtos.filter(Q(nome__icontains=busca) | Q(descricao__icontains=busca))
    return produtos


def cardapio(request):
    busca = request.GET.get("q", "").strip()
    categoria_slug = request.GET.get("categoria", "")
    produtos = list(_filtrar_produtos(busca, categoria_slug))
    contexto = {
        "grupos": agrupar_por_categoria(produtos),
        "categorias": Categoria.objects.all(),
        "q": busca,
        "categoria_ativa": categoria_slug,
        "total": len(produtos),
        "fornada": proxima_fornada(),
    }
    return render(request, "loja/cardapio.html", contexto)


def produto_detalhe(request, pk):
    produto = get_object_or_404(Produto.objects.select_related("categoria"), pk=pk, disponivel=True)
    relacionados = (
        Produto.objects.filter(categoria=produto.categoria, disponivel=True, estoque__gt=0)
        .exclude(pk=produto.pk)
        .select_related("categoria")[:4]
    )
    return render(
        request,
        "loja/produto_detalhe.html",
        {"produto": produto, "relacionados": relacionados, "fornada": proxima_fornada()},
    )


# --- Carrinho ---------------------------------------------------------------
def _voltar(request, padrao):
    """Volta para a página de onde o cliente veio (só se o destino for do próprio site)."""
    destino = request.POST.get("next", "")
    if destino and url_has_allowed_host_and_scheme(
        destino,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return redirect(destino)
    return redirect(padrao)


def _inteiro(valor, padrao=1):
    try:
        return int(valor)
    except (TypeError, ValueError):
        return padrao


def carrinho_ver(request):
    linhas, subtotal = Carrinho(request).resumo()
    minimo_gratis = settings.FRETE_GRATIS_MINIMO
    falta_frete_gratis = max(Decimal("0.00"), minimo_gratis - subtotal)
    progresso_frete = min(100, int((subtotal / minimo_gratis) * 100)) if minimo_gratis > 0 else 100
    contexto = {
        "linhas": linhas,
        "subtotal": subtotal,
        "falta_frete_gratis": falta_frete_gratis,
        "progresso_frete": progresso_frete,
        "frete_gratis": subtotal >= minimo_gratis,
    }
    return render(request, "loja/carrinho.html", contexto)


@require_POST
def carrinho_adicionar(request, pk):
    produto = get_object_or_404(Produto, pk=pk, disponivel=True)
    if produto.estoque <= 0:
        msg = f"{produto.nome} está esgotado no momento."
        if _eh_ajax(request):
            return JsonResponse({"ok": False, "erro": msg}, status=400)
        messages.warning(request, msg)
        return _voltar(request, "cardapio")

    quantidade = max(1, _inteiro(request.POST.get("quantidade", 1)))
    carrinho = Carrinho(request)
    carrinho.adicionar(produto.pk, quantidade, limite_estoque=produto.estoque)
    msg = f"{produto.nome} foi para o carrinho."

    if _eh_ajax(request):
        return JsonResponse({
            "ok": True,
            "qtd_carrinho": len(carrinho),
            "mensagem": msg,
        })

    messages.success(request, msg)
    return _voltar(request, "carrinho")


@require_POST
def carrinho_atualizar(request, pk):
    produto = get_object_or_404(Produto, pk=pk)
    quantidade = _inteiro(request.POST.get("quantidade", 1))
    Carrinho(request).definir(pk, quantidade, limite_estoque=produto.estoque)
    return redirect("carrinho")


@require_POST
def carrinho_remover(request, pk):
    Carrinho(request).remover(pk)
    return redirect("carrinho")


# --- Pedido -----------------------------------------------------------------
@login_required
def checkout(request):
    carrinho = Carrinho(request)
    linhas, subtotal = carrinho.resumo()
    if not linhas:
        messages.info(request, "Seu carrinho está vazio. Escolha algo gostoso no cardápio!")
        return redirect("cardapio")

    taxa_entrega_aplicavel = calcular_taxa_entrega(Pedido.Tipo.ENTREGA, subtotal)
    frete_gratis = subtotal >= settings.FRETE_GRATIS_MINIMO

    if request.method == "POST":
        form = PedidoForm(request.POST)
        if form.is_valid():
            dados = form.cleaned_data
            entrega = dados["tipo"] == Pedido.Tipo.ENTREGA
            taxa = calcular_taxa_entrega(dados["tipo"], subtotal)

            try:
                with transaction.atomic():
                    ids_produtos = [linha["produto"].pk for linha in linhas]
                    bloqueados = {
                        p.pk: p
                        for p in Produto.objects.select_for_update().filter(pk__in=ids_produtos)
                    }
                    for linha in linhas:
                        prod = bloqueados.get(linha["produto"].pk)
                        if not prod or not prod.disponivel or prod.estoque < linha["quantidade"]:
                            disponivel = prod.estoque if prod and prod.disponivel else 0
                            raise ValueError(
                                f"Estoque insuficiente para {linha['produto'].nome} (disponível: {disponivel})."
                            )

                    for linha in linhas:
                        prod = bloqueados[linha["produto"].pk]
                        prod.estoque -= linha["quantidade"]
                        prod.save(update_fields=["estoque"])

                    pedido = Pedido.objects.create(
                        cliente=request.user,
                        tipo=dados["tipo"],
                        pagamento=dados["pagamento"],
                        troco_para=dados.get("troco_para"),
                        retirada_em=dados["retirada_em"],
                        telefone=dados["telefone"],
                        endereco=dados["endereco"] if entrega else "",
                        observacoes=dados["observacoes"],
                        taxa_entrega=taxa,
                        total=subtotal + taxa,
                    )
                    ItemPedido.objects.bulk_create([
                        ItemPedido(
                            pedido=pedido,
                            produto=linha["produto"],
                            quantidade=linha["quantidade"],
                            preco_unitario=linha["produto"].preco,
                        )
                        for linha in linhas
                    ])
            except ValueError as erro:
                messages.error(request, str(erro))
                return redirect("carrinho")

            carrinho.limpar()
            messages.success(
                request,
                f"Pedido {pedido.codigo_retirada} confirmado! Apresente este código no horário combinado.",
            )
            return redirect("pedido_detalhe", pk=pedido.pk)
    else:
        inicial = {}
        ultimo = request.user.pedidos.first()
        if ultimo:
            inicial["telefone"] = ultimo.telefone
            if ultimo.endereco:
                inicial["endereco"] = ultimo.endereco
        form = PedidoForm(initial=inicial)

    hoje = timezone.localdate()
    contexto = {
        "form": form,
        "linhas": linhas,
        "subtotal": subtotal,
        "taxa_entrega": taxa_entrega_aplicavel,
        "frete_gratis": frete_gratis,
        "subtotal_js": str(subtotal),
        "taxa_js": str(taxa_entrega_aplicavel),
        "slots_hoje": horarios_disponiveis_para_data(hoje),
    }
    return render(request, "loja/checkout.html", contexto)


@login_required
def meus_pedidos(request):
    pedidos = request.user.pedidos.prefetch_related("itens__produto")
    return render(request, "loja/pedidos.html", {"pedidos": pedidos})


def _passos(pedido):
    """Estado de cada etapa do acompanhamento: feito, atual ou pendente."""
    if pedido.status == Pedido.Status.CANCELADO:
        return []
    codigos = [codigo for codigo, _ in PASSOS_ACOMPANHAMENTO]
    atual = codigos.index(pedido.status)
    passos = []
    for indice, (codigo, nome) in enumerate(PASSOS_ACOMPANHAMENTO):
        estado = "feito" if indice < atual else "atual" if indice == atual else ""
        passos.append({"codigo": codigo, "nome": nome, "estado": estado})
    return passos


@login_required
def pedido_detalhe(request, pk):
    consulta = Pedido.objects.prefetch_related("itens__produto")
    if not request.user.is_staff:
        consulta = consulta.filter(cliente=request.user)
    pedido = get_object_or_404(consulta, pk=pk)
    return render(request, "loja/pedido_detalhe.html", {"pedido": pedido, "passos": _passos(pedido)})


@login_required
@require_POST
def pedido_cancelar(request, pk):
    consulta = Pedido.objects.prefetch_related("itens")
    if not request.user.is_staff:
        consulta = consulta.filter(cliente=request.user)
    pedido = get_object_or_404(consulta, pk=pk)

    if not pedido.pode_cancelar:
        messages.warning(request, "Este pedido já entrou em preparo e não pode mais ser cancelado.")
        return redirect("pedido_detalhe", pk=pedido.pk)

    with transaction.atomic():
        pedido_travado = Pedido.objects.select_for_update().get(pk=pedido.pk)
        if pedido_travado.status == Pedido.Status.RECEBIDO:
            for item in pedido_travado.itens.all():
                Produto.objects.filter(pk=item.produto_id).update(estoque=F("estoque") + item.quantidade)
            pedido_travado.status = Pedido.Status.CANCELADO
            pedido_travado.save(update_fields=["status"])

    messages.info(request, f"Pedido {pedido.codigo_retirada} cancelado e estoque devolvido.")
    return redirect("pedido_detalhe", pk=pedido.pk)


# --- Conta e contato --------------------------------------------------------
def cadastro(request):
    if request.user.is_authenticated:
        return redirect("home")
    form = CadastroForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        usuario = form.save()
        login(request, usuario)
        messages.success(request, f"Bem-vindo(a), {usuario.first_name}! Sua conta foi criada.")
        return redirect("cardapio")
    return render(request, "loja/cadastro.html", {"form": form})


def contato(request):
    inicial = {}
    if request.user.is_authenticated and request.method == "GET":
        inicial = {
            "nome": request.user.get_full_name() or request.user.username,
            "email": request.user.email,
        }
    form = ContatoForm(request.POST or None, initial=inicial)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Mensagem enviada! A equipe da padaria responderá em breve.")
        return redirect("contato")
    return render(request, "loja/contato.html", {"form": form})


# --- Painel da equipe / diretoria -------------------------------------------
@staff_member_required
def painel(request):
    hoje = timezone.localdate()
    status_filtro = request.GET.get("status", "").strip().upper()
    pedidos_ativos = list(
        Pedido.objects.filter(retirada_em__date=hoje)
        .exclude(status=Pedido.Status.CANCELADO)
        .select_related("cliente")
        .prefetch_related("itens__produto__categoria")
        .order_by("retirada_em")
    )
    itens = [item for pedido in pedidos_ativos for item in pedido.itens.all()]
    fila_completa = [p for p in pedidos_ativos if p.status != Pedido.Status.ENTREGUE]
    if status_filtro in Pedido.Status.values:
        fila_exibida = [p for p in pedidos_ativos if p.status == status_filtro]
    else:
        fila_exibida = fila_completa

    total_pedidos = len(pedidos_ativos)
    faturamento = sum((p.total for p in pedidos_ativos), Decimal("0.00"))
    ticket_medio = (faturamento / total_pedidos) if total_pedidos else Decimal("0.00")

    contexto = {
        "fila": fila_exibida,
        "total_na_fila": len(fila_completa),
        "em_preparo": sum(1 for p in fila_completa if p.status == Pedido.Status.PREPARO),
        "prontos": sum(1 for p in fila_completa if p.status == Pedido.Status.PRONTO),
        "entregues": total_pedidos - len(fila_completa),
        "faturamento": faturamento,
        "ticket_medio": ticket_medio,
        "mensagens_nao_lidas": Mensagem.objects.filter(lida=False).count(),
        "ranking": ranking_mais_vendidos(itens),
        "por_horario": pedidos_por_horario(pedidos_ativos),
        "por_horario_detalhado": pedidos_por_horario_detalhado(pedidos_ativos),
        "categorias_vendidas": sorted(categorias_vendidas(itens)),
        "produtos_controle": Produto.objects.select_related("categoria").order_by("estoque", "nome")[:10],
        "status_filtro": status_filtro,
        "fornada": proxima_fornada(),
        "hoje": hoje,
    }
    return render(request, "loja/painel.html", contexto)


# --- API JSON (Web Services RESTful, JSON e XMLHttpRequest) ------------------
def _produto_json(produto):
    return {
        "id": produto.pk,
        "nome": produto.nome,
        "descricao": produto.descricao,
        "preco": str(produto.preco),
        "unidade": produto.get_unidade_display(),
        "categoria": produto.categoria.nome,
        "categoria_slug": produto.categoria.slug,
        "emoji": produto.emoji,
        "imagem": produto.url_imagem,
        "estoque": produto.estoque,
        "esgotado": produto.esgotado,
        "url": reverse("produto_detalhe", args=[produto.pk]),
        "adicionar_url": reverse("carrinho_adicionar", args=[produto.pk]),
    }


@require_GET
def api_produtos(request):
    """GET /api/produtos/?q=pão&categoria=paes  ->  {"total": 2, "produtos": [...]}"""
    produtos = _filtrar_produtos(request.GET.get("q", "").strip(), request.GET.get("categoria", ""))
    dados = [_produto_json(p) for p in produtos]
    return JsonResponse({"total": len(dados), "produtos": dados})


@require_GET
def api_horarios(request):
    """GET /api/horarios/?data=YYYY-MM-DD  ->  vagas disponíveis por faixa."""
    bruto = request.GET.get("data", "")
    try:
        data_ref = date.fromisoformat(bruto) if bruto else timezone.localdate()
    except ValueError:
        return JsonResponse({"erro": "Data inválida."}, status=400)
    return JsonResponse({
        "data": data_ref.isoformat(),
        "horarios": horarios_disponiveis_para_data(data_ref),
    })


def _pedido_json(pedido):
    return {
        "id": pedido.pk,
        "codigo": pedido.codigo_retirada,
        "status": pedido.status,
        "status_texto": pedido.get_status_display(),
        "retirada_em": timezone.localtime(pedido.retirada_em).isoformat(),
        "total": str(pedido.total),
    }


@require_GET
def api_pedido(request, pk):
    """GET /api/pedidos/<id>/  ->  situação do pedido (dono do pedido ou equipe)."""
    if not request.user.is_authenticated:
        return JsonResponse({"erro": "Faça login para consultar o pedido."}, status=401)
    consulta = Pedido.objects.all() if request.user.is_staff else Pedido.objects.filter(cliente=request.user)
    return JsonResponse(_pedido_json(get_object_or_404(consulta, pk=pk)))


@require_POST
def api_pedido_status(request, pk):
    """POST /api/pedidos/<id>/status/  corpo: {"status": "PREPARO"}  (somente equipe)."""
    if not request.user.is_staff:
        return JsonResponse({"erro": "Sem permissão."}, status=403)
    try:
        corpo = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return JsonResponse({"erro": "JSON inválido."}, status=400)
    novo_status = corpo.get("status")
    if novo_status not in Pedido.Status.values:
        return JsonResponse({"erro": "Status inválido."}, status=400)

    with transaction.atomic():
        pedido = get_object_or_404(Pedido.objects.select_for_update(), pk=pk)
        status_anterior = pedido.status
        if novo_status == Pedido.Status.CANCELADO and status_anterior != Pedido.Status.CANCELADO:
            for item in pedido.itens.all():
                Produto.objects.filter(pk=item.produto_id).update(estoque=F("estoque") + item.quantidade)
        pedido.status = novo_status
        pedido.save(update_fields=["status"])
    return JsonResponse(_pedido_json(pedido))


@require_POST
def api_produto_estoque(request, pk):
    """POST /api/produtos/<id>/estoque/  ->  controle rápido de estoque/fornada pela equipe."""
    if not request.user.is_staff:
        return JsonResponse({"erro": "Sem permissão."}, status=403)
    try:
        corpo = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return JsonResponse({"erro": "JSON inválido."}, status=400)

    produto = get_object_or_404(Produto, pk=pk)
    acao = corpo.get("acao")
    if acao == "repor":
        qtd = max(1, _inteiro(corpo.get("quantidade", 10), 10))
        produto.estoque += qtd
        produto.disponivel = True
        produto.save(update_fields=["estoque", "disponivel"])
    elif acao == "alternar":
        produto.disponivel = not produto.disponivel
        produto.save(update_fields=["disponivel"])
    else:
        return JsonResponse({"erro": "Ação inválida."}, status=400)

    return JsonResponse({
        "id": produto.pk,
        "estoque": produto.estoque,
        "disponivel": produto.disponivel,
        "esgotado": produto.esgotado,
    })
