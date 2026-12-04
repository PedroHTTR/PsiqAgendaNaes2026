import re

from django import forms
from django.core.exceptions import ValidationError

from .models import Consulta, Paciente


class PacienteForm(forms.ModelForm):
    cpf = forms.CharField(
        max_length=14,
        label='CPF',
        widget=forms.TextInput(
            attrs={
                'class': 'form-control mask-cpf',
                'placeholder': '000.000.000-00',
            }
        ),
    )
    telefone = forms.CharField(
        max_length=20,
        label='Telefone',
        widget=forms.TextInput(
            attrs={
                'class': 'form-control mask-phone',
                'placeholder': '(00) 00000-0000',
            }
        ),
    )

    class Meta:
        model = Paciente
        fields = ['nome', 'telefone', 'email', 'cpf', 'observacoes']

    def clean_cpf(self):
        valor = self.cleaned_data.get('cpf') or ''
        apenas_digitos = re.sub(r'\D', '', valor)
        if len(apenas_digitos) != 11:
            raise ValidationError('Informe um CPF válido com 11 dígitos.')
        qs = Paciente.objects.filter(cpf=apenas_digitos)
        if self.instance and self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise ValidationError('Já existe um paciente cadastrado com este CPF.')
        return apenas_digitos


class ConsultaForm(forms.ModelForm):
    data_hora = forms.DateTimeField(
        label='Data e hora da consulta',
        input_formats=[
            '%Y-%m-%dT%H:%M',
            '%Y-%m-%d %H:%M:%S',
            '%Y-%m-%d %H:%M',
            '%d/%m/%Y %H:%M',
        ],
        widget=forms.DateTimeInput(
            format='%Y-%m-%dT%H:%M',
            attrs={'type': 'datetime-local', 'class': 'form-control'},
        ),
    )

    class Meta:
        model = Consulta
        fields = [
            'paciente',
            'profissional',
            'data_hora',
            'duracao_minutos',
            'status',
            'observacoes',
        ]
        widgets = {
            'paciente': forms.Select(attrs={'class': 'form-select select2'}),
            'profissional': forms.Select(attrs={'class': 'form-select select2'}),
            'status': forms.Select(attrs={'class': 'form-select select2'}),
        }
