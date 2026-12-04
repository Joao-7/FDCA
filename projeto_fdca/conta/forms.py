from django import forms
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.forms import PasswordResetForm
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction

from .models import Perfil, Turma

# modelo de usuário configurado no projeto (o mesmo do AUTH_USER_MODEL usado em models.py)
User = get_user_model()


class LoginForm(forms.Form):
    matricula = forms.CharField(max_length=30)
    senha = forms.CharField(widget=forms.PasswordInput)

    def clean(self):
        dados = super().clean()
        matricula = dados.get("matricula", "").strip()
        senha = dados.get("senha")
        if not matricula or not senha:
            return dados

        # 1. acha a ficha (Perfil) pela matrícula
        perfil = Perfil.objects.select_related("usuario").filter(matricula=matricula).first()

        # 2. confere a senha do usuário ligado a essa ficha
        usuario = None
        if perfil:
            usuario = authenticate(username=perfil.usuario.username, password=senha)

        if usuario is None:
            raise forms.ValidationError("Matrícula ou senha inválidas.")

        # guarda para a view usar (login e redirecionamento)
        self.usuario = usuario
        self.perfil = perfil
        return dados


class PerfilEdicaoForm(forms.Form):
    """Permite editar os dados pessoais sem alterar matrícula, tipo ou turma."""
    nome = forms.CharField(
        label="Nome completo",
        max_length=150,
        widget=forms.TextInput(attrs={"class": "input", "autocomplete": "name"}),
    )
    email = forms.EmailField(
        label="E-mail",
        widget=forms.EmailInput(attrs={"class": "input", "autocomplete": "email"}),
    )

    def __init__(self, *args, usuario, **kwargs):
        self.usuario = usuario
        super().__init__(*args, **kwargs)
        self.fields["nome"].initial = usuario.get_full_name() or usuario.username
        self.fields["email"].initial = usuario.email

    def clean_nome(self):
        nome = self.cleaned_data["nome"].strip()
        if not nome:
            raise ValidationError("Informe o seu nome completo.")
        return nome

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exclude(pk=self.usuario.pk).exists():
            raise ValidationError("Este e-mail já está associado a outra conta.")
        return email

    def save(self):
        self.usuario.first_name = self.cleaned_data["nome"]
        self.usuario.last_name = ""
        self.usuario.email = self.cleaned_data["email"]
        self.usuario.save(update_fields=["first_name", "last_name", "email"])
        return self.usuario


class RecuperarSenhaForm(PasswordResetForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["email"].widget.attrs.update({
            "class": "input",
            "autocomplete": "email",
            "placeholder": "E-mail cadastrado na conta",
        })


class CadastroForm(forms.Form):
    """Formulário da tela de criação de conta."""

    nome = forms.CharField(
        label="Nome",
        max_length=150,
        widget=forms.TextInput(attrs={
            "class": "input",
            "placeholder": "Digite seu nome completo",
            "autocomplete": "name",
            "autofocus": True,
        }),
    )
    email = forms.EmailField(  # EmailField valida o formato do e-mail
        label="E-mail",
        widget=forms.EmailInput(attrs={
            "class": "input",
            "placeholder": "Digite seu e-mail",
            "autocomplete": "email",
        }),
    )
    matricula = forms.CharField(
        label="Matrícula",
        max_length=30,
        widget=forms.TextInput(attrs={
            "class": "input",
            "placeholder": "Digite sua matrícula",
            "autocomplete": "username",
        }),
    )
    tipo = forms.ChoiceField(
        label="Tipo de conta",
        choices=Perfil.TIPO_CHOICES,  # mesma lista do model: se mudar lá, muda aqui
        widget=forms.Select(attrs={"class": "input"}),
    )
    turma = forms.ModelChoiceField(
        label="Turma",
        queryset=Turma.objects.all(),  # as turmas cadastradas pelo professor
        required=False,  # só é obrigatória para aluno (a regra está no clean)
        empty_label="Selecione sua turma",
        widget=forms.Select(attrs={"class": "input"}),
    )
    senha = forms.CharField(
        label="Senha",
        widget=forms.PasswordInput(attrs={
            "class": "input",
            "placeholder": "Crie uma senha",
            "autocomplete": "new-password",
        }),
    )
    confirmar_senha = forms.CharField(
        label="Confirmar senha",
        widget=forms.PasswordInput(attrs={
            "class": "input",
            "placeholder": "Digite a senha novamente",
            "autocomplete": "new-password",
        }),
    )

    # --- validações de campo único (rodam automaticamente: clean_<campo>) ---

    def clean_matricula(self):
        matricula = self.cleaned_data["matricula"].strip()
        # a matrícula será o username, então precisa ser única nas duas tabelas
        if (
            Perfil.objects.filter(matricula=matricula).exists()
            or User.objects.filter(username=matricula).exists()
        ):
            raise ValidationError("Já existe uma conta com esta matrícula.")
        return matricula

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError("Já existe uma conta com este e-mail.")
        return email

    # --- validação que compara campos entre si ---

    def clean(self):
        dados = super().clean()
        senha = dados.get("senha")
        confirmar = dados.get("confirmar_senha")

        if senha:
            # usuário temporário (não é salvo) para o Django comparar a senha
            # com nome/e-mail/matrícula e recusar senhas parecidas com eles
            usuario_temp = User(
                username=dados.get("matricula", ""),
                email=dados.get("email", ""),
                first_name=dados.get("nome", ""),
            )
            try:
                validate_password(senha, user=usuario_temp)
            except ValidationError as erro:
                self.add_error("senha", erro)

        if senha and confirmar and senha != confirmar:
            self.add_error("confirmar_senha", "As senhas não coincidem.")

        # aluno precisa escolher a turma (professor não)
        if (
            dados.get("tipo") == Perfil.TIPO_ALUNO
            and not dados.get("turma")
            and "turma" not in self.errors
        ):
            if Turma.objects.exists():
                self.add_error("turma", "Selecione a sua turma.")
            else:
                self.add_error(
                    "turma",
                    "Ainda não há turmas cadastradas. Peça ao professor para cadastrar a sua turma.",
                )

        return dados

    # --- gravação no banco ---

    def save(self):
        """Cria o User e o Perfil juntos. Chamar só depois de is_valid()."""
        dados = self.cleaned_data
        # a turma só vale para aluno; professor fica sem turma
        turma = dados.get("turma") if dados["tipo"] == Perfil.TIPO_ALUNO else None
        with transaction.atomic():
            usuario = User.objects.create_user(
                username=dados["matricula"],
                email=dados["email"],
                password=dados["senha"],  # create_user criptografa a senha
                first_name=dados["nome"],
            )
            Perfil.objects.create(
                usuario=usuario,
                matricula=dados["matricula"],
                tipo=dados["tipo"],
                turma=turma,
            )
        return usuario
