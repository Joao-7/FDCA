from datetime import datetime

from django.contrib import messages
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from conta.decorators import perfil_requerido
from conta.models import Perfil, Turma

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



# ----------------------------------------------------------------------
# FUNÇÕES AUXILIARES (usadas por aluno e professor)
# ----------------------------------------------------------------------

def _plural(n, singular, plural):
    """_plural(2, "aluno", "alunos") -> "2 alunos" """
    return f"{n} {singular if n == 1 else plural}"


def _contagem_na_fila():
    """Anotação que conta, para cada atendimento, os alunos que estão na fila."""
    return Count("itens", filter=Q(itens__status__in=NA_FILA))


def _destino_botao_voltar(request):
    """Manda cada perfil à sua área; visitantes sem sessão voltam ao login."""
    if not request.user.is_authenticated:
        return reverse("login"), "Voltar para entrar"

    perfil = getattr(request.user, "perfil_fdca", None)
    if perfil and perfil.tipo == Perfil.TIPO_ALUNO:
        return reverse("atendimentos_aluno"), "Voltar para atendimentos"
    if perfil and perfil.tipo == Perfil.TIPO_PROFESSOR:
        return reverse("atendimentos_professor"), "Voltar para atendimentos"
    return reverse("login"), "Voltar"


def sobre(request):
    url_voltar, texto_voltar = _destino_botao_voltar(request)
    return render(request, "fila/institucional/sobre.html", {
        "url_voltar": url_voltar,
        "texto_voltar": texto_voltar,
    })


def ajuda(request):
    url_voltar, texto_voltar = _destino_botao_voltar(request)
    return render(request, "fila/institucional/ajuda.html", {
        "url_voltar": url_voltar,
        "texto_voltar": texto_voltar,
    })


# ----------------------------------------------------------------------
# ALUNO
# ----------------------------------------------------------------------

def _meu_item(usuario):
    """Item em que o aluno está na fila agora (vale também se o atendimento foi pausado)."""
    return (
        ItemFila.objects.filter(
            aluno=usuario,
            status__in=NA_FILA,
            atendimento__status__in=ABERTOS,
        )
        .select_related("atendimento__turma")
        .first()
    )


def _avisos_pendentes(usuario):
    """Chamados ainda ativos que o aluno pode consultar na área de avisos."""
    return (
        ItemFila.objects.filter(
            aluno=usuario,
            status=ItemFila.STATUS_CHAMADO,
            atendimento__status__in=[Atendimento.STATUS_ATIVO, Atendimento.STATUS_PAUSADO],
        )
        .select_related("atendimento__turma", "atendimento__professor")
        .order_by("-chamado_em", "-id")
    )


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


def _atendimento_escolhido(turma, aula_id, hoje):
    """Atendimento que o aluno escolheu na grade (campo aula_id do modal), se ele puder entrar nele."""
    if turma is None or not str(aula_id).isdigit():
        return None
    return Atendimento.objects.filter(
        pk=int(aula_id),
        turma=turma,  # só atendimentos da turma do próprio aluno
        data__gte=hoje,
        status__in=[Atendimento.STATUS_AGENDADO, Atendimento.STATUS_ATIVO],
    ).first()


def _marcar_para_aluno(atendimentos, meu_item, hoje):
    """Acrescenta em cada atendimento o que a grade do aluno precisa saber para desenhar a célula."""
    for a in atendimentos:
        a.eh_meu = bool(meu_item and meu_item.atendimento_id == a.id)
        aberto = a.status in (Atendimento.STATUS_AGENDADO, Atendimento.STATUS_ATIVO) and a.data >= hoje
        a.pode_entrar = aberto and meu_item is None
        a.em_outra_fila = aberto and meu_item is not None and not a.eh_meu
    return atendimentos


@perfil_requerido("aluno")
def atendimentos_aluno(request):
    perfil = request.user.perfil_fdca
    hoje = timezone.localdate()
    meu_item = _meu_item(request.user)

    da_turma = (
        Atendimento.objects.filter(turma=perfil.turma, status__in=ABERTOS, data__gte=hoje)
        .select_related("professor", "turma")
        .annotate(n_fila=_contagem_na_fila())
        .order_by("data", "inicio")
    )
    proximos = _marcar_para_aluno(list(da_turma), meu_item, hoje)

    return render(request, "fila/aluno/atendimentos.html", {
        "proximos": proximos,
        "meu_item": meu_item,
        "sem_turma": perfil.turma is None,
        "avisos_count": _avisos_pendentes(request.user).count(),
    })


