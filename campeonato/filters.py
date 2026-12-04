import re

import django_filters
from django import forms
from django.db.models import Q

from .models import Consulta, Paciente, Profissional


class PacienteFilter(django_filters.FilterSet):
    nome = django_filters.CharFilter(
        field_name='nome',
        lookup_expr='icontains',
        label='Nome',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Buscar por nome'}),
    )
    telefone = django_filters.CharFilter(
        field_name='telefone',
        lookup_expr='icontains',
        label='Telefone',
        widget=forms.TextInput(attrs={'class': 'form-control mask-phone', 'placeholder': '(00) 00000-0000'}),
    )
    email = django_filters.CharFilter(
        field_name='email',
        lookup_expr='icontains',
        label='E-mail',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'email@exemplo.com'}),
    )
    cpf = django_filters.CharFilter(
        method='filtrar_cpf',
        label='CPF',
        widget=forms.TextInput(attrs={'class': 'form-control mask-cpf', 'placeholder': '000.000.000-00'}),
    )

    class Meta:
        model = Paciente
        fields = ['nome', 'telefone', 'email', 'cpf']

    def filtrar_cpf(self, queryset, name, value):
        digitos = re.sub(r'\D', '', value or '')
        termo = digitos if digitos else value
        return queryset.filter(cpf__icontains=termo)


class ProfissionalFilter(django_filters.FilterSet):
    nome = django_filters.CharFilter(
        field_name='nome',
        lookup_expr='icontains',
        label='Nome',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Nome do profissional'}),
    )
    especialidade = django_filters.CharFilter(
        field_name='especialidade',
        lookup_expr='icontains',
        label='Especialidade',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ex.: Psiquiatria'}),
    )
    registro = django_filters.CharFilter(
        field_name='registro',
        lookup_expr='icontains',
        label='Registro',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'CRM / CRP'}),
    )
    ativo = django_filters.BooleanFilter(
        field_name='ativo',
        label='Status',
        widget=forms.Select(
            choices=[('', 'Todos'), ('true', 'Ativo'), ('false', 'Inativo')],
            attrs={'class': 'form-select select2'},
        ),
    )

    class Meta:
        model = Profissional
        fields = ['nome', 'especialidade', 'registro', 'ativo']


class ConsultaFilter(django_filters.FilterSet):
    paciente = django_filters.ModelChoiceFilter(
        queryset=Paciente.objects.all(),
        field_name='paciente',
        label='Paciente',
        widget=forms.Select(attrs={'class': 'form-select select2'}),
    )
    profissional = django_filters.ModelChoiceFilter(
        queryset=Profissional.objects.all(),
        field_name='profissional',
        label='Profissional',
        widget=forms.Select(attrs={'class': 'form-select select2'}),
    )
    status = django_filters.ChoiceFilter(
        field_name='status',
        choices=Consulta.STATUS_CHOICES,
        label='Status',
        widget=forms.Select(attrs={'class': 'form-select select2'}),
    )
    data = django_filters.DateFilter(
        field_name='data_hora',
        lookup_expr='date',
        label='Data',
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
    )
    busca = django_filters.CharFilter(
        method='filtrar_busca',
        label='Busca livre',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Paciente, médico ou obs.'}),
    )

    class Meta:
        model = Consulta
        fields = ['paciente', 'profissional', 'status', 'data', 'busca']

    def filtrar_busca(self, queryset, name, value):
        return queryset.filter(
            Q(paciente__nome__icontains=value)
            | Q(profissional__nome__icontains=value)
            | Q(observacoes__icontains=value)
        )
