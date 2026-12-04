// FDCA - botão "olhinho" para mostrar/ocultar a senha.
// Funciona sozinho em TODO campo <input type="password"> da página (login e cadastro):
// não precisa alterar os templates dos formulários.
(function () {
  // estilos do botão (colocados aqui para o arquivo ser independente do CSS global)
  var estilo = document.createElement('style');
  estilo.textContent =
    '.senha-wrap { position: relative; }' +
    '.senha-wrap > input { padding-right: 44px; }' +
    '.senha-toggle { position: absolute; top: 50%; right: 8px; transform: translateY(-50%);' +
    '  display: flex; align-items: center; justify-content: center; width: 32px; height: 32px;' +
    '  padding: 0; border: 0; border-radius: 6px; background: transparent; color: var(--muted, #6b7280); cursor: pointer; }' +
    '.senha-toggle:hover { color: var(--text, #111827); background: rgba(0, 0, 0, 0.05); }' +
    '.senha-toggle:focus-visible { outline: 2px solid var(--blue-line, #bfdbfe); }' +
    '.senha-toggle svg { width: 20px; height: 20px; }';
  document.head.appendChild(estilo);

  var OLHO =
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
    '<path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>';
  var OLHO_RISCADO =
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
    '<path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94"/>' +
    '<path d="M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19"/>' +
    '<path d="M14.12 14.12a3 3 0 1 1-4.24-4.24"/><line x1="1" y1="1" x2="23" y2="23"/></svg>';

  document.querySelectorAll('input[type="password"]').forEach(function (campo) {
    // envolve o campo numa caixa para posicionar o botão por cima, à direita
    var caixa = document.createElement('div');
    caixa.className = 'senha-wrap';
    campo.parentNode.insertBefore(caixa, campo);
    caixa.appendChild(campo);

    var botao = document.createElement('button');
    botao.type = 'button'; // type=button: não envia o formulário ao clicar
    botao.className = 'senha-toggle';
    botao.setAttribute('aria-label', 'Mostrar senha');
    botao.setAttribute('aria-pressed', 'false');
    botao.innerHTML = OLHO;
    caixa.appendChild(botao);

    botao.addEventListener('click', function () {
      var mostrando = campo.type === 'text';
      campo.type = mostrando ? 'password' : 'text';
      botao.innerHTML = mostrando ? OLHO : OLHO_RISCADO;
      botao.setAttribute('aria-label', mostrando ? 'Mostrar senha' : 'Ocultar senha');
      botao.setAttribute('aria-pressed', mostrando ? 'false' : 'true');
      campo.focus();
    });
  });
})();