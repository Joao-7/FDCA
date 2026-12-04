from datetime import time, timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from conta.models import Perfil, Turma
from fila.models import Atendimento, ItemFila

SENHA = "fdca@2026"

# Matrículas exclusivas da demonstração (não colidem com contas reais do grupo)
MAT_PROFESSOR = "1001"
MAT_ALUNO = "2001"
MAT_ALUNO_2 = "2002"
MAT_ALUNO_3 = "2003"


class Command(BaseCommand):
    help = "Cria turma, professor, alunos e atendimentos de exemplo para testar/apresentar o FDCA."

    def handle(self, *args, **options):
        User = get_user_model()
        turma, _ = Turma.objects.get_or_create(nome="INFO-3M")

        def criar_conta(matricula, nome, email, tipo, turma_do_aluno=None):
            usuario, _ = User.objects.get_or_create(
                username=matricula,
                defaults={"first_name": nome, "email": email},
            )
            usuario.set_password(SENHA)  # sempre redefine: a senha de teste fica conhecida
            usuario.save()
            Perfil.objects.get_or_create(
                usuario=usuario,
                defaults={"matricula": matricula, "tipo": tipo, "turma": turma_do_aluno},
            )
            return usuario

        professor = criar_conta(
            MAT_PROFESSOR, "Raquel Oliveira", "professor.demo@exemplo.com", Perfil.TIPO_PROFESSOR
        )
        aluno = criar_conta(
            MAT_ALUNO, "João Lucas", "JL@gmail.com", Perfil.TIPO_ALUNO, turma
        )
        aluno_2 = criar_conta(
            MAT_ALUNO_2, "Lucas Gomes", "Lc@gmail.com", Perfil.TIPO_ALUNO, turma
        )
        
        aluno_3 = criar_conta(
            MAT_ALUNO_3, "Viniciws Palhano", "Vini@gmail.com", Perfil.TIPO_ALUNO, turma
        )

        # primeiro dia útil a partir de hoje (a grade só mostra segunda a sexta)
        dia = timezone.localdate()
        while dia.weekday() > 4:
            dia += timedelta(days=1)

        exemplos = [
            ("Proj. Dev. Software", time(7, 0), time(7, 45)),
            ("Programação para Internet", time(8, 30), time(9, 15)),
        ]
        atendimentos = []
        for disciplina, inicio, fim in exemplos:
            atendimento, _ = Atendimento.objects.get_or_create(
                turma=turma,
                data=dia,
                inicio=inicio,
                defaults={
                    "professor": professor,
                    "disciplina": disciplina,
                    "fim": fim,
                    "vagas": 10,
                },
            )
            atendimentos.append(atendimento)

        # uma dúvida já na fila do primeiro atendimento, para o professor ter o que ver
        # (o "Aluno Demo" fica livre para entrar na fila durante a demonstração)
        ItemFila.objects.get_or_create(
            atendimento=atendimentos[0],
            aluno=aluno_2,
            defaults={"duvida": "Como funciona a herança de templates no Django?"},
        )

        self.stdout.write(self.style.SUCCESS("Dados de teste prontos."))
        self.stdout.write(f"  Professor: matrícula {MAT_PROFESSOR} | senha {SENHA}")
        self.stdout.write(f"  Aluno:     matrícula {MAT_ALUNO} | senha {SENHA}")
        self.stdout.write(f"  Aluno 2:   matrícula {MAT_ALUNO_2} | senha {SENHA}")
        self.stdout.write(f"  Aluno 3:   matrícula {MAT_ALUNO_3} | senha {SENHA}")