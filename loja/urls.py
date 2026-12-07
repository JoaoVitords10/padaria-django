"""Rotas da aplicação: cada path() liga uma URL a uma view."""
from django.contrib.auth import views as auth_views
from django.urls import path

from . import views
from .forms import LoginForm

urlpatterns = [
    path("", views.home, name="home"),
    path("cardapio/", views.cardapio, name="cardapio"),
    path("produto/<int:pk>/", views.produto_detalhe, name="produto_detalhe"),
    # carrinho e pedido
    path("carrinho/", views.carrinho_ver, name="carrinho"),
    path("carrinho/adicionar/<int:pk>/", views.carrinho_adicionar, name="carrinho_adicionar"),
    path("carrinho/atualizar/<int:pk>/", views.carrinho_atualizar, name="carrinho_atualizar"),
    path("carrinho/remover/<int:pk>/", views.carrinho_remover, name="carrinho_remover"),
    path("finalizar/", views.checkout, name="checkout"),
    path("pedidos/", views.meus_pedidos, name="meus_pedidos"),
    path("pedidos/<int:pk>/", views.pedido_detalhe, name="pedido_detalhe"),
    path("pedidos/<int:pk>/cancelar/", views.pedido_cancelar, name="pedido_cancelar"),
    # conta do cliente
    path("cadastro/", views.cadastro, name="cadastro"),
    path(
        "entrar/",
        auth_views.LoginView.as_view(
            template_name="loja/login.html",
            authentication_form=LoginForm,
            redirect_authenticated_user=True,
        ),
        name="login",
    ),
    path("sair/", auth_views.LogoutView.as_view(), name="logout"),
    path("contato/", views.contato, name="contato"),
    # painel da equipe / diretoria
    path("painel/", views.painel, name="painel"),
    # API JSON (REST simples)
    path("api/produtos/", views.api_produtos, name="api_produtos"),
    path("api/produtos/<int:pk>/estoque/", views.api_produto_estoque, name="api_produto_estoque"),
    path("api/horarios/", views.api_horarios, name="api_horarios"),
    path("api/pedidos/<int:pk>/", views.api_pedido, name="api_pedido"),
    path("api/pedidos/<int:pk>/status/", views.api_pedido_status, name="api_pedido_status"),
]
