from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.test import TestCase
from django.urls import reverse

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
    chamar_ia,
)


class IAGeminiClientTests(TestCase):
    @patch("ia.services.gemini_client.genai.Client")
    @patch.dict("os.environ", {"GEMINI_API_KEY": "chave-teste"}, clear=True)
    def test_cliente_ia_aplica_temperatura_e_testa_conexao(self, client_cls):
        chat_mock = client_cls.return_value.chats.create.return_value
        chat_mock.send_message.return_value = type("Resp", (), {"text": "OK"})()

        cliente = GeminiClient()
        resultado = cliente.testar_conexao(model="gemini-2.5-flash", temperature=0.35)

        self.assertTrue(resultado["ok"])
        self.assertEqual(resultado["modelo"], "gemini-2.5-flash")
        self.assertEqual(resultado["resposta"], "OK")
        _, kwargs = client_cls.return_value.chats.create.call_args
        self.assertEqual(kwargs["model"], "gemini-2.5-flash")
        self.assertAlmostEqual(kwargs["config"].temperature, 0.35)


class ChamariaIAServiceTests(TestCase):
    @patch("ia.services.ia.GeminiClient")
    def test_chamar_ia_cria_conversa_mensagens_requisicao_e_consumo(self, gemini_class):
        usuario = get_user_model().objects.create_user("paciente", password="teste")
        chat = gemini_class.return_value.create_chat.return_value
        response = type(
            "Response",
            (),
            {
                "text": "Resposta de teste",
                "usage_metadata": type(
                    "Usage",
                    (),
                    {
                        "prompt_token_count": 12,
                        "candidates_token_count": 8,
                        "total_token_count": 20,
                    },
                )(),
            },
        )()
        chat.send_message.return_value = response

        texto = chamar_ia("Olá", usuario=usuario)

        self.assertEqual(texto, "Resposta de teste")
        self.assertEqual(Conversa.objects.count(), 1)
        self.assertEqual(Mensagem.objects.count(), 2)
        self.assertEqual(RequisicaoIA.objects.filter(status="SUCESSO").count(), 1)
        consumo = ConsumoIA.objects.get()
        self.assertEqual(consumo.tokens_entrada, 12)
        self.assertEqual(consumo.tokens_saida, 8)
        self.assertEqual(consumo.tokens_total, 20)

    @patch("ia.services.ia.GeminiClient")
    def test_chamar_ia_usa_modelo_e_temperatura_da_configuracao_do_banco(self, gemini_class):
        usuario = get_user_model().objects.create_user("cfguser", password="teste")
        config = ConfiguracaoIA.obter()
        config.modelo_padrao = "gemini-2.5-pro"
        config.temperatura = Decimal("0.25")
        config.max_tokens_saida = 512
        config.save()

        chat = gemini_class.return_value.create_chat.return_value
        chat.send_message.return_value = type("Resp", (), {"text": "Configurado"})()

        chamar_ia("Pergunta", usuario=usuario)

        gemini_class.return_value.create_chat.assert_called_once_with(
            model="gemini-2.5-pro",
            temperature=0.25,
            max_output_tokens=512,
        )

    @patch("ia.services.ia.GeminiClient")
    def test_chamar_ia_bloqueia_preventivamente_quando_cota_mensal_atingida(self, gemini_class):
        usuario = get_user_model().objects.create_user("semcota", password="teste")
        config = ConfiguracaoIA.obter()
        config.cota_mensal_padrao = 100
        config.save()

        ConsumoIA.objects.create(
            usuario=usuario,
            modelo="gemini-3.5-flash-lite",
            tokens_entrada=60,
            tokens_saida=40,
            tokens_total=100,
        )

        with self.assertRaises(CotaMensalExcedidaError):
            chamar_ia("Nova pergunta bloqueada", usuario=usuario)

        gemini_class.assert_not_called()
        requisicao = RequisicaoIA.objects.get()
        self.assertEqual(requisicao.status, RequisicaoIA.Status.ERRO)
        self.assertIn("Cota mensal", requisicao.erro)

    @patch("ia.services.ia.GeminiClient")
    def test_chamar_ia_respeita_bloqueio_individual_do_usuario(self, gemini_class):
        usuario = get_user_model().objects.create_user("bloqueado", password="teste")
        perfil = PerfilUsuarioIA.obter_para(usuario)
        perfil.ia_habilitada = False
        perfil.save()

        with self.assertRaises(IAIndisponivelError):
            chamar_ia("Tentativa", usuario=usuario)

        gemini_class.assert_not_called()

    @patch("ia.services.ia.GeminiClient")
    def test_chamar_ia_registra_erro_e_relanca_excecao(self, gemini_class):
        usuario = get_user_model().objects.create_user("erro", password="teste")
        gemini_class.return_value.create_chat.return_value.send_message.side_effect = RuntimeError("falha")

        with self.assertRaisesRegex(RuntimeError, "falha"):
            chamar_ia("Teste", usuario=usuario)

        requisicao = RequisicaoIA.objects.get()
        self.assertEqual(requisicao.status, RequisicaoIA.Status.ERRO)
        self.assertIn("falha", requisicao.erro)


