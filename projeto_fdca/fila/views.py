from datetime import datetime, time, timedelta

from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from conta.decorators import perfil_requerido
from conta.models import Turma

from .forms import (
    AtendimentoForm,
    EncerrarAtendimentoForm,
    EntrarFilaForm,
    TurmaForm,
)
from .models import Atendimento, ItemFila

# status em que o aluno ainda ocupa um lugar na fila
NA_FILA = [ItemFila.STATUS_AGUARDANDO, ItemFila.STATUS_CHAMADO]

# status de atendimento que ainda não terminaram
ABERTOS = [
    Atendimento.STATUS_AGENDADO,
    Atendimento.STATUS_ATIVO,
    Atendimento.STATUS_PAUSADO,
]

# faixas de horário da grade do professor (início, fim).
# O intervalo 09:15 - 09:30 fica de fora e é desenhado como uma linha própria.
FAIXAS_GRADE = [
    (time(7, 0), time(7, 45)),
    (time(7, 45), time(8, 30)),
    (time(8, 30), time(9, 15)),
    (time(9, 30), time(10, 15)),
    (time(10, 15), time(11, 0)),
    (time(11, 0), time(11, 45)),
]
DIAS_SEMANA = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta"]


# ----------------------------------------------------------------------
# ALUNO
# ----------------------------------------------------------------------

def _atendimento_para_entrar(turma, hoje):
    """Atendimento em que o aluno pode entrar agora: o ativo de hoje ou o próximo agendado."""
    if turma is None:
        return None
    ativo = Atendimento.objects.filter(
        turma=turma, data=hoje, status=Atendimento.STATUS_ATIVO
    ).first()
    if ativo:
        return ativo
    return Atendimento.objects.filter(
        turma=turma, data__gte=hoje, status=Atendimento.STATUS_AGENDADO
    ).first()


@perfil_requerido("aluno") # Se não for aluno não entra nessa view
def grade_aluno(request):
    return render(request, "fila/grade_aluno.html")

@perfil_requerido("aluno")
def fila_aluno(request):
    perfil = request.user.perfil_fdca  # ficha do aluno logado (related_name do model Perfil)
    hoje = timezone.localdate()

    # 1) o aluno já está em alguma fila? (vale também se o atendimento foi pausado)
    meu_item = (
        ItemFila.objects.filter(
            aluno=request.user,
            status__in=NA_FILA,
            atendimento__status__in=ABERTOS,
        )
        .select_related("atendimento__turma")
        .first()
    )

    # 2) se já está, o atendimento é o do item; se não, procura onde ele pode entrar
    if meu_item:
        atendimento = meu_item.atendimento
    else:
        atendimento = _atendimento_para_entrar(perfil.turma, hoje)

    if request.method == "POST":
        form = EntrarFilaForm(request.POST)  # formulário preenchido com o que foi enviado
        if form.is_valid():
            if meu_item:
                form.add_error(None, "Você já está na fila deste atendimento.")
            elif atendimento is None:
                form.add_error(None, "Não há atendimento aberto para a sua turma agora.")
            elif (
                ItemFila.objects.filter(atendimento=atendimento, status__in=NA_FILA).count()
                >= atendimento.vagas
            ):
                form.add_error(None, "A fila deste atendimento está cheia.")
            else:
                item = form.save(commit=False)  # monta o ItemFila, mas ainda NÃO grava no banco
                item.atendimento = atendimento  # em qual fila o aluno está entrando
                item.aluno = request.user  # quem está entrando (o usuário logado)
                try:
                    with transaction.atomic():
                        item.save()  # agora sim grava
                except IntegrityError:
                    # o banco recusou: o aluno já tem um item ativo neste atendimento
                    form.add_error(None, "Você já está na fila deste atendimento.")
                else:
                    return redirect("fila_aluno")  # evita reenviar o formulário ao atualizar a página
    else:
        form = EntrarFilaForm()  # primeira visita: formulário vazio

    # se chegou aqui, ou é GET ou o POST tinha erros (o form carrega os erros)
    return render(request, "fila/fila_aluno.html", {
        "form": form,
        "atendimento": atendimento,
        "meu_item": meu_item,
    })

