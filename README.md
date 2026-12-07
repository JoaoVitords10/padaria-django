# Padaria Doce Trigo — Sistema Web de Pedidos e Gestão (Django)

Projeto da disciplina **Construção de Backend (IESB)** — *Desenvolvimento de aplicação Web utilizando o framework Django (padrão MTV)*.

O sistema foi projetado para resolver os problemas reais enfrentados pela diretora **Maria** na gestão da padaria: **filas longas no balcão**, **necessidade de deslocamento do cliente**, **controle de qualidade/fornadas** e **visibilidade operacional** para evitar rupturas de estoque e perda de faturamento.

![Página inicial da Padaria Doce Trigo](docs/screenshots/01_home.png)

## Soluções implementadas para o negócio

| Problema identificado | Solução no sistema |
|---|---|
| **Filas longas no balcão** | Agendamento por faixa de 30 minutos com **limite de 8 vagas por horário** (`CAPACIDADE_POR_HORARIO`) e emissão do **Código de Retirada Expressa** (`DT-XXXX`). |
| **Clientes tendo que se deslocar** | Cardápio on-line com busca ao vivo, carrinho persistente na sessão e opção de **delivery** com **frete grátis** a partir de R$ 60,00. |
| **Qualidade e frescor do pão** | Cronograma de **fornadas de pão francês quentinho** exibido na vitrine e sinalizado com 🔥 nos horários de retirada. |
| **Controle de estoque e gestão** | Baixa atômica de estoque (`select_for_update`), estorno automático em cancelamentos e **Painel da Diretoria** (`/painel/`) com KPIs, demanda por horário e reposição rápida. |

## Funcionalidades

| Para o cliente | Para a diretoria e equipe (`is_staff`) |
|---|---|
| Cardápio ilustrado com busca ao vivo (API JSON + `XMLHttpRequest`) | **Painel do dia** (`/painel/`) com 6 indicadores gerenciais e filtro por status |
| Carrinho na sessão com barra de progresso para entrega grátis | **Fila por horário** com atualização instantânea de status e cancelamento |
| Cadastro, login e preenchimento automático de telefone/endereço | **Gráfico de demanda por horário** e ranking dos 5 produtos mais vendidos |
| Agendamento sem fila ou delivery com Pix, Cartão ou Dinheiro (com troco) | **Controle rápido de estoque** (`+10 un.` e pausar/ativar item via API) |
| Código expresso `DT-XXXX`, acompanhamento em tempo real (15 s) e cancelamento | **Django Admin** completo em `/admin/` com ações em lote |

## Tecnologias

- **Python 3.12+** e **Django 5.2 (LTS)**
- **SQLite** (padrão, zero configuração) com suporte pronto para **PostgreSQL** e **MySQL** via variáveis de ambiente
- **Pillow** para upload de imagens no Admin + ilustrações vetoriais (`SVG`) nativas
- **HTML5 semântico, CSS3 responsivo e JavaScript puro** (`XMLHttpRequest` + API JSON)

## Como executar localmente

```bash
# 1) Clonar o repositório e entrar na pasta
git clone https://github.com/JoaoVitords10/padaria-django.git
cd padaria-django

# 2) Criar e ativar o ambiente virtual
python -m venv .venv
.venv\Scripts\activate            # Windows (PowerShell/CMD)
# source .venv/bin/activate       # Linux / macOS

# 3) Instalar dependências
pip install -r requirements.txt

# 4) Aplicar migrações e carregar o cardápio + dados de demonstração
python manage.py migrate
python manage.py popular_dados --demo

# 5) Iniciar o servidor de desenvolvimento
python manage.py runserver
```

### Acessos de demonstração (`--demo`)

- **Site**: <http://127.0.0.1:8000/>
- **Painel da Diretoria / Equipe**: <http://127.0.0.1:8000/painel/>
- **Django Admin**: <http://127.0.0.1:8000/admin/>
- **Usuária Diretora (`is_staff`)**: usuário `maria` · senha `padaria2026`
- **Usuário Cliente**: usuário `joao` · senha `cliente2026`

## Testes automatizados

```bash
python manage.py test -v 2
```

A suíte conta com **14 testes automatizados** cobrindo vitrine, API JSON de produtos e horários, sessão de carrinho e AJAX, reserva com limite de vagas, baixa/estorno de estoque atômico, frete grátis, cancelamento e permissões do painel da equipe.

## Rotas principais

| URL | Descrição |
|---|---|
| `/` | Página inicial (vitrine, próxima fornada e vagas do dia) |
| `/cardapio/` | Cardápio com busca ao vivo e filtro por categoria |
| `/produto/<id>/` | Detalhe do produto, estoque do dia e recomendações |
| `/carrinho/` · `/finalizar/` | Carrinho e agendamento/pagamento (login obrigatório no checkout) |
| `/pedidos/` · `/pedidos/<id>/` | Histórico, código expresso e acompanhamento em tempo real |
| `/pedidos/<id>/cancelar/` | Cancelamento pelo cliente (enquanto `Recebido`) com estorno de estoque |
| `/cadastro/` · `/entrar/` · `/sair/` | Autenticação do cliente |
| `/contato/` | Formulário "Fale com a padaria" |
| `/painel/` | Painel da Diretoria e Equipe (`is_staff`) |
| `GET /api/produtos/?q=&categoria=` | Lista de produtos em JSON |
| `GET /api/horarios/?data=YYYY-MM-DD` | Vagas restantes por faixa de horário |
| `GET /api/pedidos/<id>/` | Situação do pedido em JSON |
| `POST /api/pedidos/<id>/status/` | Atualiza situação do pedido (`is_staff`) |
| `POST /api/produtos/<id>/estoque/` | Repõe estoque ou alterna disponibilidade (`is_staff`) |

## Documentação e Relatório Ilustrado

O tutorial completo passo a passo com prints de todas as telas e explicações técnicas está disponível em:

- Markdown: [docs/RELATORIO_TUTORIAL.md](docs/RELATORIO_TUTORIAL.md)
- PDF pronto para entrega: [docs/Relatorio_Padaria_Django.pdf](docs/Relatorio_Padaria_Django.pdf)
