// FDCA - interações compartilhadas: modais, aviso rápido (toast) e atualização automática

// ---------- Modais ----------
document.addEventListener('click', function (e) {
  // Abrir: <button data-abrir-modal="id-do-modal">
  var abrir = e.target.closest('[data-abrir-modal]');
  if (abrir) { openModal(abrir.dataset.abrirModal); return; }

  var closer = e.target.closest('[data-close-modal]');
  if (closer) { closer.closest('.modal').classList.remove('is-open'); return; }
  if (e.target.classList.contains('modal')) e.target.classList.remove('is-open');
});
document.addEventListener('keydown', function (e) {
  if (e.key === 'Escape') document.querySelectorAll('.modal.is-open').forEach(function (m) { m.classList.remove('is-open'); });
});

// se o id não existir na página, não faz nada (antes dava erro no console)
function openModal(id) {
  var modal = document.getElementById(id);
  if (modal) modal.classList.add('is-open');
}
function closeModal(id) {
  var modal = document.getElementById(id);
  if (modal) modal.classList.remove('is-open');
}

// ---------- Filtros: <select data-auto-submit> envia o formulário ao mudar ----------
document.addEventListener('change', function (e) {
  var campo = e.target.closest('[data-auto-submit]');
  if (campo && campo.form) campo.form.submit();
});

// ---------- Aviso rápido ----------
// toast('texto') ou toast('texto', 'error') para aviso de erro (vermelho)
function toast(msg, nivel) {
  var t = document.createElement('div');
  t.className = 'toast' + (nivel === 'error' ? ' toast--erro' : '');
  t.textContent = msg;
  document.body.appendChild(t);
  setTimeout(function () { t.classList.add('is-show'); }, 10);
  setTimeout(function () { t.classList.remove('is-show'); setTimeout(function () { t.remove(); }, 300); }, 2400);
}

// Mensagens do Django (messages.success / messages.error nas views): o base.html
// coloca cada uma em #mensagens e aqui elas viram avisos, uma depois da outra.
(function () {
  var caixa = document.getElementById('mensagens');
  if (!caixa) return;
  caixa.querySelectorAll('[data-nivel]').forEach(function (item, i) {
    setTimeout(function () { toast(item.textContent.trim(), item.dataset.nivel); }, i * 2700);
  });
})();

// ---------- Atualização automática ----------
// <div id="algum-id" data-atualizar="10"> ... </div>
// A cada 10 segundos a página busca a si mesma no servidor e troca só o conteúdo dessa área.
// - não atualiza com a aba escondida nem com um modal aberto
// - mantém marcadas as caixinhas que o usuário já tinha marcado
// - elementos com data-aviso="texto" que aparecem depois da primeira carga viram um aviso rápido
// - depois de cada troca dispara o evento "fdca:atualizado" na área (para scripts da página reagirem)
(function () {
  if (!window.fetch || !window.DOMParser) return;

  function avisosDe(elemento) {
    return Array.prototype.map.call(elemento.querySelectorAll('[data-aviso]'), function (el) {
      return el.dataset.aviso;
    });
  }

  document.querySelectorAll('[data-atualizar]').forEach(function (regiao) {
    if (!regiao.id) return; // sem id não há como achar a área na resposta do servidor
    var segundos = parseInt(regiao.dataset.atualizar, 10) || 10;
    var avisosVistos = avisosDe(regiao);
    var ocupado = false;

    function atualizar() {
      if (ocupado || document.hidden) return;
      if (document.querySelector('.modal.is-open')) return;
      ocupado = true;

      fetch(window.location.href, { credentials: 'same-origin' })
        .then(function (resposta) {
          if (resposta.redirected) { window.location.reload(); return null; } // sessão expirou: vai para o login
          if (!resposta.ok) return null;
          return resposta.text();
        })
        .then(function (html) {
          if (!html) return;
          var nova = new DOMParser().parseFromString(html, 'text/html').getElementById(regiao.id);
          if (!nova) return;

          // guarda as caixinhas marcadas
          var marcados = Array.prototype.map.call(
            regiao.querySelectorAll('input[type=checkbox]:checked'),
            function (c) { return { nome: c.name, valor: c.value }; }
          );

          regiao.innerHTML = nova.innerHTML;

          marcados.forEach(function (m) {
            var caixa = Array.prototype.find.call(
              regiao.querySelectorAll('input[type=checkbox]'),
              function (c) { return c.name === m.nome && c.value === m.valor; }
            );
            if (caixa) caixa.checked = true;
          });

          // avisos novos (ex.: "Você foi chamado!")
          avisosDe(regiao).forEach(function (aviso) {
            if (avisosVistos.indexOf(aviso) === -1) {
              avisosVistos.push(aviso);
              toast(aviso);
              if (navigator.vibrate) navigator.vibrate(200);
            }
          });

          regiao.dispatchEvent(new CustomEvent('fdca:atualizado', { bubbles: true }));
        })
        .catch(function () { /* sem rede: tenta de novo no próximo ciclo */ })
        .then(function () { ocupado = false; });
    }

    setInterval(atualizar, segundos * 1000);
    document.addEventListener('visibilitychange', function () { if (!document.hidden) atualizar(); });
  });
})();