@perfil_requerido("aluno")
@require_POST  # só aceita POST: sair da fila altera dados, então não pode ser um link comum
def sair_fila(request):
    # marca como "desistiu" o item do aluno logado que ainda está aguardando
    # (só em atendimentos que não terminaram: o histórico de um atendimento encerrado não muda)
    ItemFila.objects.filter(
        aluno=request.user,
        status=ItemFila.STATUS_AGUARDANDO,
        atendimento__status__in=ABERTOS,
    ).update(status=ItemFila.STATUS_DESISTIU)
    return redirect("grade_aluno")  # volta para a grade de horários


# ----------------------------------------------------------------------
# PROFESSOR
# ----------------------------------------------------------------------

def _montar_grade(atendimentos, segunda):
    """Monta as linhas da grade semanal: cada célula é a lista de atendimentos daquele dia/faixa."""
    linhas = []
    for inicio_faixa, fim_faixa in FAIXAS_GRADE:
        celulas = []
        for dia in range(5):
            data = segunda + timedelta(days=dia)
            celulas.append([
                a for a in atendimentos
                if a.data == data and inicio_faixa <= a.inicio < fim_faixa
            ])
        linhas.append({"hora": inicio_faixa, "celulas": celulas})
        if inicio_faixa == time(8, 30):
            linhas.append({"intervalo": True})  # linha "Intervalo · 09:15 – 09:30"
    return linhas


@perfil_requerido("professor")
def grade_professor(request):
    hoje = timezone.localdate()
    segunda = hoje - timedelta(days=hoje.weekday())  # segunda-feira desta semana

    # quantos alunos estão na fila de cada atendimento
    na_fila = Count("itens", filter=Q(itens__status__in=NA_FILA))
    meus = (
        Atendimento.objects.filter(professor=request.user)
        .select_related("turma")
        .annotate(n_fila=na_fila)
    )

    da_semana = list(
        meus.filter(data__range=(segunda, segunda + timedelta(days=4)), status__in=ABERTOS)
    )
    proximos = meus.filter(
        Q(status__in=[Atendimento.STATUS_ATIVO, Atendimento.STATUS_PAUSADO])
        | Q(status=Atendimento.STATUS_AGENDADO, data__gte=hoje)
    )
    dias = [
        {"nome": nome, "data": segunda + timedelta(days=i)}
        for i, nome in enumerate(DIAS_SEMANA)
    ]

    return render(request, "fila/grade_professor.html", {
        "grade": _montar_grade(da_semana, segunda),
        "dias": dias,
        "proximos": proximos,
    })


@perfil_requerido("professor")
def turma_nova(request):
    if request.method == "POST":
        form = TurmaForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect("turma_nova")  # recarrega a página já com a turma na lista
    else:
        form = TurmaForm()
    return render(request, "fila/turma_nova.html", {
        "form": form,
        "turmas": Turma.objects.all(),
    })


@perfil_requerido("professor")
def atendimento_novo(request):
    if request.method == "POST":
        form = AtendimentoForm(request.POST)
        if form.is_valid():
            atendimento = form.save(commit=False)  # o form não tem o campo professor
            atendimento.professor = request.user  # o dono do atendimento é quem está logado
            atendimento.save()
            return redirect("painel_professor", atendimento_id=atendimento.id)
    else:
        form = AtendimentoForm()
    return render(request, "fila/atendimento_novo.html", {
        "form": form,
        "tem_turmas": Turma.objects.exists(),
    })


