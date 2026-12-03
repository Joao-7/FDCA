// Grade do aluno: ao clicar numa célula abre o modal da dúvida e só libera o botão com texto digitado.
// Usa delegação de eventos (um único "click" no documento) porque a grade é trocada pela
// atualização automática e as células novas não teriam os eventos de antes.
(function () {
  var texto = document.getElementById('duvida-texto');
  var botao = document.getElementById('duvida-enviar');
  var aviso = document.getElementById('duvida-aviso');
  if (!texto) return;

  document.addEventListener('click', function (e) {
    // só células-botão com atendimento (as que o aluno já está na fila ou encerradas são links/div)
    var cell = e.target.closest('button.cell[data-aula]');
    if (!cell) return;

    var status = cell.dataset.status;
    if (status === 'pausado') {
      toast('Atendimento pausado. Aguarde o professor retomar.');
      return;
    }

    var agendado = status === 'agendado'; // ainda não começou: a dúvida fica registrada
    document.getElementById('duvida-aula').value = cell.dataset.aula;
    document.getElementById('duvida-disciplina').textContent = cell.dataset.disc;
    aviso.classList.toggle('is-hidden', !agendado);
    botao.textContent = agendado ? 'Enviar dúvida' : 'Entrar na fila';
    texto.value = '';
    botao.disabled = true;
    openModal('modal-duvida');
    texto.focus();
  });

  texto.addEventListener('input', function () { botao.disabled = !texto.value.trim(); });
})();