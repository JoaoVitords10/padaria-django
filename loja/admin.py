"""Django Admin: painel administrativo gerado automaticamente a partir dos models."""
from django.contrib import admin

from .models import Categoria, ItemPedido, Mensagem, Pedido, Produto


@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    list_display = ("nome", "slug", "ordem")
    list_editable = ("ordem",)
    prepopulated_fields = {"slug": ("nome",)}


@admin.register(Produto)
class ProdutoAdmin(admin.ModelAdmin):
    list_display = ("nome", "categoria", "preco", "unidade", "estoque", "disponivel", "destaque")
    list_editable = ("preco", "estoque", "disponivel", "destaque")
    list_filter = ("categoria", "disponivel", "destaque")
    search_fields = ("nome", "descricao")
    actions = ["marcar_indisponivel", "marcar_disponivel", "repor_estoque"]

    @admin.action(description="Marcar produtos selecionados como indisponíveis")
    def marcar_indisponivel(self, request, queryset):
        self.message_user(request, f"{queryset.update(disponivel=False)} produto(s) indisponível(is).")

    @admin.action(description="Marcar produtos selecionados como disponíveis")
    def marcar_disponivel(self, request, queryset):
        self.message_user(request, f"{queryset.update(disponivel=True)} produto(s) disponível(is).")

    @admin.action(description="Repor estoque para 40 unidades")
    def repor_estoque(self, request, queryset):
        self.message_user(request, f"{queryset.update(estoque=40, disponivel=True)} produto(s) repostos.")


class ItemPedidoInline(admin.TabularInline):
    model = ItemPedido
    extra = 0
    autocomplete_fields = ["produto"]


def _mudar_status(modeladmin, request, queryset, status, texto):
    quantidade = queryset.update(status=status)
    modeladmin.message_user(request, f"{quantidade} pedido(s) marcado(s) como {texto}.")


@admin.register(Pedido)
class PedidoAdmin(admin.ModelAdmin):
    list_display = ("codigo_retirada", "cliente", "tipo", "pagamento", "retirada_em", "status", "total")
    list_editable = ("status",)
    list_filter = ("status", "tipo", "pagamento")
    search_fields = ("codigo_retirada", "cliente__username", "cliente__first_name", "telefone")
    date_hierarchy = "retirada_em"
    readonly_fields = ("codigo_retirada", "criado_em")
    inlines = [ItemPedidoInline]
    actions = ["em_preparo", "pronto", "entregue"]

    @admin.action(description="Marcar como Em preparo")
    def em_preparo(self, request, queryset):
        _mudar_status(self, request, queryset, Pedido.Status.PREPARO, "em preparo")

    @admin.action(description="Marcar como Pronto")
    def pronto(self, request, queryset):
        _mudar_status(self, request, queryset, Pedido.Status.PRONTO, "pronto")

    @admin.action(description="Marcar como Entregue")
    def entregue(self, request, queryset):
        _mudar_status(self, request, queryset, Pedido.Status.ENTREGUE, "entregue")

    def save_related(self, request, form, formsets, change):
        """Depois de salvar os itens, recalcula o total do pedido."""
        super().save_related(request, form, formsets, change)
        pedido = form.instance
        pedido.recalcular_total()
        pedido.save(update_fields=["total"])


@admin.register(Mensagem)
class MensagemAdmin(admin.ModelAdmin):
    list_display = ("assunto", "nome", "email", "criado_em", "lida")
    list_filter = ("lida",)
    search_fields = ("nome", "email", "assunto", "texto")
    actions = ["marcar_lidas"]

    @admin.action(description="Marcar mensagens como lidas")
    def marcar_lidas(self, request, queryset):
        self.message_user(request, f"{queryset.update(lida=True)} mensagem(ns) marcada(s) como lida(s).")
