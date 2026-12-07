/* Padaria Doce Trigo — JavaScript do site (XMLHttpRequest + API JSON). */
(function () {
  "use strict";

  // ---- utilitários --------------------------------------------------------
  function csrfToken() {
    var meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.content : "";
  }

  function escapar(texto) {
    return String(texto).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  function moeda(valor) {
    return Number(valor).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }

  function mostrarToast(mensagem, tipo) {
    var area = document.getElementById("toast-area");
    if (!area || !mensagem) { return; }
    var el = document.createElement("div");
    el.className = "toast" + (tipo === "erro" ? " toast--erro" : "");
    el.textContent = mensagem;
    area.appendChild(el);
    setTimeout(function () {
      if (el.parentNode) { el.parentNode.removeChild(el); }
    }, 3200);
  }

  function requisicaoJSON(metodo, url, corpo, aoTerminar) {
    var xhr = new XMLHttpRequest();
    xhr.open(metodo, url);
    xhr.setRequestHeader("Accept", "application/json");
    xhr.setRequestHeader("X-Requested-With", "XMLHttpRequest");
    if (metodo !== "GET") {
      xhr.setRequestHeader("Content-Type", "application/json");
      xhr.setRequestHeader("X-CSRFToken", csrfToken());
    }
    xhr.onload = function () {
      var dados = null;
      try { dados = JSON.parse(xhr.responseText); } catch (erro) { /* resposta sem JSON */ }
      aoTerminar(xhr.status, dados);
    };
    xhr.onerror = function () { aoTerminar(0, null); };
    xhr.send(corpo ? JSON.stringify(corpo) : null);
  }

  // ---- 0. Menu responsivo -------------------------------------------------
  function iniciarMenuMobile() {
    var btn = document.getElementById("btn-menu");
    var nav = document.getElementById("nav-principal");
    if (!btn || !nav) { return; }
    btn.addEventListener("click", function () {
      var aberto = nav.classList.toggle("aberto");
      btn.setAttribute("aria-expanded", aberto ? "true" : "false");
    });
  }

  // ---- 0b. Adicionar ao carrinho via AJAX ---------------------------------
  function ligarBotoesCarrinho(raiz) {
    (raiz || document).querySelectorAll("form[data-add-carrinho]").forEach(function (form) {
      if (form.dataset.ligado) { return; }
      form.dataset.ligado = "1";
      form.addEventListener("submit", function (evento) {
        evento.preventDefault();
        var btn = form.querySelector('button[type="submit"]');
        if (btn) { btn.disabled = true; }
        var xhr = new XMLHttpRequest();
        xhr.open("POST", form.action);
        xhr.setRequestHeader("Accept", "application/json");
        xhr.setRequestHeader("X-Requested-With", "XMLHttpRequest");
        xhr.setRequestHeader("X-CSRFToken", csrfToken());
        xhr.onload = function () {
          if (btn) { btn.disabled = false; }
          var dados = null;
          try { dados = JSON.parse(xhr.responseText); } catch (e) {}
          if (xhr.status === 200 && dados && dados.ok) {
            var badge = document.getElementById("contador-carrinho");
            if (badge) { badge.textContent = dados.qtd_carrinho; }
            mostrarToast(dados.mensagem || "Adicionado ao carrinho!");
          } else {
            mostrarToast((dados && dados.erro) || "Não foi possível adicionar.", "erro");
          }
        };
        xhr.onerror = function () {
          if (btn) { btn.disabled = false; }
          form.submit(); // fallback tradicional
        };
        xhr.send(new FormData(form));
      });
    });
  }

  // ---- 1. Cardápio: busca ao vivo (GET /api/produtos/) ----------------------
  function cartaoProduto(p, voltarPara) {
    var visual = p.imagem
      ? '<img src="' + escapar(p.imagem) + '" alt="' + escapar(p.nome) + '" loading="lazy">'
      : '<span class="card__emoji" aria-hidden="true">' + escapar(p.emoji) + "</span>";
    var badge = p.esgotado
      ? '<span class="card__badge card__badge--esgotado">Esgotado hoje</span>'
      : (p.estoque <= 5 ? '<span class="card__badge card__badge--baixo">Últimas ' + escapar(p.estoque) + " un.</span>" : "");
    var acao = p.esgotado
      ? '<span class="btn btn--leve btn--pequeno btn--desativado">Indisponível</span>'
      : '<form method="post" action="' + escapar(p.adicionar_url) + '" data-add-carrinho>' +
        '<input type="hidden" name="csrfmiddlewaretoken" value="' + escapar(csrfToken()) + '">' +
        '<input type="hidden" name="next" value="' + escapar(voltarPara) + '">' +
        '<button class="btn btn--pequeno" type="submit">+ Adicionar</button></form>';

    return (
      '<article class="card' + (p.esgotado ? " card--esgotado" : "") + '">' +
      '<a class="card__imagem" href="' + escapar(p.url) + '">' + visual +
      '<span class="card__categoria">' + escapar(p.categoria) + "</span>" + badge + "</a>" +
      '<div class="card__corpo">' +
      '<h3><a href="' + escapar(p.url) + '">' + escapar(p.nome) + "</a></h3>" +
      '<p class="card__descricao">' + escapar(p.descricao) + "</p>" +
      '<div class="card__rodape">' +
      '<p class="preco">R$ ' + moeda(p.preco) + " <small>/ " + escapar(p.unidade) + "</small></p>" +
      acao + "</div></div></article>"
    );
  }

  function iniciarBuscaAoVivo() {
    var form = document.getElementById("form-busca");
    if (!form) { return; }
    var campo = document.getElementById("busca");
    var resultado = document.getElementById("resultado");
    var contagem = document.getElementById("contagem");
    var temporizador = null;

    function desenhar(dados) {
      contagem.textContent = dados.total + " produto" + (dados.total === 1 ? "" : "s") + " no cardápio";
      if (!dados.total) {
        resultado.innerHTML = '<p class="vazio">Nenhum produto encontrado. Tente outra busca.</p>';
        return;
      }
      var grupos = new Map();
      dados.produtos.forEach(function (p) {
        if (!grupos.has(p.categoria)) { grupos.set(p.categoria, []); }
        grupos.get(p.categoria).push(p);
      });
      var html = "";
      var voltarPara = window.location.pathname + window.location.search;
      grupos.forEach(function (lista, nome) {
        html += '<section class="grupo"><h2 class="secao">' + escapar(nome) + '</h2><div class="grade">' +
          lista.map(function (p) { return cartaoProduto(p, voltarPara); }).join("") + "</div></section>";
      });
      resultado.innerHTML = html;
      ligarBotoesCarrinho(resultado);
    }

    function buscar() {
      var params = new URLSearchParams({ q: campo.value.trim() });
      var categoria = new URLSearchParams(window.location.search).get("categoria");
      if (categoria) { params.set("categoria", categoria); }
      requisicaoJSON("GET", form.dataset.api + "?" + params.toString(), null, function (status, dados) {
        if (status === 200 && dados) { desenhar(dados); }
      });
    }

    campo.addEventListener("input", function () {
      clearTimeout(temporizador);
      temporizador = setTimeout(buscar, 250);
    });
    form.addEventListener("submit", function (evento) { evento.preventDefault(); buscar(); });
  }

  // ---- 2. Finalizar pedido: entrega, troco e vagas dinâmicas -------------
  function iniciarCheckout() {
    var form = document.getElementById("form-checkout");
    if (!form) { return; }
    var campoEndereco = document.getElementById("campo-endereco");
    var campoTroco = document.getElementById("campo-troco");
    var linhaTaxa = document.getElementById("linha-taxa");
    var total = document.getElementById("total-final");
    var inputData = form.querySelector('input[name="data"]');
    var selectHorario = form.querySelector('select[name="horario"]');
    var avisoVagas = document.getElementById("aviso-vagas");
    var taxa = Number(form.dataset.taxa);
    var subtotal = Number(form.dataset.subtotal);

    function ajustar() {
      var tipoMarcado = form.querySelector('input[name="tipo"]:checked');
      var entrega = !!tipoMarcado && tipoMarcado.value === "ENTREGA";
      campoEndereco.hidden = !entrega;
      linhaTaxa.hidden = !entrega;
      total.textContent = "R$ " + moeda(subtotal + (entrega ? taxa : 0));

      var pagtoMarcado = form.querySelector('input[name="pagamento"]:checked');
      if (campoTroco) {
        campoTroco.hidden = !(pagtoMarcado && pagtoMarcado.value === "DINHEIRO");
      }
    }

    function atualizarHorarios() {
      if (!inputData || !selectHorario || !form.dataset.apiHorarios || !inputData.value) { return; }
      requisicaoJSON("GET", form.dataset.apiHorarios + "?data=" + encodeURIComponent(inputData.value), null, function (status, dados) {
        if (status !== 200 || !dados || !dados.horarios) { return; }
        var mapa = new Map();
        var primeiroDisponivel = "";
        dados.horarios.forEach(function (h) {
          mapa.set(h.hora, h);
          if (h.disponivel && !primeiroDisponivel) { primeiroDisponivel = h.hora; }
        });
        Array.from(selectHorario.options).forEach(function (opt) {
          var info = mapa.get(opt.value);
          if (!info) { return; }
          opt.disabled = !info.disponivel;
          if (!info.disponivel) {
            opt.textContent = info.hora + (info.lotado ? " (lotado)" : " (indisponível)");
          } else {
            opt.textContent = info.hora + " (" + info.vagas + " vagas)" + (info.fornada ? " 🔥" : "");
          }
        });
        if (selectHorario.selectedOptions[0] && selectHorario.selectedOptions[0].disabled && primeiroDisponivel) {
          selectHorario.value = primeiroDisponivel;
        }
        if (avisoVagas) {
          avisoVagas.textContent = primeiroDisponivel
            ? "Horários com 🔥 coincidem com fornada de pão francês quentinho."
            : "Sem vagas restantes para esta data. Selecione o próximo dia.";
        }
      });
    }

    form.addEventListener("change", ajustar);
    if (inputData) { inputData.addEventListener("change", atualizarHorarios); }
    ajustar();
    atualizarHorarios();
  }

  // ---- 3. Acompanhamento do pedido (GET /api/pedidos/<id>/ a cada 15 s) ---
  var ORDEM = ["RECEBIDO", "PREPARO", "PRONTO", "ENTREGUE"];

  function acompanharPedido() {
    var caixa = document.getElementById("acompanhamento");
    if (!caixa) { return; }
    var timer = null;

    function atualizar() {
      requisicaoJSON("GET", caixa.dataset.api, null, function (status, dados) {
        if (status !== 200 || !dados) { return; }
        var selo = document.getElementById("selo-status");
        selo.textContent = dados.status_texto;
        selo.className = "selo selo--" + dados.status.toLowerCase();
        var atual = ORDEM.indexOf(dados.status);
        caixa.querySelectorAll("[data-passo]").forEach(function (item) {
          var indice = ORDEM.indexOf(item.dataset.passo);
          item.className = "passo" + (indice < atual ? " passo--feito" : indice === atual ? " passo--atual" : "");
        });
        if (dados.status === "ENTREGUE" || dados.status === "CANCELADO") { clearInterval(timer); }
      });
    }
    timer = setInterval(atualizar, 15000);
  }

  // ---- 4. Painel da equipe: status do pedido e estoque rápido -------------
  function iniciarPainel() {
    document.querySelectorAll("button[data-novo]").forEach(function (botao) {
      botao.addEventListener("click", function () {
        if (botao.dataset.novo === "CANCELADO" && !window.confirm("Cancelar este pedido e devolver itens ao estoque?")) {
          return;
        }
        botao.disabled = true;
        requisicaoJSON("POST", botao.dataset.api, { status: botao.dataset.novo }, function (status, dados) {
          if (status === 200) {
            window.location.reload();
          } else {
            botao.disabled = false;
            mostrarToast((dados && dados.erro) || "Não foi possível atualizar o pedido.", "erro");
          }
        });
      });
    });

    document.querySelectorAll("button[data-estoque-acao]").forEach(function (botao) {
      botao.addEventListener("click", function () {
        botao.disabled = true;
        var acao = botao.dataset.estoqueAcao;
        requisicaoJSON("POST", botao.dataset.api, { acao: acao, quantidade: 10 }, function (status, dados) {
          botao.disabled = false;
          if (status === 200 && dados) {
            var est = document.getElementById("estoque-" + dados.id);
            var sel = document.getElementById("status-prod-" + dados.id);
            if (est) { est.textContent = dados.estoque; }
            if (sel) {
              var ativo = dados.disponivel && dados.estoque > 0;
              sel.textContent = ativo ? "Ativo" : "Pausado / Zero";
              sel.className = "selo " + (ativo ? "selo--pronto" : "selo--cancelado");
            }
            mostrarToast(acao === "repor" ? "Estoque reposto (+10 unidades)." : "Disponibilidade atualizada.");
          } else {
            mostrarToast((dados && dados.erro) || "Erro ao atualizar estoque.", "erro");
          }
        });
      });
    });
  }

  iniciarMenuMobile();
  ligarBotoesCarrinho(document);
  iniciarBuscaAoVivo();
  iniciarCheckout();
  acompanharPedido();
  iniciarPainel();
})();
