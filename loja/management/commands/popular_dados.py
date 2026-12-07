"""Comando: python manage.py popular_dados  ->  cadastra o cardápio e dados iniciais de demonstração."""
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from loja.models import Categoria, ItemPedido, Mensagem, Pedido, Produto

CATEGORIAS = [
    ("paes", "Pães", "Fornadas artesanais quentinhas ao longo do dia.", 1),
    ("salgados", "Salgados", "Assados e fritos preparados na hora com recheio generoso.", 2),
    ("doces", "Doces e bolos", "Receitas caseiras de confeitaria para acompanhar o café.", 3),
    ("lanches", "Lanches", "Na chapa na hora, crocantes e servidos quentes.", 4),
    ("bebidas", "Bebidas", "Cafés moídos na região, sucos naturais e vitaminas.", 5),
]

# (categoria, nome, descrição, preço, unidade, emoji, destaque, imagem_estatica, estoque)
PRODUTOS = [
    ("paes", "Pão francês", "Casca crocante e miolo macio, saindo do forno em fornadas programadas.", "0.80", "un", "🥖", True, "produtos/pao-frances.svg", 120),
    ("paes", "Pão de queijo", "Receita mineira com queijo curado, bem douradinho e macio por dentro.", "3.50", "un", "🧀", True, "produtos/pao-queijo.svg", 60),
    ("paes", "Pão de forma integral", "Fatiado, com grãos e sementes selecionadas. Assado diariamente.", "12.90", "un", "🍞", False, "produtos/pao-integral.svg", 25),
    ("paes", "Baguete artesanal", "Fermentação lenta, casca dourada e miolo aerado para sanduíches.", "6.50", "un", "🥖", False, "produtos/baguete.svg", 30),
    ("salgados", "Coxinha de frango", "Massa leve de batata e recheio cremoso de frango desfiado com catupiry.", "7.50", "un", "🍗", True, "produtos/coxinha.svg", 40),
    ("salgados", "Empada de palmito", "Massa podre que desmancha na boca com recheio cremoso de palmito.", "6.90", "un", "🥧", False, "produtos/empada.svg", 30),
    ("salgados", "Pastel de forno de carne", "Assado no forno, dourado e recheado com carne moída temperada.", "7.00", "un", "🥟", False, "produtos/pastel-forno.svg", 35),
    ("salgados", "Esfiha de carne", "Massa fofinha aberta à mão com carne temperada, tomate e limão.", "5.50", "un", "🥙", False, "produtos/esfiha.svg", 45),
    ("doces", "Bolo de cenoura com chocolate", "Massa fofinha com cobertura generosa de brigadeiro cremoso.", "8.00", "fatia", "🍰", True, "produtos/bolo-cenoura.svg", 24),
    ("doces", "Sonho de creme", "Massa macia polvilhada com açúcar e recheio de creme de baunilha.", "6.50", "un", "🍩", False, "produtos/sonho.svg", 25),
    ("doces", "Croissant de chocolate", "Massa folhada amanteigada com barra de chocolate meio amargo.", "8.50", "un", "🥐", True, "produtos/croissant.svg", 30),
    ("doces", "Brigadeiro gourmet", "Chocolate meio amargo belga envolvido em granulado crocante.", "3.00", "un", "🍫", False, "produtos/brigadeiro.svg", 50),
    ("lanches", "Misto quente", "Pão de forma dourado na chapa com queijo muçarela derretido e presunto.", "9.00", "un", "🥪", False, "produtos/misto-quente.svg", 30),
    ("lanches", "Pão na chapa", "Pão francês quentinho aberto na chapa com manteiga de primeira.", "5.50", "un", "🥖", False, "produtos/pao-chapa.svg", 45),
    ("bebidas", "Café coado", "Grãos selecionados moídos e coados na hora, aroma intenso.", "4.00", "copo", "☕", False, "produtos/cafe.svg", 60),
    ("bebidas", "Suco de laranja natural", "Espremido na hora com laranjas doces, sem adição de açúcar.", "8.00", "copo", "🍊", False, "produtos/suco-laranja.svg", 35),
    ("bebidas", "Vitamina de banana", "Banana prata batida com leite gelado e aveia em flocos.", "9.00", "copo", "🥛", False, "produtos/vitamina.svg", 25),
]