@perfil_requerido("aluno")
def fila_aluno(request):
    perfil = request.user.perfil_fdca  # ficha do aluno logado (related_name do model Perfil)
    hoje = timezone.localdate()

    # 1) o aluno já está em alguma fila?
    meu_item = _meu_item(request.user)

    # 2) qual é o atendimento: o do item, o escolhido na grade ou o que estiver aberto para a turma
    if meu_item:
        atendimento = meu_item.atendimento
    elif request.method == "POST" and request.POST.get("aula_id"):
        atendimento = _atendimento_escolhido(perfil.turma, request.POST["aula_id"], hoje)
    else:
        atendimento = _atendimento_para_entrar(perfil.turma, hoje)

    # 3) quem está na fila desse atendimento: quem foi chamado primeiro, depois por ordem de chegada
    fila = []
    posicao = None
    if atendimento:
        itens = ItemFila.objects.filter(
            atendimento=atendimento, status__in=NA_FILA
        ).select_related("aluno")
        fila = sorted(itens, key=lambda i: (i.status != ItemFila.STATUS_CHAMADO, i.criado_em, i.id))
        for pos, item in enumerate(fila, start=1):
            item.e_meu = item.aluno_id == request.user.id
            if item.e_meu:
                posicao = pos

    if request.method == "POST":
        form = EntrarFilaForm(request.POST)  # formulário preenchido com o que foi enviado
        if form.is_valid():
            if meu_item:
                erro = "Você já está na fila deste atendimento."
            elif atendimento is None:
                erro = "Não há atendimento aberto para a sua turma agora."
            else:
                item = form.save(commit=False)  # monta o ItemFila, mas ainda NÃO grava no banco
                item.atendimento = atendimento  # em qual fila o aluno está entrando
                item.aluno = request.user  # quem está entrando (o usuário logado)
                erro = None
                try:
                    with transaction.atomic():
                        # trava a linha do atendimento para evitar condição de corrida no limite de vagas
                        atendimento_locked = Atendimento.objects.select_for_update().get(pk=atendimento.pk)
                        ocupadas = ItemFila.objects.filter(
                            atendimento=atendimento_locked,
                            status__in=NA_FILA,
                        ).count()
                        if ocupadas >= atendimento_locked.vagas:
                            erro = "A fila deste atendimento está cheia."
                        else:
                            item.save()  # agora sim grava
                except IntegrityError:
                    # o banco recusou: o aluno já tem um item ativo neste atendimento
                    erro = "Você já está na fila deste atendimento."
                else:
                    if erro is None:
                        if atendimento.status == Atendimento.STATUS_AGENDADO:
                            messages.success(request, "Dúvida enviada! Você será chamado quando o professor iniciar o CA.")
                        else:
                            messages.success(request, "Você entrou na fila.")
                        return redirect("fila_aluno")  # evita reenviar o formulário ao atualizar a página
            # regra de negócio recusada: o aviso aparece como toast na tela da fila
            messages.error(request, erro)
            return redirect("fila_aluno")
        # formulário inválido (dúvida vazia ou longa demais): cai no render com os erros do campo
    else:
        form = EntrarFilaForm()  # primeira visita: formulário vazio

    return render(request, "fila/aluno/fila.html", {
        "form": form,
        "atendimento": atendimento,
        "meu_item": meu_item,
        "fila": fila,
        "total": len(fila),
        "posicao": posicao,
        "avisos_count": _avisos_pendentes(request.user).count(),
    })


@perfil_requerido("aluno")
@require_POST  # só aceita POST: sair da fila altera dados, então não pode ser um link comum
def sair_fila(request):
    # marca como "desistiu" o item do aluno logado que ainda está aguardando
    # (só em atendimentos que não terminaram: o histórico de um atendimento encerrado não muda)
    saiu = ItemFila.objects.filter(
        aluno=request.user,
        status=ItemFila.STATUS_AGUARDANDO,
        atendimento__status__in=ABERTOS,
    ).update(status=ItemFila.STATUS_DESISTIU)
    if saiu:
        messages.success(request, "Você saiu da fila.")
    else:
        messages.error(request, "Não é possível sair da fila agora.")
    return redirect("atendimentos_aluno")  # volta para a lista de atendimentos


