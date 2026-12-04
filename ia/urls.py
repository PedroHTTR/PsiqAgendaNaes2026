from django.urls import path

from .views import (
    ChatIAJsonView,
    ConfiguracaoIAUpdateView,
    ConsumoIAListView,
    ConversaDetailView,
    ConversaListView,
    GestaoUsuarioIAUpdateView,
    GestaoUsuariosIAListView,
    NovaConversaView,
    RequisicaoIADetailView,
    RequisicaoIAListView,
    TestarConexaoIAView,
)

app_name = "ia"

urlpatterns = [
    path("conversas/", ConversaListView.as_view(), name="conversa-list"),
    path("conversas/nova/", NovaConversaView.as_view(), name="conversa-nova"),
    path("conversas/<int:pk>/", ConversaDetailView.as_view(), name="conversa-detail"),
    path("chat/", ChatIAJsonView.as_view(), name="chat"),
    path("conversas/<int:pk>/chat/", ChatIAJsonView.as_view(), name="chat-conversa"),
    path("consumo/", ConsumoIAListView.as_view(), name="consumo-list"),
    path("requisicoes/", RequisicaoIAListView.as_view(), name="requisicao-list"),
    path(
        "requisicoes/<int:pk>/",
        RequisicaoIADetailView.as_view(),
        name="requisicao-detail",
    ),
    path("configuracao/", ConfiguracaoIAUpdateView.as_view(), name="configuracao"),
    path(
        "configuracao/testar/",
        TestarConexaoIAView.as_view(),
        name="testar-conexao",
    ),
    path("usuarios/", GestaoUsuariosIAListView.as_view(), name="gestao-usuarios"),
    path(
        "usuarios/<int:user_id>/editar/",
        GestaoUsuarioIAUpdateView.as_view(),
        name="gestao-usuario-update",
    ),
]
