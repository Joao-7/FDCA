from django import forms
from django.utils import timezone

from conta.models import Turma

from .models import Atendimento, ItemFila


class EntrarFilaForm(forms.ModelForm):
    class Meta:
        model = ItemFila
        fields = ['duvida']
        widgets = {
            'duvida': forms.Textarea(attrs={
                'placeholder': 'Ex: Tenho dúvida sobre como aplicar o padrão MVC na camada de serviço...',
                'rows': 4,
                'class': 'input',
            }),
        }
        labels = {
            'duvida': 'Qual é a sua dúvida?',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # o model aceita dúvida vazia (blank=True), mas para entrar na fila ela é obrigatória
        self.fields['duvida'].required = True
        self.fields['duvida'].error_messages['required'] = "Descreva a sua dúvida para entrar na fila."

    def clean_duvida(self):
        duvida = self.cleaned_data.get('duvida', '').strip()
        if len(duvida) > 500:
            raise forms.ValidationError("A dúvida deve ter no máximo 500 caracteres.")
        return duvida


class TurmaForm(forms.ModelForm):
    """Cadastro de turma pelo professor. O nome é único (regra do model)."""

    class Meta:
        model = Turma
        fields = ['nome']
        widgets = {
            'nome': forms.TextInput(attrs={
                'class': 'input',
                'placeholder': 'Ex: INFO-3M',
                'autocomplete': 'off',
                'autofocus': True,
            }),
        }
        labels = {
            'nome': 'Nome da turma',
        }


class AtendimentoForm(forms.ModelForm):
    """Criação e edição de um atendimento (sessão de C.A.) pelo professor."""

    class Meta:
        model = Atendimento
        fields = ['turma', 'disciplina', 'data', 'inicio', 'fim', 'vagas']
        widgets = {
            'turma': forms.Select(attrs={'class': 'input'}),
            'disciplina': forms.TextInput(attrs={
                'class': 'input',
                'placeholder': 'Ex: Proj. Dev. Software',
            }),
            # format=... faz o valor voltar no formato que o <input type="date/time"> entende
            'data': forms.DateInput(format='%Y-%m-%d', attrs={'class': 'input', 'type': 'date'}),
            'inicio': forms.TimeInput(format='%H:%M', attrs={'class': 'input', 'type': 'time'}),
            'fim': forms.TimeInput(format='%H:%M', attrs={'class': 'input', 'type': 'time'}),
            'vagas': forms.NumberInput(attrs={'class': 'input', 'min': 1, 'max': 10}),
        }
        labels = {
            'turma': 'Turma',
            'disciplina': 'Disciplina',
            'data': 'Data',
            'inicio': 'Início',
            'fim': 'Fim',
            'vagas': 'Vagas na fila',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['turma'].empty_label = 'Selecione a turma'

    def clean_data(self):
        data = self.cleaned_data['data']
        if data < timezone.localdate():
            raise forms.ValidationError("A data não pode estar no passado.")
        return data

    def clean_vagas(self):
        vagas = self.cleaned_data['vagas']
        if vagas < 1:
            raise forms.ValidationError("Informe pelo menos 1 vaga.")
        if vagas > 10:
            raise forms.ValidationError("O máximo permitido é 10 vagas por sessão.")
        return vagas

    def clean(self):
        dados = super().clean()
        turma = dados.get('turma')
        data = dados.get('data')
        inicio = dados.get('inicio')
        fim = dados.get('fim')

        if inicio and fim and fim <= inicio:
            self.add_error('fim', "O horário de fim deve ser depois do início.")

        if turma and data and inicio:
            conflito = Atendimento.objects.filter(turma=turma, data=data, inicio=inicio)
            if self.instance.pk:
                conflito = conflito.exclude(pk=self.instance.pk)
            if conflito.exists():
                self.add_error('inicio', "Já existe um atendimento cadastrado para esta turma neste dia e horário.")

        return dados


class EncerrarAtendimentoForm(forms.Form):
    """Dados do modal "Encerrar atendimento". A presença de cada aluno é lida na view."""

    resumo = forms.CharField(label='Resumo das dúvidas')
    comentario = forms.CharField(label='Comentário', required=False)