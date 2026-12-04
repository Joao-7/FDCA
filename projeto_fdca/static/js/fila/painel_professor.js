// Painel do professor: só libera "Chamar" e "Marcar ausente" quando há alunos marcados.
// Usa delegação de eventos e reavalia depois de cada atualização automática da fila.
(function () {
  function atualizar() {
    var chamar = document.getElementById('btn-chamar');
    var ausente = document.getElementById('btn-ausente');
    if (!chamar || !ausente) return;
    var algum = document.querySelector('.sel:checked') !== null;
    chamar.disabled = !algum;
    ausente.disabled = !algum;
  }

  document.addEventListener('change', function (e) {
    if (e.target.classList && e.target.classList.contains('sel')) atualizar();
  });
  document.addEventListener('fdca:atualizado', atualizar);
  atualizar();
})();