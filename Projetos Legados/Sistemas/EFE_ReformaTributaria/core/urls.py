from django.contrib.auth import views as auth_views
from django.urls import path

from . import views
from .forms import LoginForm

urlpatterns = [
    path("", views.home, name="home"),
    path("entrar/", auth_views.LoginView.as_view(template_name="registration/login.html", authentication_form=LoginForm), name="login"),
    path("sair/", auth_views.LogoutView.as_view(), name="logout"),
    path("criar-conta/", views.registro, name="registro"),
    path(
        "recuperar-senha/",
        auth_views.PasswordResetView.as_view(template_name="registration/password_reset_form.html"),
        name="password_reset",
    ),
    path(
        "recuperar-senha/enviado/",
        auth_views.PasswordResetDoneView.as_view(template_name="registration/password_reset_done.html"),
        name="password_reset_done",
    ),
    path(
        "nova-senha/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(template_name="registration/password_reset_confirm.html"),
        name="password_reset_confirm",
    ),
    path(
        "nova-senha/ok/",
        auth_views.PasswordResetCompleteView.as_view(template_name="registration/password_reset_complete.html"),
        name="password_reset_complete",
    ),
    path("painel/", views.painel, name="painel"),
    path("empresas/nova/", views.empresa_nova, name="empresa_nova"),
    path("empresas/<uuid:empresa_id>/editar/", views.empresa_editar, name="empresa_editar"),
    path("questionario/<uuid:empresa_id>/", views.questionario, name="questionario"),
    path("diagnostico/<uuid:empresa_id>/", views.diagnostico, name="diagnostico"),
    path("diagnostico/<uuid:empresa_id>/pdf/", views.relatorio_pdf, name="relatorio_pdf"),
    path("dashboard/", views.dashboard_admin, name="dashboard_admin"),
    path("crm/", views.crm, name="crm"),
    path("equipe-efe/", views.equipe_efe, name="equipe_efe"),
]