@perfil_requerido("professor")
def painel_professor(request, atendimento_id):
    # só o professor dono do atendimento consegue abrir o painel (senão, 404)
    atendimento = get_object_or_404(Atendimento, pk=atendimento_id, professor=request.user)

    # atendimento que já terminou não tem painel (o histórico virá depois)
    if atendimento.status in (Atendimento.STATUS_ENCERRADO, Atendimento.STATUS_CANCELADO):
        return redirect("grade_professor")

    erro = None
    if request.method == "POST":
        acao = request.POST.get("acao")
        # ids dos alunos marcados nas caixinhas (ignora qualquer valor que não seja número)
        ids = [int(i) for i in request.POST.getlist("selecionados") if i.isdigit()]
        itens = ItemFila.objects.filter(atendimento=atendimento)

        if acao == "iniciar":
            if atendimento.status != Atendimento.STATUS_AGENDADO:
                erro = "Este atendimento já foi iniciado."
            elif atendimento.data != timezone.localdate():
                erro = "Só é possível iniciar o atendimento no dia marcado."
            else:
                atendimento.status = Atendimento.STATUS_ATIVO
                atendimento.save(update_fields=["status"])
                return redirect("painel_professor", atendimento_id=atendimento.id)

        elif acao == "retomar":
            if atendimento.status != Atendimento.STATUS_PAUSADO:
                erro = "Só é possível retomar um atendimento pausado."
            else:
                atendimento.status = Atendimento.STATUS_ATIVO
                atendimento.save(update_fields=["status"])
                return redirect("painel_professor", atendimento_id=atendimento.id)

        elif acao == "pausar":
            if atendimento.status != Atendimento.STATUS_ATIVO:
                erro = "Só é possível pausar um atendimento ativo."
            else:
                atendimento.status = Atendimento.STATUS_PAUSADO
                atendimento.save(update_fields=["status"])
                return redirect("painel_professor", atendimento_id=atendimento.id)

        elif acao == "chamar":
            if atendimento.status != Atendimento.STATUS_ATIVO:
                erro = "Só é possível chamar alunos com o atendimento ativo."
            elif not ids:
                erro = "Selecione pelo menos um aluno."
            else:
                itens.filter(pk__in=ids, status=ItemFila.STATUS_AGUARDANDO).update(
                    status=ItemFila.STATUS_CHAMADO,
                    chamado_em=timezone.now(),
                )
                return redirect("painel_professor", atendimento_id=atendimento.id)

        elif acao == "ausente":
            if not ids:
                erro = "Selecione pelo menos um aluno."
            else:
                itens.filter(pk__in=ids, status__in=NA_FILA).update(
                    status=ItemFila.STATUS_AUSENTE
                )
                return redirect("painel_professor", atendimento_id=atendimento.id)

        elif acao == "cancelar":
            if atendimento.status != Atendimento.STATUS_AGENDADO:
                erro = "Só é possível cancelar um atendimento que ainda não começou."
            else:
                atendimento.status = Atendimento.STATUS_CANCELADO
                atendimento.save(update_fields=["status"])
                return redirect("grade_professor")

        elif acao == "encerrar":
            form_encerrar = EncerrarAtendimentoForm(request.POST)
            if atendimento.status not in (Atendimento.STATUS_ATIVO, Atendimento.STATUS_PAUSADO):
                erro = "Só é possível encerrar um atendimento ativo ou pausado."
            elif not form_encerrar.is_valid():
                erro = "Informe o resumo das dúvidas para encerrar o atendimento."
            else:
                with transaction.atomic():
                    # lista de presença: quem foi chamado vira "atendido" ou "ausente"
                    chamados = list(itens.filter(status=ItemFila.STATUS_CHAMADO))
                    for item in chamados:
                        if request.POST.get(f"presenca_{item.id}") == "ausente":
                            item.status = ItemFila.STATUS_AUSENTE
                        else:
                            item.status = ItemFila.STATUS_ATENDIDO
                    ItemFila.objects.bulk_update(chamados, ["status"])

                    atendimento.resumo = form_encerrar.cleaned_data["resumo"]
                    atendimento.comentario = form_encerrar.cleaned_data["comentario"]
                    atendimento.status = Atendimento.STATUS_ENCERRADO
                    atendimento.encerrado_em = timezone.now()
                    atendimento.save()
                return redirect("grade_professor")

        else:
            erro = "Ação inválida."

    # alunos que ocupam lugar na fila, na ordem de chegada (o Meta do model já ordena)
    lista = list(
        ItemFila.objects.filter(atendimento=atendimento, status__in=NA_FILA)
        .select_related("aluno__perfil_fdca")
    )
    # "enviada antecipadamente": dúvida registrada antes do horário marcado do atendimento
    inicio_previsto = timezone.make_aware(datetime.combine(atendimento.data, atendimento.inicio))
    for item in lista:
        item.antecipada = item.criado_em < inicio_previsto

    if atendimento.status == Atendimento.STATUS_AGENDADO:
        template = "fila/painel_professor_nao_iniciado.html"
    else:
        template = "fila/painel_professor.html"

    return render(request, template, {
        "atendimento": atendimento,
        "itens": lista,
        "chamados": [i for i in lista if i.status == ItemFila.STATUS_CHAMADO],
        "n_fila": len(lista),
        "erro": erro,
    })


@perfil_requerido("professor")
def historico(request):
    return render(request, "fila/historico.html")


@perfil_requerido("professor")
def historico_detalhe(request):
    return render(request, "fila/historico_detalhe.html")