# ----------------------------------------------------------------------
# PROFESSOR
# ----------------------------------------------------------------------

@perfil_requerido("professor")
def atendimentos_professor(request):
    hoje = timezone.localdate()
    proximos = (
        Atendimento.objects.filter(professor=request.user)
        .filter(
            Q(status__in=[Atendimento.STATUS_ATIVO, Atendimento.STATUS_PAUSADO])
            | Q(status=Atendimento.STATUS_AGENDADO, data__gte=hoje)
        )
        .select_related("turma")
        .annotate(n_fila=_contagem_na_fila())
        .order_by("data", "inicio")
    )
    return render(request, "fila/professor/atendimentos.html", {"proximos": proximos})

@perfil_requerido("professor")
def turma_criar(request):
    if request.method == "POST":
        form = TurmaForm(request.POST)
        if form.is_valid():
            turma = form.save()
            messages.success(request, f"Turma {turma.nome} cadastrada.")
            return redirect("turma_criar")  # recarrega a página já com a turma na lista
    else:
        form = TurmaForm()
    return render(request, "fila/professor/turma_form.html", {
        "form": form,
        "turmas": Turma.objects.all(),
    })


@perfil_requerido("professor")
def atendimento_criar(request):
    if request.method == "POST":
        form = AtendimentoForm(request.POST)
        if form.is_valid():
            atendimento = form.save(commit=False)
            atendimento.professor = request.user
            atendimento.save()
            messages.success(request, "Atendimento criado. Os alunos da turma já podem enviar dúvidas.")
            return redirect("painel_atendimento", atendimento_id=atendimento.id)
    else:
        form = AtendimentoForm()
    return render(request, "fila/professor/atendimento_form.html", {
        "form": form,
        "tem_turmas": Turma.objects.exists(),
    })


@perfil_requerido("professor")
def atendimento_editar(request, atendimento_id):
    # só dá para editar um atendimento que ainda não começou e que é do professor logado
    atendimento = get_object_or_404(
        Atendimento,
        pk=atendimento_id,
        professor=request.user,
        status=Atendimento.STATUS_AGENDADO,
    )
    if request.method == "POST":
        form = AtendimentoForm(request.POST, instance=atendimento) # instance = edita em vez de criar
        if form.is_valid():
            form.save()
            messages.success(request, "Atendimento atualizado.")
            return redirect("painel_atendimento", atendimento_id=atendimento.id)
    else:
        form = AtendimentoForm(instance=atendimento)  # formulário já vem preenchido
    return render(request, "fila/professor/atendimento_form.html", {
        "form": form,
        "tem_turmas": True,
        "editando": True,
        "atendimento": atendimento,
    })


@perfil_requerido("professor")
@require_POST  # excluir altera dados: só aceita POST
def atendimento_excluir(request, atendimento_id):
    atendimento = get_object_or_404(
        Atendimento,
        pk=atendimento_id,
        professor=request.user,
        status=Atendimento.STATUS_AGENDADO,  # atendimento ativo/encerrado não se apaga (histórico)
    )
    atendimento.delete()  # as dúvidas (ItemFila) ligadas a ele são apagadas junto (CASCADE)
    messages.success(request, "Atendimento excluído.")
    return redirect("atendimentos_professor")


