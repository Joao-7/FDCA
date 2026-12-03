from django.urls import path
from . import views


urlpatterns = [
    # aluno
    path("grade-aluno/", views.grade_aluno, name="grade_aluno"),
    path("fila-aluno/", views.fila_aluno, name="fila_aluno"),
    path("aluno/sair-fila/", views.sair_fila, name="sair_fila"),

    # professor
    path("grade-professor/", views.grade_professor, name="grade_professor"),
    path("professor/turma/nova/", views.turma_nova, name="turma_nova"),
    path("professor/atendimento/novo/", views.atendimento_novo, name="atendimento_novo"),
    path("painel/<int:atendimento_id>/", views.painel_professor, name="painel_professor"),
    path("historico/", views.historico, name="historico"),
    path("historico/<int:atendimento_id>/", views.historico_detalhe, name="historico_detalhe"),
]