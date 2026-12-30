from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.password_validation import validate_password

from .models import Empresa, NotaConsultor, PlanoAcao, UserRole
from .validators import somente_digitos, validar_cnpj

User = get_user_model()


class LoginForm(AuthenticationForm):
    error_messages = {
        "invalid_login": "E-mail ou senha inválidos.",
        "inactive": "Esta conta está desativada. Contate um administrador.",
    }


class RegistroForm(UserCreationForm):
    nome = forms.CharField(label="Nome completo", max_length=120)
    email = forms.EmailField(label="E-mail")

    class Meta:
        model = User
        fields = ("email", "nome")

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists() or User.objects.filter(username__iexact=email).exists():
            raise forms.ValidationError("Já existe uma conta cadastrada com este e-mail.")
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.username = self.cleaned_data["email"]
        user.email = self.cleaned_data["email"]
        user.first_name = self.cleaned_data["nome"][:150]
        user.is_active = True
        if commit:
            user.save()
        return user


class EquipeForm(forms.Form):
    nome = forms.CharField(label="Nome completo*", max_length=120)
    email = forms.EmailField(label="E-mail* ")
    papel = forms.ChoiceField(label="Tipo de acesso*", choices=[(UserRole.CONSULTOR, "Consultor"), (UserRole.ADMIN, "Administrador")])
    password1 = forms.CharField(label="Senha inicial*", widget=forms.PasswordInput)
    password2 = forms.CharField(label="Confirmar senha inicial*", widget=forms.PasswordInput)

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists() or User.objects.filter(username__iexact=email).exists():
            raise forms.ValidationError("Já existe uma conta cadastrada com este e-mail.")
        return email

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("password1") and cleaned.get("password2") and cleaned["password1"] != cleaned["password2"]:
            self.add_error("password2", "As senhas não correspondem.")
        if cleaned.get("password1"):
            try:
                validate_password(cleaned["password1"])
            except forms.ValidationError as error:
                self.add_error("password1", error)
        return cleaned

    def save(self):
        user = User.objects.create_user(
            username=self.cleaned_data["email"],
            email=self.cleaned_data["email"],
            first_name=self.cleaned_data["nome"][:150],
            password=self.cleaned_data["password1"],
            is_active=True,
        )
        user.profile.nome = self.cleaned_data["nome"]
        user.profile.email = user.email
        user.profile.save(update_fields=["nome", "email"])
        UserRole.objects.filter(user=user).delete()
        UserRole.objects.create(user=user, role=self.cleaned_data["papel"])
        return user


class EmpresaForm(forms.ModelForm):
    cliente_email = forms.EmailField(
        label="E-mail do cliente*",
        required=False,
        help_text="O cliente precisa ter uma conta cadastrada no sistema.",
    )

    class Meta:
        model = Empresa
        fields = [
            "cliente_email",
            "razao_social",
            "nome_fantasia",
            "cnpj",
            "segmento",
            "regime_atual",
            "enquadramento",
            "telefone",
            "email",
            "cidade",
            "estado",
            "responsavel",
            "consultores",
        ]
        labels = {
            "razao_social": "Razão social*",
            "cnpj": "CNPJ*",
            "telefone": "Telefone*",
            "email": "E-mail*",
            "cidade": "Cidade*",
            "estado": "Estado*",
            "responsavel": "Responsável*",
            "consultores": "Consultores com acesso",
        }
        widgets = {f: forms.TextInput(attrs={"class": "input"}) for f in ["razao_social", "nome_fantasia", "cnpj", "segmento", "telefone", "cidade", "estado", "responsavel"]}

    def __init__(self, *args, **kwargs):
        self.usuario = kwargs.pop("usuario")
        super().__init__(*args, **kwargs)
        self.criando = self.instance._state.adding
        self.e_admin = self.usuario.is_superuser or UserRole.objects.filter(
            user=self.usuario, role=UserRole.ADMIN
        ).exists()
        self.e_consultor = UserRole.objects.filter(user=self.usuario, role=UserRole.CONSULTOR).exists()
        consultores = User.objects.filter(roles__role=UserRole.CONSULTOR).distinct().order_by("email", "username")

        if self.criando and (self.e_admin or self.e_consultor):
            self.fields["cliente_email"].required = True
        else:
            self.fields.pop("cliente_email")

        if self.criando:
            self.fields.pop("responsavel")
            self.fields.pop("email")

        if self.e_consultor and not self.e_admin:
            if self.criando:
                self.fields["consultores"].queryset = User.objects.filter(pk=self.usuario.pk)
                self.fields["consultores"].initial = [self.usuario]
                self.fields["consultores"].disabled = True
                self.fields["consultores"].help_text = "Você será vinculado automaticamente como consultor."
            else:
                self.fields.pop("consultores")
        else:
            self.fields["consultores"].queryset = consultores
            self.fields["consultores"].required = False
        for f in self.fields.values():
            f.widget.attrs.setdefault("class", "input")

    def clean_cnpj(self):
        cnpj = somente_digitos(self.cleaned_data.get("cnpj"))
        validar_cnpj(cnpj)
        if Empresa.objects.exclude(pk=self.instance.pk).filter(cnpj=cnpj).exists():
            raise forms.ValidationError("Já existe uma empresa cadastrada com este CNPJ.")
        return cnpj

    def clean_estado(self):
        return (self.cleaned_data.get("estado") or "").strip().upper()

    def clean_cliente_email(self):
        email = (self.cleaned_data.get("cliente_email") or "").strip()
        if not email:
            return email
        cliente = User.objects.filter(email__iexact=email, roles__role=UserRole.CLIENTE).distinct().first()
        if not cliente:
            raise forms.ValidationError("Não existe uma conta de cliente cadastrada com este e-mail.")
        if UserRole.objects.filter(user=cliente, role__in=[UserRole.ADMIN, UserRole.CONSULTOR]).exists():
            raise forms.ValidationError("Este e-mail não pertence a uma conta exclusiva de cliente.")
        self.cliente = cliente
        return email


class PlanoAcaoForm(forms.ModelForm):
    class Meta:
        model = PlanoAcao
        fields = ["acao", "prioridade", "responsavel", "prazo", "status"]
        widgets = {"prazo": forms.DateInput(attrs={"type": "date", "class": "input"})}


class NotaForm(forms.ModelForm):
    class Meta:
        model = NotaConsultor
        fields = ["tipo", "texto"]
        labels = {"tipo": "Título*", "texto": "Descrição*"}
        error_messages = {
            "tipo": {"required": "Por favor, preencha este campo."},
            "texto": {"required": "Por favor, preencha este campo."},
        }
        widgets = {"texto": forms.Textarea(attrs={"rows": 3, "class": "input"})}