class Command(BaseCommand):
    help = "Cadastra categorias, produtos com ilustrações e opcionalmente dados de exemplo (--demo)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--demo",
            action="store_true",
            help="Cria também usuários (Maria diretora e cliente) e pedidos de demonstração.",
        )

    def handle(self, *args, **options):
        for slug, nome, descricao, ordem in CATEGORIAS:
            Categoria.objects.update_or_create(
                slug=slug,
                defaults={"nome": nome, "descricao": descricao, "ordem": ordem},
            )

        for slug, nome, descricao, preco, unidade, emoji, destaque, imagem_estatica, estoque in PRODUTOS:
            Produto.objects.update_or_create(
                nome=nome,
                defaults={
                    "categoria": Categoria.objects.get(slug=slug),
                    "descricao": descricao,
                    "preco": Decimal(preco),
                    "unidade": unidade,
                    "emoji": emoji,
                    "destaque": destaque,
                    "imagem_estatica": imagem_estatica,
                    "estoque": estoque,
                    "disponivel": True,
                },
            )

        if options.get("demo"):
            self._criar_demo()

        self.stdout.write(
            self.style.SUCCESS(
                f"Cardápio pronto: {Categoria.objects.count()} categorias e {Produto.objects.count()} produtos."
            )
        )

    def _criar_demo(self):
        Usuario = get_user_model()
        maria, created_m = Usuario.objects.get_or_create(
            username="maria",
            defaults={
                "first_name": "Maria",
                "last_name": "Diretora",
                "email": "maria@docetrigo.com.br",
                "is_staff": True,
                "is_superuser": True,
            },
        )
        if created_m:
            maria.set_password("padaria2026")
            maria.save()

        cliente, created_c = Usuario.objects.get_or_create(
            username="joao",
            defaults={
                "first_name": "João",
                "last_name": "Silva",
                "email": "joao@exemplo.com",
            },
        )
        if created_c:
            cliente.set_password("cliente2026")
            cliente.save()

        if not Pedido.objects.exists():
            agora = timezone.localtime(timezone.now())
            if agora.hour >= 17:
                h1 = agora.replace(hour=17, minute=30, second=0, microsecond=0)
                h2 = agora.replace(hour=18, minute=30, second=0, microsecond=0)
                h3 = agora.replace(hour=19, minute=0, second=0, microsecond=0)
            else:
                base_hoje = agora.replace(minute=0, second=0, microsecond=0)
                h1 = base_hoje + timedelta(hours=1)
                h2 = base_hoje + timedelta(hours=2)
                h3 = base_hoje + timedelta(hours=3)
            pao = Produto.objects.get(nome="Pão francês")
            queijo = Produto.objects.get(nome="Pão de queijo")
            coxinha = Produto.objects.get(nome="Coxinha de frango")
            bolo = Produto.objects.get(nome="Bolo de cenoura com chocolate")
            cafe = Produto.objects.get(nome="Café coado")

            exemplos = [
                (
                    Pedido.Tipo.RETIRADA,
                    Pedido.Status.PRONTO,
                    Pedido.Pagamento.PIX,
                    h1,
                    "",
                    [(pao, 10), (queijo, 4)],
                ),
                (
                    Pedido.Tipo.ENTREGA,
                    Pedido.Status.PREPARO,
                    Pedido.Pagamento.CARTAO,
                    h2,
                    "SQS 308 Bloco B, Apto 204",
                    [(coxinha, 2), (bolo, 2), (cafe, 2)],
                ),
                (
                    Pedido.Tipo.RETIRADA,
                    Pedido.Status.RECEBIDO,
                    Pedido.Pagamento.DINHEIRO,
                    h3,
                    "",
                    [(pao, 6), (bolo, 1)],
                ),
            ]
            for tipo, status, pagamento, retirada, endereco, itens in exemplos:
                taxa = Decimal("5.00") if tipo == Pedido.Tipo.ENTREGA else Decimal("0.00")
                subtotal = sum((prod.preco * qtd for prod, qtd in itens), Decimal("0.00"))
                pedido = Pedido.objects.create(
                    cliente=cliente,
                    tipo=tipo,
                    status=status,
                    pagamento=pagamento,
                    retirada_em=retirada,
                    telefone="(61) 99876-5432",
                    endereco=endereco,
                    taxa_entrega=taxa,
                    total=subtotal + taxa,
                )
                ItemPedido.objects.bulk_create([
                    ItemPedido(pedido=pedido, produto=prod, quantidade=qtd, preco_unitario=prod.preco)
                    for prod, qtd in itens
                ])

        if not Mensagem.objects.exists():
            Mensagem.objects.create(
                nome="Carla Mendes",
                email="carla@exemplo.com",
                assunto="Encomenda para café da manhã corporativo",
                texto="Olá Maria! Gostaria de encomendar 60 pães de queijo e 30 coxinhas para sexta às 08h30.",
            )
