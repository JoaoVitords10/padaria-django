# Relatório Técnico e Tutorial de Desenvolvimento — Padaria Doce Trigo (Django)

**Disciplina:** Construção de Backend (IESB)  
**Tecnologia principal:** Python 3.12 · Django 5.2 (padrão arquitetural MTV — *Model-Template-View*)  
**Projeto:** Sistema Web de Pedidos Agendados, Delivery e Gestão para Padaria

---

## 1. Contextualização e Situação-Problema

Na rotina de uma padaria de bairro, o pão francês e os produtos de confeitaria respondem pela maior parte do movimento diário. Ao assumir a diretoria do estabelecimento, **Maria** diagnosticou quatro gargalos críticos que comprometiam o faturamento, a qualidade percebida e a fidelização dos clientes:

1. **Filas longas no balcão nos horários de pico**, fazendo clientes desistirem da compra.
2. **Necessidade de deslocamento presencial**, afastando consumidores que gostariam de receber os produtos em casa ou apenas passar para retirar rápido.
3. **Perda de qualidade e rupturas de estoque**, quando o cliente chega à loja após a fornada acabar ou sem previsão de quando sairá pão quentinho.
4. **Falta de visibilidade operacional para a diretoria**, dificultando saber quais itens vendem mais e em quais horários a demanda se concentra.

Este projeto resolve todos esses pontos por meio de uma aplicação web completa em **Django**, aplicando o padrão **Model-Template-View (MTV)**, autenticação e autorização, banco relacional com transações atômicas, API RESTful em JSON e atualização assíncrona no navegador (`XMLHttpRequest`).

---

## 2. Arquitetura do Projeto (Padrão MTV do Django)

O projeto foi organizado em dois pacotes principais:

- `padaria_project/`: configurações globais (`settings.py`, `urls.py`, `wsgi.py`, `asgi.py`), regras de negócio centralizadas (`HORA_ABERTURA`, `CAPACIDADE_POR_HORARIO`, `FRETE_GRATIS_MINIMO`, `HORARIOS_FORNADA`) e suporte a SQLite/PostgreSQL/MySQL.
- `loja/`: aplicação principal da padaria seguindo o padrão MTV:
  - **Model (`loja/models.py`)**: define as entidades `Categoria`, `Produto`, `Pedido`, `ItemPedido` e `Mensagem`.
  - **Template (`loja/templates/loja/`)**: páginas HTML5 semânticas herdando de `base.html`, estilizadas com CSS responsivo (`style.css`) e ilustrações SVG (`static/loja/img/`).
  - **View (`loja/views.py`)**: recebe requisições HTTP, aplica validações/transações, consulta serviços (`loja/services.py`) e retorna HTML ou JSON.

---

## 3. Tutorial Passo a Passo de Criação do Projeto

### Passo 1 — Ambiente virtual e inicialização do Django

Criamos o ambiente isolado `.venv`, instalamos o **Django 5.2** e o **Pillow** via `requirements.txt` e estruturamos o projeto com `manage.py`:

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

No arquivo `padaria_project/settings.py`, configuramos idioma `pt-br`, fuso horário `America/Sao_Paulo` e parâmetros de negócio da padaria:

- `HORA_ABERTURA = 6` e `HORA_FECHAMENTO = 20` (faixas de 30 em 30 minutos).
- `CAPACIDADE_POR_HORARIO = 8` (limita pedidos por faixa para eliminar filas).
- `TAXA_ENTREGA = Decimal("5.00")` com `FRETE_GRATIS_MINIMO = Decimal("60.00")`.
- `HORARIOS_FORNADA = ["06:00", "08:00", "10:00", "12:00", "15:00", "17:00", "18:30"]`.

### Passo 2 — Modelagem de Dados (`loja/models.py`) e Migrações

Foram modeladas cinco tabelas relacionais:

1. **`Categoria`**: organiza o cardápio (`nome`, `slug`, `descricao`, `ordem`).
2. **`Produto`**: armazena `nome`, `descricao`, `preco`, `unidade`, `estoque` diário, `disponivel`, `destaque`, `imagem` (upload via Admin) e `imagem_estatica` (ilustração padrão em `static/`).
3. **`Pedido`**: vincula o `cliente` (`User`), gera automaticamente o **código de retirada expresso** (`DT-0001`), registra `tipo` (`RETIRADA` ou `ENTREGA`), `pagamento` (`PIX`, `CARTAO`, `DINHEIRO` com `troco_para`), `retirada_em`, `status` e `total`.
4. **`ItemPedido`**: associa cada produto ao pedido gravando `quantidade` e `preco_unitario` histórico.
5. **`Mensagem`**: persiste dúvidas e encomendas enviadas pelo formulário "Fale com a padaria".

As migrações e a carga inicial de dados foram executadas com:

```bash
python manage.py makemigrations loja
python manage.py migrate
python manage.py popular_dados --demo
```

### Passo 3 — Camada de Serviços e Regras de Negócio (`loja/services.py`)

Para manter as views enxutas e o código reutilizável, isolamos as regras em `loja/services.py`:

- **`Carrinho`**: gerencia os itens na sessão do usuário (`request.session`), respeitando o teto por item e o estoque disponível.
- **`vagas_por_horario()` e `horarios_disponiveis_para_data()`**: consultam os pedidos ativos de uma data para calcular quantas vagas restam em cada faixa de 30 minutos e sinalizar horários de fornada quentinha.
- **`calcular_taxa_entrega()`**: aplica taxa zero automaticamente quando o pedido é de retirada ou atinge `FRETE_GRATIS_MINIMO`.
- **`ranking_mais_vendidos()` e `pedidos_por_horario_detalhado()`**: alimentam os relatórios gerenciais da diretora Maria.

