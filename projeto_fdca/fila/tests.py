from datetime import time, timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from conta.models import Perfil, Turma
from .models import Atendimento, ItemFila

User = get_user_model()


class FluxoCompletoFDCATests(TestCase):
    def setUp(self):
        self.hoje = timezone.localdate()
        self.turma = Turma.objects.create(nome="INFO-3M")
        self.outra_turma = Turma.objects.create(nome="INFO-2M")

        self.prof = User.objects.create_user(username="1001", password="SenhaForte@2026", first_name="Raquel")
        Perfil.objects.create(usuario=self.prof, matricula="1001", tipo=Perfil.TIPO_PROFESSOR)

        self.aluno1 = User.objects.create_user(username="2001", password="SenhaForte@2026", first_name="João")
        Perfil.objects.create(usuario=self.aluno1, matricula="2001", tipo=Perfil.TIPO_ALUNO, turma=self.turma)

        self.aluno2 = User.objects.create_user(username="2002", password="SenhaForte@2026", first_name="Lucas")
        Perfil.objects.create(usuario=self.aluno2, matricula="2002", tipo=Perfil.TIPO_ALUNO, turma=self.turma)

        self.atendimento = Atendimento.objects.create(
            professor=self.prof,
            turma=self.turma,
            disciplina="Programação para Internet",
            data=self.hoje,
            inicio=time(8, 0),
            fim=time(9, 0),
            vagas=2,
        )

    def test_editar_atendimento_agendado_funciona(self):
        self.client.force_login(self.prof)
        url = reverse("atendimento_editar", args=[self.atendimento.id])
        resp_get = self.client.get(url)
        self.assertEqual(resp_get.status_code, 200)

        resp_post = self.client.post(url, {
            "turma": self.turma.id,
            "disciplina": "Proj. Dev. Software",
            "data": self.hoje.isoformat(),
            "inicio": "08:00",
            "fim": "09:30",
            "vagas": 5,
        })
        self.assertRedirects(resp_post, reverse("painel_atendimento", args=[self.atendimento.id]))
        self.atendimento.refresh_from_db()
        self.assertEqual(self.atendimento.disciplina, "Proj. Dev. Software")

    def test_fila_aluno_sem_item_ativo_renderiza_sem_erro(self):
        self.client.force_login(self.aluno1)
        resp = self.client.get(reverse("fila_aluno"))
        self.assertEqual(resp.status_code, 200)

    def test_fluxo_fifo_chamada_e_encerramento(self):
        # 1. Alunos entram na fila em ordem FIFO
        self.client.force_login(self.aluno1)
        self.client.post(reverse("fila_aluno"), {"aula_id": self.atendimento.id, "duvida": "Dúvida 1"})

        self.client.force_login(self.aluno2)
        self.client.post(reverse("fila_aluno"), {"aula_id": self.atendimento.id, "duvida": "Dúvida 2"})

        itens = list(ItemFila.objects.filter(atendimento=self.atendimento))
        self.assertEqual([i.aluno for i in itens], [self.aluno1, self.aluno2])

        # 2. Professor inicia, pausa, retoma e chama o primeiro aluno
        self.client.force_login(self.prof)
        painel_url = reverse("painel_atendimento", args=[self.atendimento.id])

        self.client.post(painel_url, {"acao": "iniciar"})
        self.atendimento.refresh_from_db()
        self.assertEqual(self.atendimento.status, Atendimento.STATUS_ATIVO)

        self.client.post(painel_url, {"acao": "pausar"})
        self.atendimento.refresh_from_db()
        self.assertEqual(self.atendimento.status, Atendimento.STATUS_PAUSADO)

        self.client.post(painel_url, {"acao": "retomar"})
        self.client.post(painel_url, {"acao": "chamar", "selecionados": [itens[0].id]})
        itens[0].refresh_from_db()
        self.assertEqual(itens[0].status, ItemFila.STATUS_CHAMADO)

        # 3. Professor encerra o atendimento registrando presença e resumo
        self.client.post(painel_url, {
            "acao": "encerrar",
            f"presenca_{itens[0].id}": "presente",
            "resumo": "Dúvidas sobre Django ORM e testes.",
            "comentario": "Ótima participação.",
        })
        self.atendimento.refresh_from_db()
        itens[0].refresh_from_db()
        self.assertEqual(self.atendimento.status, Atendimento.STATUS_ENCERRADO)
        self.assertEqual(itens[0].status, ItemFila.STATUS_ATENDIDO)

    def test_aluno_pode_desistir_enquanto_aguarda(self):
        self.client.force_login(self.aluno1)
        self.client.post(reverse("fila_aluno"), {"aula_id": self.atendimento.id, "duvida": "Dúvida teste"})
        resp = self.client.post(reverse("sair_fila"))
        self.assertRedirects(resp, reverse("atendimentos_aluno"))
        item = ItemFila.objects.get(atendimento=self.atendimento, aluno=self.aluno1)
        self.assertEqual(item.status, ItemFila.STATUS_DESISTIU)