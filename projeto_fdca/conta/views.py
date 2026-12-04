from django.contrib import messages
from django.contrib.auth import login, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.shortcuts import render, redirect, get_object_or_404

from .forms import CadastroForm, LoginForm, PerfilEdicaoForm
from .models import Perfil

def login_view(request):
    form = LoginForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        login(request, form.usuario)
        if form.perfil.tipo == Perfil.TIPO_PROFESSOR:
            return redirect("atendimentos_professor")
        return redirect("atendimentos_aluno")

    # O template mostra a variável "erro" na caixa vermelha; o login continua a exigir matrícula.
    erro = None
    if request.method == "POST":
        erro = next(iter(form.non_field_errors()), None)
        if not erro:
            erro = "Informe sua matrícula e senha."
    return render(request, "conta/login.html", {"erro": erro})


def cadastro_view(request):
    if request.method == "POST":
        form = CadastroForm(request.POST)  # formulário preenchido com o que foi enviado
        if form.is_valid():
            form.save()  # cria User + Perfil no banco
            # o aviso aparece como "toast" na tela de login (o base.html mostra as mensagens)
            messages.success(request, "Conta criada! Entre com a sua matrícula e senha.")
            return redirect("login")
    else:
        form = CadastroForm()  # primeira visita: formulário vazio

    # se chegou aqui, ou é GET ou o POST tinha erros (o form carrega os erros)
    return render(request, "conta/cadastro.html", {"form": form})


@login_required
def perfil_editar(request):
    perfil = get_object_or_404(Perfil, usuario=request.user)
    form = PerfilEdicaoForm(request.POST or None, usuario=request.user)

    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Os seus dados foram atualizados.")
        return redirect("perfil_editar")

    return render(request, "conta/perfil/perfil.html", {"form": form, "perfil": perfil})


@login_required
def alterar_senha(request):
    form = PasswordChangeForm(user=request.user, data=request.POST or None)
    for nome, campo in form.fields.items():
        campo.widget.attrs.setdefault("class", "input")
        if nome == "old_password":
            campo.widget.attrs.setdefault("autocomplete", "current-password")
        else:
            campo.widget.attrs.setdefault("autocomplete", "new-password")

    if request.method == "POST" and form.is_valid():
        usuario = form.save()
        update_session_auth_hash(request, usuario)
        messages.success(request, "A sua senha foi alterada.")
        return redirect("perfil_editar")

    return render(request, "conta/perfil/alterar_senha.html", {"form": form})
