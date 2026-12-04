from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Perfil, Turma

User = get_user_model()


class ContaAutenticacaoTests(TestCase):
    def setUp(self):
        self.turma = Turma.objects.create(nome="INFO-3M")
        self.prof_user = User.objects.create_user(
            username="1001", email="prof@ifrn.edu.br", password="SenhaForte@2026", first_name="Raquel"
        )
        Perfil.objects.create(usuario=self.prof_user, matricula="1001", tipo=Perfil.TIPO_PROFESSOR)

        self.aluno_user = User.objects.create_user(
            username="2001", email="aluno@ifrn.edu.br", password="SenhaForte@2026", first_name="João"
        )
        Perfil.objects.create(
            usuario=self.aluno_user, matricula="2001", tipo=Perfil.TIPO_ALUNO, turma=self.turma
        )

    def test_cadastro_aluno_valido_cria_user_e_perfil(self):
        resp = self.client.post(reverse("cadastro"), {
            "nome": "Lucas Gomes",
            "email": "lucas@ifrn.edu.br",
            "matricula": "2002",
            "tipo": Perfil.TIPO_ALUNO,
            "turma": self.turma.id,
            "senha": "SenhaForte@2026",
            "confirmar_senha": "SenhaForte@2026",
        })
        self.assertRedirects(resp, reverse("login"))
        perfil = Perfil.objects.get(matricula="2002")
        self.assertEqual(perfil.tipo, Perfil.TIPO_ALUNO)
        self.assertEqual(perfil.turma, self.turma)

    def test_cadastro_aluno_sem_turma_recusado(self):
        resp = self.client.post(reverse("cadastro"), {
            "nome": "Sem Turma",
            "email": "semturma@ifrn.edu.br",
            "matricula": "2099",
            "tipo": Perfil.TIPO_ALUNO,
            "turma": "",
            "senha": "SenhaForte@2026",
            "confirmar_senha": "SenhaForte@2026",
        })
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(Perfil.objects.filter(matricula="2099").exists())

    def test_login_redireciona_por_perfil(self):
        resp_prof = self.client.post(reverse("login"), {"matricula": "1001", "senha": "SenhaForte@2026"})
        self.assertRedirects(resp_prof, reverse("atendimentos_professor"))

        self.client.post(reverse("logout"))

        resp_aluno = self.client.post(reverse("login"), {"matricula": "2001", "senha": "SenhaForte@2026"})
        self.assertRedirects(resp_aluno, reverse("atendimentos_aluno"))

    def test_controle_de_acesso_entre_perfis(self):
        # Anônimo vai para login
        resp_anon = self.client.get(reverse("atendimentos_professor"))
        self.assertEqual(resp_anon.status_code, 302)

        # Aluno tentando acessar área do professor recebe 403
        self.client.force_login(self.aluno_user)
        resp_forb = self.client.get(reverse("atendimentos_professor"))
        self.assertEqual(resp_forb.status_code, 403)