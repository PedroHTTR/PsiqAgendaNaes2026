import markdown
import nh3
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.mixins import (
    LoginRequiredMixin,
    PermissionRequiredMixin,
    UserPassesTestMixin,
)
from django.contrib.messages.views import SuccessMessageMixin
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Q, Sum
from django.db.models.functions import Coalesce
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.utils.html import strip_tags
from django.views import View
from django.views.decorators.http import require_POST
from django.views.generic import DetailView, FormView, ListView, UpdateView
from django_filters.views import FilterView

from .filters import ConsumoIAFilter, RequisicaoIAFilter
from .forms import ConfiguracaoIAForm, GestaoUsuarioIAForm, NovaConversaForm
from .models import (
    ConfiguracaoIA,
    ConsumoIA,
    Conversa,
    Mensagem,
    PerfilUsuarioIA,
    RequisicaoIA,
)
from .services import (
    CotaMensalExcedidaError,
    GeminiClient,
    IAIndisponivelError,
    calcular_consumo_mensal,
    chamar_ia,
)


def _sanitizar_markdown(texto: str) -> str:
    return nh3.clean(
        markdown.markdown(texto or ""),
        tags={
            "p",
            "br",
            "strong",
            "em",
            "ul",
            "ol",
            "li",
            "blockquote",
            "code",
            "pre",
            "a",
        },
        attributes={"a": {"href", "title"}},
    )


class AdminIARequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Restringe painéis administrativos ao grupo 'Administrador de IA' / permissão."""

    raise_exception = True

    def test_func(self):
        user = self.request.user
        if not user.is_authenticated:
            return False
        if user.groups.filter(
            name__in=["Administrador de IA", "Administrador"]
        ).exists():
            return True
        return user.has_perm("ia.change_configuracaoia")


class ConversaListView(LoginRequiredMixin, PermissionRequiredMixin, ListView):
    model = Conversa
    template_name = "ia/conversa_list.html"
    permission_required = "ia.view_conversa"
    paginate_by = 30

    def get_queryset(self):
        return Conversa.objects.filter(usuario=self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        config = ConfiguracaoIA.obter()
        perfil = PerfilUsuarioIA.obter_para(self.request.user)
        consumido = calcular_consumo_mensal(self.request.user)
        limite = perfil.limite_efetivo(config=config)
        context["config_ia"] = config
        context["consumo_mes_atual"] = consumido
        context["limite_mensal"] = limite
        context["percentual_cota"] = (
            min(100, round((consumido / limite) * 100)) if limite > 0 else 0
        )
        return context


class NovaConversaView(LoginRequiredMixin, PermissionRequiredMixin, FormView):
    template_name = "ia/conversa_form.html"
    form_class = NovaConversaForm
    permission_required = "ia.usar_ia"

    def form_valid(self, form):
        config = ConfiguracaoIA.obter()
        titulo = (form.cleaned_data.get("titulo") or "").strip()
        mensagem_inicial = strip_tags(
            (form.cleaned_data.get("mensagem_inicial") or "").strip()
        )

        conversa = Conversa.objects.create(
            usuario=self.request.user,
            modelo=config.modelo_padrao,
            titulo=titulo or (mensagem_inicial[:80] if mensagem_inicial else "Nova conversa"),
        )

        if mensagem_inicial:
            try:
                resposta = chamar_ia(
                    mensagem_inicial,
                    conversa=conversa,
                    usuario=self.request.user,
                )
                msg_assistente = (
                    conversa.mensagens.filter(
                        remetente=Mensagem.Remetente.ASSISTENTE
                    )
                    .order_by("-criada_em", "-pk")
                    .first()
                )
                if msg_assistente and resposta:
                    msg_assistente.conteudo = _sanitizar_markdown(resposta)
                    msg_assistente.save(update_fields=["conteudo"])
                messages.success(
                    self.request,
                    "Conversa iniciada e primeira resposta gerada com sucesso.",
                )
            except (CotaMensalExcedidaError, IAIndisponivelError) as exc:
                messages.error(self.request, str(exc))
            except Exception:
                messages.warning(
                    self.request,
                    "Conversa criada, mas não foi possível obter resposta da IA agora.",
                )
        else:
            messages.success(self.request, "Nova conversa criada com sucesso.")

        return redirect("ia:conversa-detail", pk=conversa.pk)


class ConversaDetailView(LoginRequiredMixin, PermissionRequiredMixin, DetailView):
    model = Conversa
    template_name = "ia/conversa_detail.html"
    permission_required = "ia.view_conversa"

    def get_queryset(self):
        return Conversa.objects.filter(usuario=self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        config = ConfiguracaoIA.obter()
        perfil = PerfilUsuarioIA.obter_para(self.request.user)
        context["config_ia"] = config
        context["consumo_mes_atual"] = calcular_consumo_mensal(self.request.user)
        context["limite_mensal"] = perfil.limite_efetivo(config=config)
        return context


class ConsumoIAListView(LoginRequiredMixin, PermissionRequiredMixin, FilterView):
    model = ConsumoIA
    filterset_class = ConsumoIAFilter
    template_name = "ia/consumo_list.html"
    permission_required = "ia.view_consumoia"
    paginate_by = 30

    def get_queryset(self):
        qs = ConsumoIA.objects.select_related("usuario", "conversa")
        if self.request.user.has_perm("ia.view_all_consumo"):
            return qs
        return qs.filter(usuario=self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        config = ConfiguracaoIA.obter()
        perfil = PerfilUsuarioIA.obter_para(self.request.user)
        consumido = calcular_consumo_mensal(self.request.user)
        limite = perfil.limite_efetivo(config=config)
        context["config_ia"] = config
        context["consumo_mes_atual"] = consumido
        context["limite_mensal"] = limite
        context["percentual_cota"] = (
            min(100, round((consumido / limite) * 100)) if limite > 0 else 0
        )
        context["total_tokens_filtrado"] = (
            self.object_list.aggregate(total=Sum("tokens_total"))["total"] or 0
        )
        return context


class RequisicaoIAListView(AdminIARequiredMixin, FilterView):
    model = RequisicaoIA
    filterset_class = RequisicaoIAFilter
    template_name = "ia/requisicao_list.html"
    paginate_by = 30

    def get_queryset(self):
        return RequisicaoIA.objects.select_related("usuario", "conversa").order_by(
            "-criada_em"
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        base_qs = RequisicaoIA.objects.all()
        context["total_requisicoes"] = base_qs.count()
        context["total_sucesso"] = base_qs.filter(
            status=RequisicaoIA.Status.SUCESSO
        ).count()
        context["total_erro"] = base_qs.filter(
            status=RequisicaoIA.Status.ERRO
        ).count()
        return context


class RequisicaoIADetailView(AdminIARequiredMixin, DetailView):
    model = RequisicaoIA
    template_name = "ia/requisicao_detail.html"

    def get_queryset(self):
        return RequisicaoIA.objects.select_related("usuario", "conversa")


class ConfiguracaoIAUpdateView(AdminIARequiredMixin, SuccessMessageMixin, UpdateView):
    model = ConfiguracaoIA
    form_class = ConfiguracaoIAForm
    template_name = "ia/configuracao_form.html"
    success_url = reverse_lazy("ia:configuracao")
    success_message = "Configurações de IA atualizadas com sucesso."

    def get_object(self, queryset=None):
        return ConfiguracaoIA.obter()

    def form_valid(self, form):
        form.instance.atualizado_por = self.request.user
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["chave_configurada"] = GeminiClient.chave_configurada()
        return context


class TestarConexaoIAView(AdminIARequiredMixin, View):
    @method_decorator(require_POST)
    def post(self, request):
        config = ConfiguracaoIA.obter()
        requisicao = RequisicaoIA.objects.create(
            usuario=request.user,
            modelo=config.modelo_padrao,
            prompt="[Teste Administrativo de Conexão Gemini]",
        )
        aceita_json = (
            request.headers.get("X-Requested-With") == "XMLHttpRequest"
            or "application/json" in request.headers.get("Accept", "")
        )

        try:
            cliente = GeminiClient()
            resultado = cliente.testar_conexao(
                model=config.modelo_padrao,
                temperature=float(config.temperatura),
            )
            requisicao.status = RequisicaoIA.Status.SUCESSO
            requisicao.resposta = resultado["resposta"]
            requisicao.duracao_ms = resultado["duracao_ms"]
            requisicao.concluida_em = timezone.now()
            requisicao.save(
                update_fields=["status", "resposta", "duracao_ms", "concluida_em"]
            )
            msg = (
                f"Conexão com Gemini ({resultado['modelo']}) validada em "
                f"{resultado['duracao_ms']} ms: \"{resultado['resposta']}\"."
            )
            if aceita_json:
                return JsonResponse({"ok": True, "message": msg, **resultado})
            messages.success(request, msg)
        except Exception as exc:
            requisicao.status = RequisicaoIA.Status.ERRO
            requisicao.erro = str(exc)
            requisicao.concluida_em = timezone.now()
            requisicao.save(update_fields=["status", "erro", "concluida_em"])
            msg_erro = f"Falha no teste de conexão com Gemini: {exc}"
            if aceita_json:
                return JsonResponse(
                    {"ok": False, "error": msg_erro},
                    status=400,
                )
            messages.error(request, msg_erro)

        return redirect("ia:configuracao")


class GestaoUsuariosIAListView(AdminIARequiredMixin, ListView):
    template_name = "ia/gestao_usuarios_list.html"
    context_object_name = "usuarios_ia"

    def get_queryset(self):
        agora = timezone.now()
        User = get_user_model()
        return (
            User.objects.select_related("perfil_ia")
            .prefetch_related("groups")
            .annotate(
                tokens_mes=Coalesce(
                    Sum(
                        "consumos_ia__tokens_total",
                        filter=Q(
                            consumos_ia__criado_em__year=agora.year,
                            consumos_ia__criado_em__month=agora.month,
                        ),
                    ),
                    0,
                ),
                total_requisicoes=Count("requisicoes_ia", distinct=True),
            )
            .order_by("username")
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        config = ConfiguracaoIA.obter()
        linhas = []
        for usr in context["usuarios_ia"]:
            perfil = getattr(usr, "perfil_ia", None)
            ia_habilitada = perfil.ia_habilitada if perfil is not None else True
            cota_individual = (
                perfil.cota_mensal_tokens if perfil is not None else None
            )
            limite = (
                cota_individual
                if cota_individual is not None
                else config.cota_mensal_padrao
            )
            percentual = (
                min(100, round((usr.tokens_mes / limite) * 100))
                if limite > 0
                else 0
            )
            grupos_nomes = [g.name for g in usr.groups.all()]
            linhas.append(
                {
                    "usuario": usr,
                    "ia_habilitada": ia_habilitada,
                    "cota_individual": cota_individual,
                    "limite_efetivo": limite,
                    "tokens_mes": usr.tokens_mes,
                    "percentual_cota": percentual,
                    "total_requisicoes": usr.total_requisicoes,
                    "grupos": grupos_nomes,
                }
            )
        context["config_ia"] = config
        context["linhas_usuarios"] = linhas
        return context


class GestaoUsuarioIAUpdateView(AdminIARequiredMixin, SuccessMessageMixin, UpdateView):
    model = PerfilUsuarioIA
    form_class = GestaoUsuarioIAForm
    template_name = "ia/gestao_usuario_form.html"
    success_url = reverse_lazy("ia:gestao-usuarios")
    success_message = "Permissões e cota de IA do usuário atualizadas com sucesso."

    def get_object(self, queryset=None):
        User = get_user_model()
        alvo = get_object_or_404(User, pk=self.kwargs["user_id"])
        return PerfilUsuarioIA.obter_para(alvo)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        config = ConfiguracaoIA.obter()
        context["config_ia"] = config
        context["usuario_alvo"] = self.object.usuario
        context["consumo_mes_atual"] = calcular_consumo_mensal(self.object.usuario)
        context["limite_efetivo"] = self.object.limite_efetivo(config=config)
        return context


class ChatIAJsonView(LoginRequiredMixin, PermissionRequiredMixin, View):
    permission_required = "ia.usar_ia"

    @method_decorator(require_POST)
    def post(self, request, pk=None):
        mensagem = (request.POST.get("message") or "").strip()
        if not mensagem:
            return JsonResponse({"error": "Informe uma mensagem."}, status=400)

        conversa = None
        if pk:
            conversa = Conversa.objects.filter(
                pk=pk,
                usuario=request.user,
                ativa=True,
            ).first()
            if conversa is None:
                return JsonResponse({"error": "Conversa não encontrada."}, status=404)

        if not request.user.has_perm("ia.usar_ia"):
            raise PermissionDenied

        try:
            resposta = chamar_ia(
                strip_tags(mensagem),
                conversa=conversa,
                usuario=request.user,
            )
        except CotaMensalExcedidaError as exc:
            return JsonResponse({"error": str(exc)}, status=429)
        except IAIndisponivelError as exc:
            return JsonResponse({"error": str(exc)}, status=403)
        except Exception:
            return JsonResponse(
                {"error": "Não foi possível obter resposta do serviço de IA."},
                status=502,
            )

        resposta_html = _sanitizar_markdown(resposta)

        if conversa is None:
            conversa = Conversa.objects.filter(usuario=request.user).latest(
                "atualizada_em"
            )

        if resposta:
            mensagem_assistente = (
                conversa.mensagens.filter(remetente=Mensagem.Remetente.ASSISTENTE)
                .order_by("-criada_em", "-pk")
                .first()
            )
            if mensagem_assistente is None:
                mensagem_assistente = Mensagem(
                    conversa=conversa,
                    remetente=Mensagem.Remetente.ASSISTENTE,
                )
            mensagem_assistente.conteudo = resposta_html
            mensagem_assistente.save()

        return JsonResponse(
            {
                "conversation_id": conversa.pk,
                "response": resposta_html,
            }
        )
