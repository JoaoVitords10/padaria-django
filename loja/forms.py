"""Formulários (Django Forms): validação e renderização dos campos."""
from datetime import datetime, time, timedelta

from django import forms
from django.conf import settings
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User
from django.utils import timezone

from .models import Mensagem, Pedido
from .services import horarios_base, vagas_por_horario


def horarios_disponiveis():
    """Gera pares (valor, rótulo) com os horários de retirada configurados."""
    return [(h, h) for h in horarios_base()]


class SemSufixo:
    """Remove o ':' que o Django coloca depois do rótulo dos campos."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("label_suffix", "")
        super().__init__(*args, **kwargs)


class LoginForm(SemSufixo, AuthenticationForm):
    pass


class CadastroForm(SemSufixo, UserCreationForm):
    first_name = forms.CharField(label="Nome", max_length=60)
    email = forms.EmailField(label="E-mail")

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("first_name", "email", "username")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].help_text = "Será usado para entrar no site."
        self.fields["password1"].help_text = "Use pelo menos 8 caracteres, misturando letras e números."
        self.fields["password2"].help_text = "Repita a senha para confirmar."

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Já existe uma conta com este e-mail.")
        return email


class PedidoForm(SemSufixo, forms.Form):
    """Dados do pedido: recebimento, agendamento sem fila, pagamento e contato."""

    tipo = forms.ChoiceField(
        label="Como você quer receber?",
        choices=Pedido.Tipo.choices,
        widget=forms.RadioSelect,
        initial=Pedido.Tipo.RETIRADA,
    )
    data = forms.DateField(
        label="Dia",
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
    )
    horario = forms.ChoiceField(label="Horário", choices=horarios_disponiveis)
    pagamento = forms.ChoiceField(
        label="Forma de pagamento",
        choices=Pedido.Pagamento.choices,
        widget=forms.RadioSelect,
        initial=Pedido.Pagamento.PIX,
    )
    troco_para = forms.DecimalField(
        label="Troco para (R$)",
        required=False,
        min_value=1,
        max_digits=8,
        decimal_places=2,
        widget=forms.NumberInput(attrs={"step": "0.50", "placeholder": "Ex.: 50.00 (opcional)"}),
    )
    telefone = forms.CharField(
        label="Telefone / WhatsApp",
        max_length=20,
        widget=forms.TextInput(attrs={"type": "tel", "placeholder": "(61) 99999-9999"}),
    )
    endereco = forms.CharField(
        label="Endereço de entrega",
        max_length=200,
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "Rua, número, complemento e bairro"}),
    )
    observacoes = forms.CharField(
        label="Observações",
        required=False,
        widget=forms.Textarea(attrs={"rows": 3, "placeholder": "Ex.: pão mais moreninho, sem cebola, portão azul…"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        hoje = timezone.localdate()
        self.fields["data"].initial = self.initial.get("data", hoje)
        self.fields["data"].widget.attrs["min"] = hoje.isoformat()

    def clean(self):
        dados = super().clean()
        if dados.get("tipo") == Pedido.Tipo.ENTREGA and not (dados.get("endereco") or "").strip():
            self.add_error("endereco", "Informe o endereço para a entrega.")

        if dados.get("pagamento") != Pedido.Pagamento.DINHEIRO:
            dados["troco_para"] = None

        data, horario = dados.get("data"), dados.get("horario")
        if data and horario:
            hora, minuto = (int(parte) for parte in horario.split(":"))
            momento = timezone.make_aware(datetime.combine(data, time(hora, minuto)))
            limite = timezone.now() + timedelta(minutes=settings.ANTECEDENCIA_MIN)
            if momento < limite:
                self.add_error(
                    "horario",
                    f"Escolha um horário com pelo menos {settings.ANTECEDENCIA_MIN} minutos de antecedência.",
                )
            else:
                vagas = vagas_por_horario(data)
                if vagas.get(horario, 0) <= 0:
                    self.add_error(
                        "horario",
                        "Este horário já atingiu o limite de pedidos para evitar fila. Escolha outro horário.",
                    )
            dados["retirada_em"] = momento
        return dados


class ContatoForm(SemSufixo, forms.ModelForm):
    class Meta:
        model = Mensagem
        fields = ["nome", "email", "assunto", "texto"]
        widgets = {
            "nome": forms.TextInput(attrs={"placeholder": "Seu nome completo"}),
            "email": forms.EmailInput(attrs={"placeholder": "voce@exemplo.com"}),
            "assunto": forms.TextInput(attrs={"placeholder": "Ex.: Encomenda de aniversário, dúvida, sugestão"}),
            "texto": forms.Textarea(attrs={"rows": 5, "placeholder": "Escreva sua mensagem para a equipe da padaria…"}),
        }
