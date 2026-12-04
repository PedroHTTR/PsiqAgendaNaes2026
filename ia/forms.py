from django import forms
from django.contrib.auth.models import Group, Permission

from .models import ConfiguracaoIA, PerfilUsuarioIA


def garantir_grupos_ia():
    admin_group, _ = Group.objects.get_or_create(name="Administrador de IA")
    user_group, _ = Group.objects.get_or_create(name="Usuário de IA")

    ia_perms = Permission.objects.filter(content_type__app_label="ia")
    if ia_perms.exists():
        admin_group.permissions.set(ia_perms)
        user_group.permissions.set(
            ia_perms.filter(
                codename__in=[
                    "view_conversa",
                    "usar_ia",
                    "view_mensagem",
                    "view_consumoia",
                    "view_requisicaoia",
                ]
            )
        )
    return user_group, admin_group


class ConfiguracaoIAForm(forms.ModelForm):
    class Meta:
        model = ConfiguracaoIA
        fields = [
            "modelo_padrao",
            "temperatura",
            "max_tokens_saida",
            "cota_mensal_padrao",
            "ia_ativa",
            "instrucao_sistema",
        ]
        widgets = {
            "modelo_padrao": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "gemini-3.5-flash-lite",
                }
            ),
            "temperatura": forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "step": "0.05",
                    "min": "0.00",
                    "max": "2.00",
                }
            ),
            "max_tokens_saida": forms.NumberInput(
                attrs={"class": "form-control", "min": "64", "max": "8192"}
            ),
            "cota_mensal_padrao": forms.NumberInput(
                attrs={"class": "form-control", "min": "0"}
            ),
            "instrucao_sistema": forms.Textarea(
                attrs={"class": "form-control", "rows": 3}
            ),
        }


class GestaoUsuarioIAForm(forms.ModelForm):
    grupo_usuario_ia = forms.BooleanField(
        required=False,
        label="Integrante do grupo 'Usuário de IA' (pode acessar chat e consumo)",
    )
    grupo_admin_ia = forms.BooleanField(
        required=False,
        label="Integrante do grupo 'Administrador de IA' (acesso aos painéis de gestão)",
    )

    class Meta:
        model = PerfilUsuarioIA
        fields = ["ia_habilitada", "cota_mensal_tokens", "observacoes"]
        widgets = {
            "cota_mensal_tokens": forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "min": "0",
                    "placeholder": "Usar cota mensal padrão global",
                }
            ),
            "observacoes": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Justificativa ou nota administrativa",
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            nomes_grupos = set(
                self.instance.usuario.groups.values_list("name", flat=True)
            )
            self.fields["grupo_usuario_ia"].initial = "Usuário de IA" in nomes_grupos
            self.fields["grupo_admin_ia"].initial = (
                "Administrador de IA" in nomes_grupos
            )

    def save(self, commit=True):
        perfil = super().save(commit=commit)
        if commit:
            grupo_usuario, grupo_admin = garantir_grupos_ia()
            usuario = perfil.usuario
            if self.cleaned_data.get("grupo_usuario_ia"):
                usuario.groups.add(grupo_usuario)
            else:
                usuario.groups.remove(grupo_usuario)

            if self.cleaned_data.get("grupo_admin_ia"):
                usuario.groups.add(grupo_admin)
            else:
                usuario.groups.remove(grupo_admin)
        return perfil


class NovaConversaForm(forms.Form):
    titulo = forms.CharField(
        max_length=200,
        required=False,
        label="Título da conversa (opcional)",
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Ex.: Dúvidas sobre agendamento clínico",
            }
        ),
    )
    mensagem_inicial = forms.CharField(
        required=False,
        label="Mensagem inicial (opcional)",
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Se desejar, envie já sua primeira pergunta...",
            }
        ),
    )
