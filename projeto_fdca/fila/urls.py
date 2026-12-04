from django.urls import path
from . import views

urlpatterns = [
    # páginas informativas públicas
    path("sobre/", views.sobre, name="sobre"),
    path("ajuda/", views.ajuda, name="ajuda"),

    # aluno
    path("aluno/atendimentos/", views.atendimentos_aluno, name="atendimentos_aluno"),
    path("aluno/fila/", views.fila_aluno, name="fila_aluno"),
    path("aluno/fila/sair/", views.sair_fila, name="sair_fila"),

    # professor
    path("professor/atendimentos/", views.atendimentos_professor, name="atendimentos_professor"),
    path("professor/turmas/nova/", views.turma_criar, name="turma_criar"),
    path("professor/atendimentos/novo/", views.atendimento_criar, name="atendimento_criar"),
    path("professor/atendimentos/<int:atendimento_id>/editar/", views.atendimento_editar, name="atendimento_editar"),
    path("professor/atendimentos/<int:atendimento_id>/excluir/", views.atendimento_excluir, name="atendimento_excluir"),
    path("professor/atendimentos/<int:atendimento_id>/painel/", views.painel_atendimento, name="painel_atendimento"),
    path("professor/historico/", views.historico, name="historico"),  
    path("professor/historico/<int:atendimento_id>/", views.historico_detalhe, name="historico_detalhe"),

    # aliases legados: mantêm links salvos funcionando; os templates usam as rotas canônicas acima.
    path("grade-aluno/", views.atendimentos_aluno, name="grade_aluno_legacy"),
    path("fila-aluno/", views.fila_aluno, name="fila_aluno_legacy"),
    path("aluno/sair-fila/", views.sair_fila, name="sair_fila_legacy"),
    path("grade-professor/", views.atendimentos_professor, name="grade_professor_legacy"),
    path("professor/turma/nova/", views.turma_criar, name="turma_nova_legacy"),
    path("professor/atendimento/novo/", views.atendimento_criar, name="atendimento_novo_legacy"),
    path("professor/atendimento/<int:atendimento_id>/editar/", views.atendimento_editar, name="atendimento_editar_legacy"),
    path("professor/atendimento/<int:atendimento_id>/excluir/", views.atendimento_excluir, name="atendimento_excluir_legacy"),
    path("painel/<int:atendimento_id>/", views.painel_atendimento, name="painel_professor_legacy"),
    path("historico/", views.historico, name="historico_legacy"),
    path("historico/<int:atendimento_id>/", views.historico_detalhe, name="historico_detalhe_legacy"),
]
