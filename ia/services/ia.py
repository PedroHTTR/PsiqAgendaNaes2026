import os
import time
from pathlib import Path

from django.db.models import Sum
from django.utils import timezone
from django.utils.html import strip_tags

from ia.models import (
    ConfiguracaoIA,
    ConsumoIA,
    Conversa,
    Mensagem,
    PerfilUsuarioIA,
    RequisicaoIA,
)
from ia.services.gemini_client import GeminiClient


class ErroServicoIA(Exception):
    """Exceção base para bloqueios e falhas operacionais do serviço de IA."""


class IAIndisponivelError(ErroServicoIA):
    """Lançada quando a IA está desabilitada globalmente ou para o usuário."""


class CotaMensalExcedidaError(ErroServicoIA):
    """Lançada quando o usuário já atingiu o limite mensal de tokens."""


def _contexto_projeto() -> str:
    caminho = Path(__file__).resolve().parents[1] / "contexto_projeto.md"
    if caminho.exists():
        return caminho.read_text(encoding="utf-8")
    return ""


def _historico(conversa, excluir_mensagem_id=None) -> str:
    if conversa is None:
        return ""
    qs = conversa.mensagens.exclude(remetente=Mensagem.Remetente.SISTEMA)
    if excluir_mensagem_id is not None:
        qs = qs.exclude(pk=excluir_mensagem_id)
    mensagens = qs.order_by("-criada_em", "-pk")[:5]
    linhas = []
    for mensagem in reversed(list(mensagens)):
        papel = (
            "Usuário"
            if mensagem.remetente == Mensagem.Remetente.USUARIO
            else "Assistente"
        )
        linhas.append(f"{papel}: {strip_tags(mensagem.conteudo)}")
    return "\n".join(linhas)


def _usage_value(response, *names):
    usage = getattr(response, "usage_metadata", None)
    if usage is None:
        return 0
    for name in names:
        value = getattr(usage, name, None)
        if isinstance(value, int):
            return value
    return 0


def _usage(response):
    entrada = _usage_value(response, "prompt_token_count", "prompt_tokens")
    saida = _usage_value(response, "candidates_token_count", "completion_tokens")
    total = _usage_value(response, "total_token_count", "total_tokens")
    if not total:
        total = entrada + saida
    return entrada, saida, total


def calcular_consumo_mensal(usuario, referencia=None) -> int:
    """Soma o total de tokens consumidos pelo usuário no mês de referência."""
    agora = referencia or timezone.now()
    agregado = ConsumoIA.objects.filter(
        usuario=usuario,
        criado_em__year=agora.year,
        criado_em__month=agora.month,
    ).aggregate(total=Sum("tokens_total"))
    return agregado["total"] or 0


def verificar_disponibilidade_e_cota(usuario, config=None):
    """Valida preventivamente se a IA está ativa e se há saldo na cota mensal."""
    cfg = config or ConfiguracaoIA.obter()
    if not cfg.ia_ativa:
        raise IAIndisponivelError(
            "O assistente de IA está temporariamente desativado pela administração."
        )

    perfil = PerfilUsuarioIA.obter_para(usuario)
    if not perfil.ia_habilitada:
        raise IAIndisponivelError(
            "O uso do assistente de IA está desabilitado para este usuário."
        )

    limite = perfil.limite_efetivo(config=cfg)
    consumido = calcular_consumo_mensal(usuario)
    if limite > 0 and consumido >= limite:
        raise CotaMensalExcedidaError(
            f"Cota mensal de tokens excedida ({consumido}/{limite} tokens utilizados neste mês)."
        )

    return cfg, perfil, consumido, limite


def chamar_ia(prompt, conversa=None, usuario=None, model=None, **kwargs):
    """Wrapper central para chamadas Gemini, checagem de cota, persistência e consumo."""
    if usuario is None:
        usuario = kwargs.pop("user", None)
    if usuario is None:
        raise ValueError("usuario é obrigatório")
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("prompt não pode estar vazio")

    config = ConfiguracaoIA.obter()
    selected_model = (
        model
        or config.modelo_padrao
        or os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    )

    try:
        verificar_disponibilidade_e_cota(usuario, config=config)
    except ErroServicoIA as exc:
        RequisicaoIA.objects.create(
            usuario=usuario,
            conversa=conversa,
            modelo=selected_model,
            prompt=prompt,
            status=RequisicaoIA.Status.ERRO,
            erro=str(exc),
            concluida_em=timezone.now(),
        )
        raise

    if conversa is None:
        conversa = Conversa.objects.create(
            usuario=usuario,
            modelo=selected_model,
            titulo=prompt.strip()[:80],
        )

    requisicao = RequisicaoIA.objects.create(
        usuario=usuario,
        conversa=conversa,
        modelo=selected_model,
        prompt=prompt,
    )
    mensagem_usuario = Mensagem.objects.create(
        conversa=conversa,
        remetente=Mensagem.Remetente.USUARIO,
        conteudo=prompt,
    )

    inicio = time.monotonic()
    try:
        contexto = _contexto_projeto()
        historico = _historico(conversa, excluir_mensagem_id=mensagem_usuario.pk)
        partes = [contexto]
        if config.instrucao_sistema:
            partes.append(config.instrucao_sistema)
        if historico:
            partes.append("Histórico recente da conversa:\n" + historico)
        partes.append("Nova solicitação:\n" + prompt)

        gemini = GeminiClient()
        chat = gemini.create_chat(
            model=selected_model,
            temperature=float(config.temperatura),
            max_output_tokens=config.max_tokens_saida,
        )
        response = chat.send_message("\n\n".join(p for p in partes if p))
        texto = getattr(response, "text", None)
        if texto is None:
            texto = str(response)

        requisicao.status = RequisicaoIA.Status.SUCESSO
        requisicao.resposta = texto
        requisicao.duracao_ms = int((time.monotonic() - inicio) * 1000)
        requisicao.concluida_em = timezone.now()
        requisicao.save(
            update_fields=["status", "resposta", "duracao_ms", "concluida_em"]
        )

        entrada, saida, total = _usage(response)
        ConsumoIA.objects.create(
            usuario=usuario,
            conversa=conversa,
            modelo=selected_model,
            tokens_entrada=entrada,
            tokens_saida=saida,
            tokens_total=total,
        )
        Mensagem.objects.create(
            conversa=conversa,
            remetente=Mensagem.Remetente.ASSISTENTE,
            conteudo=texto,
            metadados={
                "modelo": selected_model,
                "temperatura": float(config.temperatura),
            },
        )
        conversa.modelo = selected_model
        conversa.save(update_fields=["modelo", "atualizada_em"])
        return texto
    except Exception as exc:
        requisicao.status = RequisicaoIA.Status.ERRO
        requisicao.erro = str(exc)
        requisicao.duracao_ms = int((time.monotonic() - inicio) * 1000)
        requisicao.concluida_em = timezone.now()
        requisicao.save(
            update_fields=["status", "erro", "duracao_ms", "concluida_em"]
        )
        raise