### Passo 4 — Vitrine Inicial e Experiência Sem Fila (`loja/templates/loja/home.html`)

A página inicial apresenta a próxima fornada de pão francês, os horários disponíveis com contagem de vagas em tempo real, os atalhos por categoria e os produtos mais pedidos do balcão.

![Página inicial da Padaria Doce Trigo](screenshots/01_home.png)

### Passo 5 — Cardápio com Busca ao Vivo (API JSON + `XMLHttpRequest`)

No cardápio (`/cardapio/`), o cliente filtra por categoria ou digita qualquer termo no campo de busca. O arquivo `loja/static/loja/js/app.js` realiza chamadas assíncronas (`GET /api/produtos/?q=...`) e atualiza os cartões instantaneamente sem recarregar a página. O botão `+ Adicionar` também usa `XMLHttpRequest` para atualizar o contador do carrinho no topo e exibir uma notificação discreta (*toast*).

![Cardápio com busca ao vivo](screenshots/02_cardapio_busca.png)

Cada produto possui página própria (`/produto/<id>/`) exibindo descrição completa, estoque disponível no dia e sugestões combinadas ("Combina com").

![Página de detalhe do produto](screenshots/03_produto_detalhe.png)

### Passo 6 — Carrinho com Progresso de Entrega Grátis (`/carrinho/`)

O carrinho permite ajustar quantidades dentro do estoque disponível, remover itens e acompanhar visualmente quanto falta para liberar entrega gratuita a partir de R$ 60,00.

![Carrinho de compras com barra de frete grátis](screenshots/04_carrinho.png)

### Passo 7 — Agendamento, Controle de Vagas e Pagamento (`/finalizar/`)

Na etapa de finalização (`@login_required`), o cliente escolhe entre **Retirar na padaria (sem fila)** ou **Receber em casa (delivery)**, seleciona data e horário com consulta dinâmica de vagas via `/api/horarios/` e define a forma de pagamento (**Pix**, **Cartão** ou **Dinheiro** com campo condicional de troco).

No servidor, `checkout` executa dentro de `transaction.atomic()` com `select_for_update()`, garantindo que o estoque seja validado e decrementado de forma atômica — impedindo venda de produto esgotado em acessos simultâneos.

![Tela de agendamento e finalização do pedido](screenshots/05_checkout.png)

### Passo 8 — Código de Retirada Expressa e Acompanhamento ao Vivo (`/pedidos/<id>/`)

Ao confirmar o pedido, o cliente recebe seu **Código de Retirada Expressa** (`DT-XXXX`) e acompanha a evolução (`Recebido` → `Em preparo` → `Pronto` → `Entregue`) com atualização automática a cada 15 segundos via `GET /api/pedidos/<id>/`. Enquanto o pedido estiver em `Recebido`, é possível cancelar com estorno automático do estoque.

![Acompanhamento do pedido com código expresso](screenshots/06_pedido_acompanhamento.png)

### Passo 9 — Painel da Diretoria, Django Admin e Web Service RESTful

Para atender diretamente à diretora Maria, o sistema conta com o **Painel da Diretoria e Equipe** (`/painel/`, protegido por `@staff_member_required`):

- **6 indicadores do dia:** pedidos na fila, em preparo, prontos, entregues, faturamento e ticket médio.
- **Fila por horário com filtros:** botões de ação rápida (`Iniciar preparo`, `Marcar pronto`, `Entregar`, `Cancelar`) comunicando via `POST /api/pedidos/<id>/status/`.
- **Inteligência operacional:** ranking dos 5 itens mais vendidos, gráfico de barras de demanda por horário e **Controle rápido de estoque e fornada** (`+10 un.` e `Pausar / Ativar` via `POST /api/produtos/<id>/estoque/`).

![Painel da Diretoria e Equipe](screenshots/07_painel_equipe.png)

Além do painel operacional, todo o catálogo, pedidos e mensagens recebidas também podem ser gerenciados pelo **Django Admin** (`/admin/`) com ações em lote:

![Django Admin da Padaria Doce Trigo](screenshots/08_django_admin.png)

E todos os recursos dinâmicos são expostos por endpoints JSON padronizados:

![Resposta JSON da API de produtos](screenshots/09_api_json.png)

---

## 4. Testes Automatizados e Validação

Para assegurar a confiabilidade das regras de negócio, executamos a suíte de testes automatizados (`python manage.py test -v 2`), obtendo **14 testes aprovados (100% de sucesso)** cobrindo:

- Renderização do cardápio e respostas JSON de `/api/produtos/` e `/api/horarios/`.
- Persistência do carrinho na sessão e inclusão assíncrona via AJAX.
- Exigência de login no checkout, geração do código `DT-XXXX` e baixa atômica de estoque.
- Regra de entrega (obrigatoriedade de endereço, taxa de R$ 5,00 e isenção acima de R$ 60,00).
- Bloqueio automático de novos pedidos quando um horário atinge o limite de 8 vagas.
- Cancelamento com devolução integral dos itens ao estoque.
- Controle de acesso (`403`/`302`) e alterações de status/estoque exclusivas da equipe.

---

## 5. Conclusão

A solução entregue transforma o fluxo operacional da **Padaria Doce Trigo**: elimina filas com horários limitados e código de retirada expressa, leva os produtos até a casa do cliente por delivery, preserva a qualidade dos pães por meio de fornadas programadas e oferece à diretoria Maria indicadores claros para tomada de decisão diária.
