"""Testes automatizados: python manage.py test"""
import json
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Categoria, Pedido, Produto


class BaseTeste(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.categoria = Categoria.objects.create(nome="Pães", slug="paes")
        cls.pao = Produto.objects.create(
            categoria=cls.categoria,
            nome="Pão francês",
            preco=Decimal("0.80"),
            estoque=50,
            destaque=True,
        )
        cls.bolo = Produto.objects.create(
            categoria=cls.categoria,
            nome="Bolo inteiro",
            preco=Decimal("35.00"),
            estoque=10,
        )
        Usuario = get_user_model()
        cls.cliente = Usuario.objects.create_user("ana", password="senha-forte-123", first_name="Ana")
        cls.equipe = Usuario.objects.create_user("bia", password="senha-forte-123", is_staff=True)

    def dados_pedido(self, **extra):
        amanha = timezone.localdate() + timedelta(days=1)
        dados = {
            "tipo": "RETIRADA",
            "data": amanha.isoformat(),
            "horario": "10:00",
            "pagamento": "PIX",
            "troco_para": "",
            "telefone": "61999999999",
            "endereco": "",
            "observacoes": "",
        }
        dados.update(extra)
        return dados

    def pedir(self, produto=None, quantidade=3, **extra):
        alvo = produto or self.pao
        self.client.force_login(self.cliente)
        self.client.post(reverse("carrinho_adicionar", args=[alvo.pk]), {"quantidade": quantidade})
        return self.client.post(reverse("checkout"), self.dados_pedido(**extra))


class VitrineTests(BaseTeste):
    def test_cardapio_lista_produtos(self):
        resposta = self.client.get(reverse("cardapio"))
        self.assertContains(resposta, "Pão francês")

    def test_api_produtos_devolve_json(self):
        resposta = self.client.get(reverse("api_produtos"), {"q": "francês"})
        self.assertEqual(resposta.status_code, 200)
        dados = resposta.json()
        self.assertEqual(dados["total"], 1)
        self.assertEqual(dados["produtos"][0]["nome"], "Pão francês")
        self.assertEqual(dados["produtos"][0]["estoque"], 50)

    def test_api_horarios_devolve_vagas(self):
        amanha = (timezone.localdate() + timedelta(days=1)).isoformat()
        resposta = self.client.get(reverse("api_horarios"), {"data": amanha})
        self.assertEqual(resposta.status_code, 200)
        horarios = resposta.json()["horarios"]
        self.assertTrue(any(h["hora"] == "10:00" and h["vagas"] == settings.CAPACIDADE_POR_HORARIO for h in horarios))


class PedidoTests(BaseTeste):
    def test_adicionar_ao_carrinho_guarda_na_sessao(self):
        self.client.post(reverse("carrinho_adicionar", args=[self.pao.pk]), {"quantidade": 2})
        self.assertEqual(self.client.session["carrinho"], {str(self.pao.pk): 2})

    def test_adicionar_ao_carrinho_via_ajax_retorna_json(self):
        resposta = self.client.post(
            reverse("carrinho_adicionar", args=[self.pao.pk]),
            {"quantidade": 2},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.json()["qtd_carrinho"], 2)

    def test_checkout_exige_login(self):
        resposta = self.client.get(reverse("checkout"))
        self.assertEqual(resposta.status_code, 302)
        self.assertIn(reverse("login"), resposta["Location"])

    def test_checkout_cria_pedido_gera_codigo_e_desconta_estoque(self):
        resposta = self.pedir(quantidade=4)
        pedido = Pedido.objects.get()
        self.assertRedirects(resposta, reverse("pedido_detalhe", args=[pedido.pk]))
        self.assertEqual(pedido.total, Decimal("3.20"))
        self.assertEqual(pedido.codigo_retirada, f"DT-{pedido.pk:04d}")
        self.assertEqual(pedido.itens.count(), 1)
        self.assertEqual(self.client.session["carrinho"], {})
        self.pao.refresh_from_db()
        self.assertEqual(self.pao.estoque, 46)

    def test_entrega_soma_taxa_e_exige_endereco(self):
        self.pedir(tipo="ENTREGA")  # sem endereço: não cria
        self.assertEqual(Pedido.objects.count(), 0)
        self.client.post(reverse("checkout"), self.dados_pedido(tipo="ENTREGA", endereco="Rua A, 10"))
        self.assertEqual(Pedido.objects.get().total, Decimal("7.40"))  # 3 x 0,80 + 5,00

    def test_entrega_gratis_acima_do_minimo(self):
        self.pedir(produto=self.bolo, quantidade=2, tipo="ENTREGA", endereco="Rua B, 20")
        pedido = Pedido.objects.get()
        self.assertEqual(pedido.taxa_entrega, Decimal("0.00"))
        self.assertEqual(pedido.total, Decimal("70.00"))

    def test_limite_de_vagas_por_horario_evita_fila(self):
        for _ in range(settings.CAPACIDADE_POR_HORARIO):
            self.pedir(quantidade=1, horario="11:00")
        self.assertEqual(Pedido.objects.count(), settings.CAPACIDADE_POR_HORARIO)

        # Próximo pedido no mesmo horário deve ser recusado
        self.pedir(quantidade=1, horario="11:00")
        self.assertEqual(Pedido.objects.count(), settings.CAPACIDADE_POR_HORARIO)

    def test_cancelar_pedido_devolve_estoque(self):
        self.pedir(quantidade=5)
        pedido = Pedido.objects.get()
        self.pao.refresh_from_db()
        self.assertEqual(self.pao.estoque, 45)

        resposta = self.client.post(reverse("pedido_cancelar", args=[pedido.pk]))
        self.assertRedirects(resposta, reverse("pedido_detalhe", args=[pedido.pk]))
        pedido.refresh_from_db()
        self.pao.refresh_from_db()
        self.assertEqual(pedido.status, Pedido.Status.CANCELADO)
        self.assertEqual(self.pao.estoque, 50)


class PainelEApiTests(BaseTeste):
    def test_painel_somente_equipe(self):
        self.client.force_login(self.cliente)
        self.assertEqual(self.client.get(reverse("painel")).status_code, 302)
        self.client.force_login(self.equipe)
        self.assertEqual(self.client.get(reverse("painel")).status_code, 200)

    def test_api_muda_status_somente_equipe(self):
        self.pedir()
        pedido = Pedido.objects.get()
        url = reverse("api_pedido_status", args=[pedido.pk])
        corpo = json.dumps({"status": "PREPARO"})

        self.assertEqual(self.client.post(url, corpo, content_type="application/json").status_code, 403)

        self.client.force_login(self.equipe)
        resposta = self.client.post(url, corpo, content_type="application/json")
        self.assertEqual(resposta.status_code, 200)
        pedido.refresh_from_db()
        self.assertEqual(pedido.status, Pedido.Status.PREPARO)

    def test_api_estoque_repor_e_alternar(self):
        url = reverse("api_produto_estoque", args=[self.pao.pk])
        self.client.force_login(self.cliente)
        self.assertEqual(
            self.client.post(url, json.dumps({"acao": "repor"}), content_type="application/json").status_code,
            403,
        )

        self.client.force_login(self.equipe)
        resp = self.client.post(url, json.dumps({"acao": "repor", "quantidade": 10}), content_type="application/json")
        self.assertEqual(resp.status_code, 200)
        self.pao.refresh_from_db()
        self.assertEqual(self.pao.estoque, 60)

        resp2 = self.client.post(url, json.dumps({"acao": "alternar"}), content_type="application/json")
        self.assertEqual(resp2.status_code, 200)
        self.pao.refresh_from_db()
        self.assertFalse(self.pao.disponivel)
