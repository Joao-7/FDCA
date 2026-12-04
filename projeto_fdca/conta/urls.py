from django.urls import path
from django.urls import reverse_lazy
from django.contrib.auth import views as auth_views
from django.contrib.auth.views import LogoutView
from .forms import RecuperarSenhaForm
from . import views

urlpatterns = [
    path("", views.cadastro_view, name="cadastro"),
    path("login/", views.login_view, name="login"),
    path("perfil/", views.perfil_editar, name="perfil_editar"),
    path("senha/alterar/", views.alterar_senha, name="alterar_senha"),
    path(
        "senha/esqueci/",
        auth_views.PasswordResetView.as_view(
            form_class=RecuperarSenhaForm,
            template_name="conta/senha_redefinir_form.html",
            email_template_name="conta/senha_redefinir_email.html",
            subject_template_name="conta/senha_redefinir_assunto.txt",
            success_url=reverse_lazy("senha_redefinir_enviado"),
        ),
        name="senha_redefinir",
    ),
    path(
        "senha/esqueci/enviado/",
        auth_views.PasswordResetDoneView.as_view(
            template_name="conta/senha_redefinir_enviado.html",
        ),
        name="senha_redefinir_enviado",
    ),
    path(
        "senha/redefinir/concluido/",
        auth_views.PasswordResetCompleteView.as_view(
            template_name="conta/senha_redefinir_concluido.html",
        ),
        name="senha_redefinir_concluido",
    ),
    path(
        "senha/redefinir/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name="conta/senha_redefinir_confirmar.html",
            success_url=reverse_lazy("senha_redefinir_concluido"),
        ),
        name="senha_redefinir_confirmar",
    ),
    path("sair/", LogoutView.as_view(next_page="login"), name="logout"),
]
