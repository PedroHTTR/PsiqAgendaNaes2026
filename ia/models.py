import os
from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Sum
from django.utils import timezone


class ConfiguracaoIA(models.Model):
    modelo_padrao = models.CharField(
        max_length=100,
        default="gemini-3.5-flash-lite",
        verbose_name="Modelo padrão",
        help_text="Identificador do modelo Gemini (ex.: gemini-3.5-flash-lite, gemini-2.5-flash).",
    )
    temperatura = models.DecimalField(
        max_digits=3,
        decimal_places=2,
        default=Decimal("0.70"),
        validators=[
            MinValueValidator(Decimal("0.00")),
            MaxValueValidator(Decimal("2.00")),
        ],
        verbose_name="Temperatura",
        help_text="Controle de criatividade entre 0.00 (mais determinístico) e 2.00 (mais criativo).",
    )
    max_tokens_saida = models.PositiveIntegerField(
        default=1024,
        verbose_name="Máximo de tokens de saída",
    )
    cota_mensal_padrao = models.PositiveIntegerField(
        default=100000,
        verbose_name="Cota mensal padrão por usuário (tokens)",
        help_text="Limite mensal padrão de tokens por usuário (use 0 para ilimitado).",
    )
    ia_ativa = models.BooleanField(
        default=True,
        verbose_name="Assistente de IA ativo globalmente",
    )
    instrucao_sistema = models.TextField(
        blank=True,
        verbose_name="Instrução complementar de sistema",
        help_text="Diretrizes extras enviadas junto às chamadas do assistente.",
    )
    atualizado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="configuracoes_ia_atualizadas",
    )
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "configuração de IA"
        verbose_name_plural = "configurações de IA"

    def __str__(self):
        return f"Configuração IA ({self.modelo_padrao} | temp={self.temperatura})"

    @classmethod
    def obter(cls):
        config, _ = cls.objects.get_or_create(
            pk=1,
            defaults={
                "modelo_padrao": os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
            },
        )
        return config


class PerfilUsuarioIA(models.Model):
    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="perfil_ia",
        verbose_name="Usuário",
    )
    ia_habilitada = models.BooleanField(
        default=True,
        verbose_name="IA habilitada para este usuário",
    )
    cota_mensal_tokens = models.PositiveIntegerField(
        null=True,
        blank=True,
        verbose_name="Cota mensal individual (tokens)",
        help_text="Se vazio, utiliza a cota mensal padrão definida na configuração global.",
    )
    observacoes = models.CharField(
        max_length=255,
        blank=True,
        verbose_name="Observações administrativas",
    )
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["usuario__username"]
        verbose_name = "perfil de IA do usuário"
        verbose_name_plural = "perfis de IA dos usuários"

    def __str__(self):
        status = "Ativo" if self.ia_habilitada else "Bloqueado"
        return f"{self.usuario} ({status})"

    @classmethod
    def obter_para(cls, usuario):
        perfil, _ = cls.objects.get_or_create(usuario=usuario)
        return perfil

    def limite_efetivo(self, config=None) -> int:
        if self.cota_mensal_tokens is not None:
            return self.cota_mensal_tokens
        cfg = config or ConfiguracaoIA.obter()
        return cfg.cota_mensal_padrao

    def tokens_consumidos_mes(self, referencia=None) -> int:
        agora = referencia or timezone.now()
        agregado = ConsumoIA.objects.filter(
            usuario=self.usuario,
            criado_em__year=agora.year,
            criado_em__month=agora.month,
        ).aggregate(total=Sum("tokens_total"))
        return agregado["total"] or 0


class Conversa(models.Model):
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="conversas_ia",
    )
    titulo = models.CharField(max_length=200, blank=True)
    modelo = models.CharField(max_length=100)
    ativa = models.BooleanField(default=True)
    criada_em = models.DateTimeField(auto_now_add=True)
    atualizada_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-atualizada_em"]
        verbose_name = "conversa"
        verbose_name_plural = "conversas"
        permissions = [
            ("usar_ia", "Pode utilizar a inteligência artificial"),
        ]

    def __str__(self):
        return self.titulo or f"Conversa #{self.pk}"


class Mensagem(models.Model):
    class Remetente(models.TextChoices):
        USUARIO = "USUARIO", "Usuário"
        ASSISTENTE = "ASSISTENTE", "Assistente"
        SISTEMA = "SISTEMA", "Sistema"

    conversa = models.ForeignKey(
        Conversa,
        on_delete=models.CASCADE,
        related_name="mensagens",
    )
    remetente = models.CharField(max_length=20, choices=Remetente.choices)
    conteudo = models.TextField()
    metadados = models.JSONField(default=dict, blank=True)
    criada_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["criada_em", "pk"]
        verbose_name = "mensagem"
        verbose_name_plural = "mensagens"

    def __str__(self):
        return f"{self.get_remetente_display()} - {self.conversa}"


class ConsumoIA(models.Model):
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="consumos_ia",
    )
    conversa = models.ForeignKey(
        Conversa,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="consumos",
    )
    modelo = models.CharField(max_length=100)
    tokens_entrada = models.PositiveIntegerField(default=0)
    tokens_saida = models.PositiveIntegerField(default=0)
    tokens_total = models.PositiveIntegerField(default=0)
    custo = models.DecimalField(max_digits=12, decimal_places=6, default=0)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-criado_em"]
        verbose_name = "consumo de IA"
        verbose_name_plural = "consumos de IA"
        permissions = [
            ("view_all_consumo", "Pode visualizar o consumo de todos os usuários"),
        ]

    def __str__(self):
        return f"{self.usuario} - {self.modelo} - {self.tokens_total} tokens"


class RequisicaoIA(models.Model):
    class Status(models.TextChoices):
        PENDENTE = "PENDENTE", "Pendente"
        SUCESSO = "SUCESSO", "Sucesso"
        ERRO = "ERRO", "Erro"

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="requisicoes_ia",
    )
    conversa = models.ForeignKey(
        Conversa,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="requisicoes",
    )
    modelo = models.CharField(max_length=100)
    prompt = models.TextField()
    resposta = models.TextField(blank=True)
    erro = models.TextField(blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDENTE,
    )
    duracao_ms = models.PositiveIntegerField(default=0)
    criada_em = models.DateTimeField(auto_now_add=True)
    concluida_em = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-criada_em"]
        verbose_name = "requisição de IA"
        verbose_name_plural = "requisições de IA"

    def __str__(self):
        return f"{self.modelo} - {self.status} - {self.criada_em:%d/%m/%Y %H:%M}"