@perfil_requerido("professor")
def painel_atendimento(request, atendimento_id):
    # só o professor dono do atendimento consegue abrir o painel (senão, 404)
    atendimento = get_object_or_404(Atendimento, pk=atendimento_id, professor=request.user)

    # atendimento que já terminou não tem painel: está no histórico
    if atendimento.status in (Atendimento.STATUS_ENCERRADO, Atendimento.STATUS_CANCELADO):
        return redirect("atendimentos_professor")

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
                messages.success(request, "Atendimento iniciado.")
                return redirect("painel_atendimento", atendimento_id=atendimento.id)

        elif acao == "retomar":
            if atendimento.status != Atendimento.STATUS_PAUSADO:
                erro = "Só é possível retomar um atendimento pausado."
            else:
                atendimento.status = Atendimento.STATUS_ATIVO
                atendimento.save(update_fields=["status"])
                messages.success(request, "Atendimento retomado.")
                return redirect("painel_atendimento", atendimento_id=atendimento.id)

        elif acao == "pausar":
            if atendimento.status != Atendimento.STATUS_ATIVO:
                erro = "Só é possível pausar um atendimento ativo."
            else:
                atendimento.status = Atendimento.STATUS_PAUSADO
                atendimento.save(update_fields=["status"])
                messages.success(request, "Atendimento pausado.")
                return redirect("painel_atendimento", atendimento_id=atendimento.id)

        elif acao == "chamar":
            if atendimento.status != Atendimento.STATUS_ATIVO:
                erro = "Só é possível chamar alunos com o atendimento ativo."
            elif not ids:
                erro = "Selecione pelo menos um aluno."
            else:
                n = itens.filter(pk__in=ids, status=ItemFila.STATUS_AGUARDANDO).update(
                    status=ItemFila.STATUS_CHAMADO,
                    chamado_em=timezone.now(),
                )
                messages.success(request, f"{_plural(n, 'aluno chamado', 'alunos chamados')}.")
                return redirect("painel_atendimento", atendimento_id=atendimento.id)

        elif acao == "ausente":
            if not ids:
                erro = "Selecione pelo menos um aluno."
            else:
                n = itens.filter(pk__in=ids, status__in=NA_FILA).update(
                    status=ItemFila.STATUS_AUSENTE
                )
                messages.success(request, f"{_plural(n, 'aluno marcado', 'alunos marcados')} como ausente.")
                return redirect("painel_atendimento", atendimento_id=atendimento.id)

        elif acao == "cancelar":
            if atendimento.status != Atendimento.STATUS_AGENDADO:
                erro = "Só é possível cancelar um atendimento que ainda não começou."
            else:
                atendimento.status = Atendimento.STATUS_CANCELADO
                atendimento.save(update_fields=["status"])
                messages.success(request, "Atendimento cancelado.")
                return redirect("atendimentos_professor")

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
                messages.success(request, "Atendimento encerrado. Registro salvo no histórico.")
                return redirect("atendimentos_professor")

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
        template = "fila/professor/painel_nao_iniciado.html"
    else:
        template = "fila/professor/painel.html"

    return render(request, template, {
        "atendimento": atendimento,
        "itens": lista,
        "chamados": [i for i in lista if i.status == ItemFila.STATUS_CHAMADO],
        "n_fila": len(lista),
        "erro": erro,
    })


@perfil_requerido("professor")
def historico(request):
    encerrados = Atendimento.objects.filter(
        professor=request.user, status=Atendimento.STATUS_ENCERRADO
    )
    # opções do filtro: as disciplinas que o professor já encerrou
    disciplinas = list(
        encerrados.order_by().values_list("disciplina", flat=True).distinct().order_by("disciplina")
    )
    disciplina_atual = request.GET.get("disciplina", "")
    if disciplina_atual in disciplinas:
        encerrados = encerrados.filter(disciplina=disciplina_atual)
    else:
        disciplina_atual = ""  # valor que não existe na lista é ignorado

    atendimentos = list(
        encerrados.select_related("turma")
        .annotate(
            presentes=Count("itens", filter=Q(itens__status=ItemFila.STATUS_ATENDIDO)),
            ausentes=Count("itens", filter=Q(itens__status=ItemFila.STATUS_AUSENTE)),
        )
        .order_by("-data", "-inicio")
    )
    return render(request, "fila/professor/historico/lista.html", {
        "atendimentos": atendimentos,
        "total": len(atendimentos),
        "disciplinas": disciplinas,
        "disciplina_atual": disciplina_atual,
    })


@perfil_requerido("professor")
def historico_detalhe(request, atendimento_id):
    # só atendimento encerrado e do próprio professor
    atendimento = get_object_or_404(
        Atendimento,
        pk=atendimento_id,
        professor=request.user,
        status=Atendimento.STATUS_ENCERRADO,
    )
    itens = list(atendimento.itens.select_related("aluno__perfil_fdca"))

    if request.method == "POST":
        # um comentário por aluno (campos comentario_<id>) e o comentário geral
        for item in itens:
            campo = f"comentario_{item.id}"
            if campo in request.POST:
                item.comentario = request.POST[campo].strip()
        ItemFila.objects.bulk_update(itens, ["comentario"])
        atendimento.comentario = request.POST.get("comentario_geral", "").strip()
        atendimento.save(update_fields=["comentario"])
        messages.success(request, "Comentários salvos.")
        return redirect("historico_detalhe", atendimento_id=atendimento.id)

    return render(request, "fila/professor/historico/detalhe.html", {
        "atendimento": atendimento,
        "itens": itens,
    })