class PermissoesETelasIATests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.usuario = User.objects.create_user("grupoia", password="teste")
        self.grupo, _ = Group.objects.get_or_create(name="Usuário de IA")
        permissoes = Permission.objects.filter(
            codename__in=["view_conversa", "view_consumoia", "usar_ia"]
        )
        self.grupo.permissions.set(permissoes)
        self.usuario.groups.add(self.grupo)

        self.admin_ia = User.objects.create_user("adminia", password="teste")
        self.grupo_admin, _ = Group.objects.get_or_create(name="Administrador de IA")
        self.grupo_admin.permissions.set(
            Permission.objects.filter(content_type__app_label="ia")
        )
        self.admin_ia.groups.add(self.grupo_admin)

    def test_usuario_do_grupo_pode_acessar_conversas_e_consumo(self):
        self.client.force_login(self.usuario)

        resposta_conversas = self.client.get(reverse("ia:conversa-list"))
        resposta_consumo = self.client.get(reverse("ia:consumo-list"))

        self.assertEqual(resposta_conversas.status_code, 200)
        self.assertEqual(resposta_consumo.status_code, 200)

    def test_usuario_sem_grupo_tem_acesso_negado(self):
        usuario = get_user_model().objects.create_user("semgrupo", password="teste")
        self.client.force_login(usuario)

        resposta = self.client.get(reverse("ia:conversa-list"))

        self.assertEqual(resposta.status_code, 403)

    def test_usuario_comum_ia_nao_acessa_paineis_administrativos(self):
        self.client.force_login(self.usuario)

        self.assertEqual(self.client.get(reverse("ia:requisicao-list")).status_code, 403)
        self.assertEqual(self.client.get(reverse("ia:configuracao")).status_code, 403)
        self.assertEqual(self.client.get(reverse("ia:gestao-usuarios")).status_code, 403)

    def test_administrador_ia_acessa_quatro_telas_e_edita_configuracoes(self):
        self.client.force_login(self.admin_ia)

        self.assertEqual(self.client.get(reverse("ia:consumo-list")).status_code, 200)
        self.assertEqual(self.client.get(reverse("ia:requisicao-list")).status_code, 200)
        self.assertEqual(self.client.get(reverse("ia:configuracao")).status_code, 200)
        self.assertEqual(self.client.get(reverse("ia:gestao-usuarios")).status_code, 200)

        resposta_post = self.client.post(
            reverse("ia:configuracao"),
            {
                "modelo_padrao": "gemini-2.5-flash",
                "temperatura": "0.45",
                "max_tokens_saida": "2048",
                "cota_mensal_padrao": "50000",
                "ia_ativa": "on",
                "instrucao_sistema": "Seja objetivo.",
            },
            follow=True,
        )
        self.assertEqual(resposta_post.status_code, 200)
        cfg = ConfiguracaoIA.obter()
        self.assertEqual(cfg.modelo_padrao, "gemini-2.5-flash")
        self.assertEqual(cfg.temperatura, Decimal("0.45"))
        self.assertEqual(cfg.cota_mensal_padrao, 50000)

    @patch("ia.views.GeminiClient")
    def test_administrador_ia_executa_teste_de_conexao(self, gemini_cls):
        self.client.force_login(self.admin_ia)
        gemini_cls.return_value.testar_conexao.return_value = {
            "ok": True,
            "modelo": "gemini-3.5-flash-lite",
            "resposta": "OK",
            "duracao_ms": 120,
        }

        resposta = self.client.post(
            reverse("ia:testar-conexao"),
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(resposta.status_code, 200)
        payload = resposta.json()
        self.assertTrue(payload["ok"])
        self.assertEqual(
            RequisicaoIA.objects.filter(status=RequisicaoIA.Status.SUCESSO).count(),
            1,
        )

    def test_administrador_ia_gerencia_cota_e_status_por_usuario(self):
        self.client.force_login(self.admin_ia)
        alvo = get_user_model().objects.create_user("medico1", password="teste")

        resposta = self.client.post(
            reverse("ia:gestao-usuario-update", args=[alvo.pk]),
            {
                "ia_habilitada": "on",
                "cota_mensal_tokens": "25000",
                "observacoes": "Cota clínica ampliada",
                "grupo_usuario_ia": "on",
            },
            follow=True,
        )
        self.assertEqual(resposta.status_code, 200)
        perfil = PerfilUsuarioIA.obter_para(alvo)
        self.assertTrue(perfil.ia_habilitada)
        self.assertEqual(perfil.cota_mensal_tokens, 25000)
        self.assertTrue(alvo.groups.filter(name="Usuário de IA").exists())


class ChatIAJsonTests(TestCase):
    def setUp(self):
        self.usuario = get_user_model().objects.create_user("chatia", password="teste")
        self.grupo, _ = Group.objects.get_or_create(name="Usuário de IA")
        permissoes = Permission.objects.filter(
            codename__in=["view_conversa", "usar_ia"]
        )
        self.grupo.permissions.set(permissoes)
        self.usuario.groups.add(self.grupo)
        self.conversa = Conversa.objects.create(
            usuario=self.usuario,
            modelo="gemini-3.5-flash-lite",
        )
        self.client.force_login(self.usuario)

    @patch("ia.views.chamar_ia")
    def test_endpoint_retorna_json_sanitizado_e_persiste_resposta(self, chamar):
        chamar.return_value = "**Olá** <script>alert('x')</script>"

        resposta = self.client.post(
            reverse("ia:chat-conversa", args=[self.conversa.pk]),
            {"message": "Olá"},
        )

        self.assertEqual(resposta.status_code, 200)
        payload = resposta.json()
        self.assertIn("<strong>Olá</strong>", payload["response"])
        self.assertNotIn("<script>", payload["response"])
        chamar.assert_called_once()

    @patch("ia.views.chamar_ia")
    def test_endpoint_retorna_429_quando_cota_excedida(self, chamar):
        chamar.side_effect = CotaMensalExcedidaError("Cota mensal excedida.")

        resposta = self.client.post(
            reverse("ia:chat-conversa", args=[self.conversa.pk]),
            {"message": "Olá"},
        )

        self.assertEqual(resposta.status_code, 429)
        self.assertIn("Cota mensal", resposta.json()["error"])

    def test_endpoint_rejeita_mensagem_vazia(self):
        resposta = self.client.post(
            reverse("ia:chat-conversa", args=[self.conversa.pk]),
            {"message": ""},
        )

        self.assertEqual(resposta.status_code, 400)
