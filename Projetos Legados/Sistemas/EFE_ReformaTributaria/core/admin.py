from django.contrib import admin

from .models import (
    ClientePrincipal,
    Empresa,
    Fornecedor,
    NotaConsultor,
    PlanoAcao,
    Profile,
    Questionario,
    UserRole,
)


class QuestionarioInline(admin.StackedInline):
    model = Questionario
    extra = 0


@admin.register(Empresa)
class EmpresaAdmin(admin.ModelAdmin):
    list_display = ("razao_social", "cnpj", "segmento", "cidade", "estado", "status", "consultores_lista", "updated_at")
    list_filter = ("status", "estado", "segmento", "regime_atual")
    search_fields = ("razao_social", "nome_fantasia", "cnpj", "responsavel")
    inlines = [QuestionarioInline]

    @admin.display(description="Consultores")
    def consultores_lista(self, obj):
        return ", ".join(u.email or u.username for u in obj.consultores.all()) or "—"


@admin.register(Questionario)
class QuestionarioAdmin(admin.ModelAdmin):
    list_display = ("empresa", "etapa_atual", "concluido", "score_geral", "classificacao_risco", "modelo_recomendado")
    list_filter = ("concluido", "classificacao_risco", "modelo_recomendado")


@admin.register(UserRole)
class UserRoleAdmin(admin.ModelAdmin):
    list_display = ("user", "role")
    list_filter = ("role",)


admin.site.register([Profile, ClientePrincipal, Fornecedor, PlanoAcao, NotaConsultor])
admin.site.site_header = "EFE Reforma Tributária"
admin.site.site_title = "EFE"
admin.site.index_title = "Administração"
