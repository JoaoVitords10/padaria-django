"""Modelos (camada M do padrão MTV): cada classe vira uma tabela no banco."""
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.templatetags.static import static


class Categoria(models.Model):
    nome = models.CharField(max_length=60, unique=True)
    slug = models.SlugField(max_length=70, unique=True, help_text="Usado na URL. Ex.: paes")
    descricao = models.CharField("descrição curta", max_length=160, blank=True)
    ordem = models.PositiveSmallIntegerField(default=0, help_text="Menor número aparece primeiro.")

    class Meta:
        ordering = ["ordem", "nome"]
        verbose_name = "categoria"
        verbose_name_plural = "categorias"

    def __str__(self):
        return self.nome


class Produto(models.Model):
    class Unidade(models.TextChoices):
        UNIDADE = "un", "unidade"
        FATIA = "fatia", "fatia"
        COPO = "copo", "copo"
        QUILO = "kg", "quilo"

    categoria = models.ForeignKey(Categoria, on_delete=models.PROTECT, related_name="produtos")
    nome = models.CharField(max_length=100)
    descricao = models.TextField("descrição", blank=True)
    preco = models.DecimalField(
        "preço (R$)",
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    unidade = models.CharField(max_length=10, choices=Unidade.choices, default=Unidade.UNIDADE)
    emoji = models.CharField(max_length=8, default="🍞", help_text="Exibido quando o produto não tem foto.")
    imagem = models.ImageField("foto", upload_to="produtos/", blank=True)
    imagem_estatica = models.CharField(
        "imagem padrão",
        max_length=120,
        blank=True,
        help_text="Arquivo em static/loja/img/ usado quando não há upload no Admin.",
    )
    estoque = models.PositiveIntegerField(
        "estoque do dia",
        default=40,
        help_text="Quantidade disponível para pedidos hoje.",
    )
    disponivel = models.BooleanField("disponível", default=True)
    destaque = models.BooleanField("destaque na página inicial", default=False)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["categoria__ordem", "nome"]
        verbose_name = "produto"
        verbose_name_plural = "produtos"

    def __str__(self):
        return self.nome

    @property
    def url_imagem(self):
        """Retorna a URL da foto enviada no Admin ou da imagem padrão estática."""
        if self.imagem:
            return self.imagem.url
        if self.imagem_estatica:
            return static(f"loja/img/{self.imagem_estatica}")
        return ""

    @property
    def esgotado(self):
        return not self.disponivel or self.estoque == 0


class Pedido(models.Model):
    class Tipo(models.TextChoices):
        RETIRADA = "RETIRADA", "Retirar na padaria (sem fila)"
        ENTREGA = "ENTREGA", "Receber em casa (delivery)"

    class Status(models.TextChoices):
        RECEBIDO = "RECEBIDO", "Recebido"
        PREPARO = "PREPARO", "Em preparo"
        PRONTO = "PRONTO", "Pronto"
        ENTREGUE = "ENTREGUE", "Entregue"
        CANCELADO = "CANCELADO", "Cancelado"

    class Pagamento(models.TextChoices):
        PIX = "PIX", "Pix (na retirada ou entrega)"
        CARTAO = "CARTAO", "Cartão (crédito ou débito)"
        DINHEIRO = "DINHEIRO", "Dinheiro"

    cliente = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="pedidos")
    codigo_retirada = models.CharField("código", max_length=12, blank=True, db_index=True)
    tipo = models.CharField(max_length=10, choices=Tipo.choices, default=Tipo.RETIRADA)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.RECEBIDO, db_index=True)
    pagamento = models.CharField(
        "forma de pagamento",
        max_length=10,
        choices=Pagamento.choices,
        default=Pagamento.PIX,
    )
    troco_para = models.DecimalField(
        "troco para (R$)",
        max_digits=8,
        decimal_places=2,
        null=True,
        blank=True,
    )
    retirada_em = models.DateTimeField("horário agendado")
    telefone = models.CharField(max_length=20)
    endereco = models.CharField("endereço de entrega", max_length=200, blank=True)
    observacoes = models.TextField("observações", blank=True)
    taxa_entrega = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("0.00"))
    total = models.DecimalField(max_digits=9, decimal_places=2, default=Decimal("0.00"))
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-criado_em"]
        verbose_name = "pedido"
        verbose_name_plural = "pedidos"

    def __str__(self):
        codigo = self.codigo_retirada or f"#{self.pk}"
        return f"Pedido {codigo} — {self.cliente}"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if not self.codigo_retirada and self.pk:
            self.codigo_retirada = f"DT-{self.pk:04d}"
            super().save(update_fields=["codigo_retirada"])

    @property
    def subtotal(self):
        return self.total - self.taxa_entrega

    @property
    def em_andamento(self):
        return self.status in (self.Status.RECEBIDO, self.Status.PREPARO, self.Status.PRONTO)

    @property
    def pode_cancelar(self):
        return self.status == self.Status.RECEBIDO

    def recalcular_total(self):
        soma = sum((item.subtotal for item in self.itens.all()), Decimal("0.00"))
        self.total = soma + self.taxa_entrega


class ItemPedido(models.Model):
    pedido = models.ForeignKey(Pedido, on_delete=models.CASCADE, related_name="itens")
    produto = models.ForeignKey(Produto, on_delete=models.PROTECT, related_name="itens_pedido")
    quantidade = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1)])
    preco_unitario = models.DecimalField("preço unitário (R$)", max_digits=8, decimal_places=2)

    class Meta:
        verbose_name = "item do pedido"
        verbose_name_plural = "itens do pedido"

    def __str__(self):
        return f"{self.quantidade}× {self.produto}"

    @property
    def subtotal(self):
        return self.preco_unitario * self.quantidade


class Mensagem(models.Model):
    """Mensagens enviadas pelo formulário 'Fale conosco'."""

    nome = models.CharField(max_length=80)
    email = models.EmailField("e-mail")
    assunto = models.CharField(max_length=120)
    texto = models.TextField("mensagem")
    criado_em = models.DateTimeField(auto_now_add=True)
    lida = models.BooleanField(default=False)

    class Meta:
        ordering = ["-criado_em"]
        verbose_name = "mensagem"
        verbose_name_plural = "mensagens"

    def __str__(self):
        return f"{self.assunto} — {self.nome}"
