import django_filters
from django import forms
from django.contrib.auth import get_user_model
from django.db.models import Q

from .models import ConsumoIA, RequisicaoIA


class RequisicaoIAFilter(django_filters.FilterSet):
    status = django_filters.ChoiceFilter(
        field_name="status",
        choices=RequisicaoIA.Status.choices,
        label="Status",
        widget=forms.Select(attrs={"class": "form-select select2"}),
    )
    modelo = django_filters.CharFilter(
        field_name="modelo",
        lookup_expr="icontains",
        label="Modelo",
        widget=forms.TextInput(
            attrs={"class": "form-control", "placeholder": "Ex.: gemini"}
        ),
    )
    usuario = django_filters.ModelChoiceFilter(
        queryset=get_user_model().objects.order_by("username"),
        field_name="usuario",
        label="Usuário",
        widget=forms.Select(attrs={"class": "form-select select2"}),
    )
    busca = django_filters.CharFilter(
        method="filtrar_busca",
        label="Busca livre",
        widget=forms.TextInput(
            attrs={"class": "form-control", "placeholder": "Prompt, erro ou usuário"}
        ),
    )

    class Meta:
        model = RequisicaoIA
        fields = ["status", "modelo", "usuario", "busca"]

    def filtrar_busca(self, queryset, name, value):
        return queryset.filter(
            Q(prompt__icontains=value)
            | Q(erro__icontains=value)
            | Q(usuario__username__icontains=value)
        )


class ConsumoIAFilter(django_filters.FilterSet):
    modelo = django_filters.CharFilter(
        field_name="modelo",
        lookup_expr="icontains",
        label="Modelo",
        widget=forms.TextInput(
            attrs={"class": "form-control", "placeholder": "Filtrar por modelo"}
        ),
    )
    data = django_filters.DateFilter(
        field_name="criado_em",
        lookup_expr="date",
        label="Data",
        widget=forms.DateInput(attrs={"type": "date", "class": "form-control"}),
    )

    class Meta:
        model = ConsumoIA
        fields = ["modelo", "data"]
