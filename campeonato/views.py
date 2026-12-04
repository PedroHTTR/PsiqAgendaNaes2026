from braces.views import GroupRequiredMixin
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.db.models.deletion import ProtectedError
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, UpdateView
from django.views.generic.detail import DetailView
from django.views.generic.list import ListView
from django_filters.views import FilterView

from .filters import ConsultaFilter, PacienteFilter, ProfissionalFilter
from .forms import ConsultaForm, PacienteForm
from .models import (
    Campeonato,
    Campus,
    Consulta,
    Etapa,
    Inscricao,
    Jogador,
    Jogo,
    Modalidade,
    Paciente,
    Profissional,
)


class BaseLoginMixin(LoginRequiredMixin):
    login_url = reverse_lazy('login')


class ProtectedDeleteMessageMixin(SuccessMessageMixin):
    error_protected_message = (
        'Não é possível excluir este registro pois existem outros dados vinculados a ele.'
    )

    def form_valid(self, form):
        try:
            return super().form_valid(form)
        except ProtectedError:
            messages.error(self.request, self.error_protected_message)
            return redirect(self.get_success_url())


class CampusCreate(GroupRequiredMixin, SuccessMessageMixin, CreateView):
    group_required = ['Administrador']
    model = Campus
    fields = ['nome']
    template_name = 'campeonato/form.html'
    success_url = reverse_lazy('campus-list')
    success_message = 'Campus cadastrado com sucesso.'
    extra_context = {
        'titulo': 'Cadastro de Campus',
        'botao': 'Criar Campus',
    }


class CampusUpdate(GroupRequiredMixin, SuccessMessageMixin, UpdateView):
    group_required = ['Administrador']
    model = Campus
    fields = ['nome']
    template_name = 'campeonato/form.html'
    success_url = reverse_lazy('campus-list')
    success_message = 'Campus atualizado com sucesso.'
    extra_context = {
        'titulo': 'Editar dados do Campus',
        'botao': 'Atualizar Campus',
    }


class CampusDelete(GroupRequiredMixin, ProtectedDeleteMessageMixin, DeleteView):
    group_required = ['Administrador']
    model = Campus
    template_name = 'campeonato/form.html'
    success_url = reverse_lazy('campus-list')
    success_message = 'Campus excluído com sucesso.'
    extra_context = {
        'titulo': 'Excluir Campus',
        'botao': 'Sim, excluir!',
    }


class CampusList(BaseLoginMixin, ListView):
    model = Campus
    template_name = 'campeonato/list/campus.html'
    paginate_by = 30


class CampusDetail(BaseLoginMixin, DetailView):
    model = Campus
    template_name = 'campeonato/detail/campus.html'


#########################################################


class ModalidadeCreate(GroupRequiredMixin, SuccessMessageMixin, CreateView):
    group_required = ['Administrador']
    model = Modalidade
    fields = ['nome']
    template_name = 'campeonato/form.html'
    success_url = reverse_lazy('modalidade-list')
    success_message = 'Modalidade cadastrada com sucesso.'
    extra_context = {
        'titulo': 'Cadastro de Modalidade',
        'botao': 'Criar Modalidade',
    }


class ModalidadeUpdate(GroupRequiredMixin, SuccessMessageMixin, UpdateView):
    group_required = ['Administrador']
    model = Modalidade
    fields = ['nome']
    template_name = 'campeonato/form.html'
    success_url = reverse_lazy('modalidade-list')
    success_message = 'Modalidade atualizada com sucesso.'
    extra_context = {
        'titulo': 'Editar dados da Modalidade',
        'botao': 'Atualizar Modalidade',
    }


class ModalidadeDelete(GroupRequiredMixin, ProtectedDeleteMessageMixin, DeleteView):
    group_required = ['Administrador']
    model = Modalidade
    template_name = 'campeonato/form.html'
    success_url = reverse_lazy('modalidade-list')
    success_message = 'Modalidade excluída com sucesso.'
    extra_context = {
        'titulo': 'Excluir Modalidade',
        'botao': 'Sim, excluir!',
    }


class ModalidadeList(BaseLoginMixin, ListView):
    model = Modalidade
    template_name = 'campeonato/list/modalidade.html'
    paginate_by = 30

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['total_modalidades'] = self.get_queryset().count()
        return context


class ModalidadeDetail(BaseLoginMixin, DetailView):
    model = Modalidade
    template_name = 'campeonato/detail/modalidade.html'


#########################################################


class EtapaCreate(GroupRequiredMixin, SuccessMessageMixin, CreateView):
    group_required = ['Administrador']
    model = Etapa
    fields = ['nome', 'sequencia', 'quantidade_jogos']
    template_name = 'campeonato/form.html'
    success_url = reverse_lazy('etapa-list')
    success_message = 'Etapa cadastrada com sucesso.'
    extra_context = {
        'titulo': 'Cadastro de Etapa',
        'botao': 'Criar Etapa',
        'largura': 8,
    }


class EtapaUpdate(GroupRequiredMixin, SuccessMessageMixin, UpdateView):
    group_required = ['Administrador']
    model = Etapa
    fields = ['nome', 'sequencia', 'quantidade_jogos']
    template_name = 'campeonato/form.html'
    success_url = reverse_lazy('etapa-list')
    success_message = 'Etapa atualizada com sucesso.'
    extra_context = {
        'titulo': 'Editar dados da Etapa',
        'botao': 'Atualizar Etapa',
    }


class EtapaDelete(GroupRequiredMixin, ProtectedDeleteMessageMixin, DeleteView):
    group_required = ['Administrador']
    model = Etapa
    template_name = 'campeonato/form.html'
    success_url = reverse_lazy('etapa-list')
    success_message = 'Etapa excluída com sucesso.'
    extra_context = {
        'titulo': 'Excluir Etapa',
        'botao': 'Sim, excluir!',
    }


class EtapaList(GroupRequiredMixin, ListView):
    group_required = ['Administrador']
    model = Etapa
    template_name = 'campeonato/list/etapa.html'
    paginate_by = 30


class EtapaDetail(GroupRequiredMixin, DetailView):
    group_required = ['Administrador']
    model = Etapa
    template_name = 'campeonato/detail/etapa.html'


class JogadorCreate(BaseLoginMixin, SuccessMessageMixin, CreateView):
    model = Jogador
    fields = ['nome', 'id_jogador', 'campus', 'usuario']
    template_name = 'campeonato/form.html'
    success_url = reverse_lazy('jogador-list')
    success_message = 'Jogador cadastrado com sucesso.'
    extra_context = {
        'titulo': 'Cadastro de Jogador',
        'botao': 'Criar Jogador',
    }


class JogadorUpdate(GroupRequiredMixin, SuccessMessageMixin, UpdateView):
    group_required = ['Administrador', 'Organização']
    model = Jogador
    fields = ['nome', 'id_jogador', 'campus', 'usuario']
    template_name = 'campeonato/form.html'
    success_url = reverse_lazy('jogador-list')
    success_message = 'Jogador atualizado com sucesso.'
    extra_context = {
        'titulo': 'Editar dados do Jogador',
        'botao': 'Atualizar Jogador',
    }


class JogadorDelete(GroupRequiredMixin, ProtectedDeleteMessageMixin, DeleteView):
    group_required = ['Administrador']
    model = Jogador
    template_name = 'campeonato/form.html'
    success_url = reverse_lazy('jogador-list')
    success_message = 'Jogador excluído com sucesso.'
    extra_context = {
        'titulo': 'Excluir Jogador',
        'botao': 'Sim, excluir!',
    }


class JogadorList(GroupRequiredMixin, ListView):
    group_required = ['Administrador', 'Organização']
    model = Jogador
    template_name = 'campeonato/list/jogador.html'
    paginate_by = 30

    def get_queryset(self):
        return super().get_queryset().select_related('campus')


class JogadorDetail(GroupRequiredMixin, DetailView):
    group_required = ['Administrador', 'Organização']
    model = Jogador
    template_name = 'campeonato/detail/jogador.html'


#########################################################
# Domínio Clínico (Pacientes, Profissionais e Consultas)
#########################################################


class PacienteCreate(BaseLoginMixin, SuccessMessageMixin, CreateView):
    model = Paciente
    form_class = PacienteForm
    template_name = 'campeonato/form.html'
    success_url = reverse_lazy('paciente-list')
    success_message = 'Paciente cadastrado com sucesso.'
    extra_context = {
        'titulo': 'Cadastro de Paciente',
        'botao': 'Criar Paciente',
    }


class PacienteUpdate(BaseLoginMixin, SuccessMessageMixin, UpdateView):
    model = Paciente
    form_class = PacienteForm
    template_name = 'campeonato/form.html'
    success_url = reverse_lazy('paciente-list')
    success_message = 'Dados do paciente atualizados com sucesso.'
    extra_context = {
        'titulo': 'Editar dados do Paciente',
        'botao': 'Atualizar Paciente',
    }


class PacienteDelete(BaseLoginMixin, ProtectedDeleteMessageMixin, DeleteView):
    model = Paciente
    template_name = 'campeonato/form.html'
    success_url = reverse_lazy('paciente-list')
    success_message = 'Paciente excluído com sucesso.'
    error_protected_message = (
        'Não é possível excluir este paciente pois há consultas registradas para ele.'
    )
    extra_context = {
        'titulo': 'Excluir Paciente',
        'botao': 'Sim, excluir!',
    }


class PacienteList(BaseLoginMixin, FilterView):
    model = Paciente
    filterset_class = PacienteFilter
    template_name = 'campeonato/list/paciente.html'
    paginate_by = 30

    def get_queryset(self):
        return super().get_queryset().order_by('nome', 'pk')


class PacienteDetail(BaseLoginMixin, DetailView):
    model = Paciente
    template_name = 'campeonato/detail/paciente.html'


class ProfissionalCreate(BaseLoginMixin, SuccessMessageMixin, CreateView):
    model = Profissional
    fields = ['nome', 'especialidade', 'registro', 'ativo']
    template_name = 'campeonato/form.html'
    success_url = reverse_lazy('profissional-list')
    success_message = 'Profissional cadastrado com sucesso.'
    extra_context = {
        'titulo': 'Cadastro de Profissional',
        'botao': 'Criar Profissional',
    }


class ProfissionalUpdate(BaseLoginMixin, SuccessMessageMixin, UpdateView):
    model = Profissional
    fields = ['nome', 'especialidade', 'registro', 'ativo']
    template_name = 'campeonato/form.html'
    success_url = reverse_lazy('profissional-list')
    success_message = 'Dados do profissional atualizados com sucesso.'
    extra_context = {
        'titulo': 'Editar dados do Profissional',
        'botao': 'Atualizar Profissional',
    }


class ProfissionalDelete(BaseLoginMixin, ProtectedDeleteMessageMixin, DeleteView):
    model = Profissional
    template_name = 'campeonato/form.html'
    success_url = reverse_lazy('profissional-list')
    success_message = 'Profissional excluído com sucesso.'
    error_protected_message = (
        'Não é possível excluir este profissional pois há consultas vinculadas a ele.'
    )
    extra_context = {
        'titulo': 'Excluir Profissional',
        'botao': 'Sim, excluir!',
    }


class ProfissionalList(BaseLoginMixin, FilterView):
    model = Profissional
    filterset_class = ProfissionalFilter
    template_name = 'campeonato/list/profissional.html'
    paginate_by = 30

    def get_queryset(self):
        return super().get_queryset().order_by('nome', 'pk')


class ProfissionalDetail(BaseLoginMixin, DetailView):
    model = Profissional
    template_name = 'campeonato/detail/profissional.html'


class ConsultaCreate(BaseLoginMixin, SuccessMessageMixin, CreateView):
    model = Consulta
    form_class = ConsultaForm
    template_name = 'campeonato/form.html'
    success_url = reverse_lazy('consulta-list')
    success_message = 'Consulta agendada com sucesso.'
    extra_context = {
        'titulo': 'Agendar Consulta',
        'botao': 'Agendar Consulta',
        'largura': 8,
    }

    def form_valid(self, form):
        form.instance.criado_por = self.request.user
        return super().form_valid(form)


class ConsultaUpdate(BaseLoginMixin, SuccessMessageMixin, UpdateView):
    model = Consulta
    form_class = ConsultaForm
    template_name = 'campeonato/form.html'
    success_url = reverse_lazy('consulta-list')
    success_message = 'Consulta atualizada com sucesso.'
    extra_context = {
        'titulo': 'Editar Consulta',
        'botao': 'Atualizar Consulta',
        'largura': 8,
    }

    def get_queryset(self):
        return super().get_queryset().filter(criado_por=self.request.user)

    def form_valid(self, form):
        form.instance.criado_por = self.request.user
        return super().form_valid(form)


class ConsultaDelete(BaseLoginMixin, ProtectedDeleteMessageMixin, DeleteView):
    model = Consulta
    template_name = 'campeonato/form.html'
    success_url = reverse_lazy('consulta-list')
    success_message = 'Consulta excluída com sucesso.'
    extra_context = {
        'titulo': 'Excluir Consulta',
        'botao': 'Sim, excluir!',
    }

    def get_queryset(self):
        return super().get_queryset().filter(criado_por=self.request.user)


class ConsultaList(BaseLoginMixin, FilterView):
    model = Consulta
    filterset_class = ConsultaFilter
    template_name = 'campeonato/list/consulta.html'
    paginate_by = 30

    def get_queryset(self):
        return (
            super()
            .get_queryset()
            .filter(criado_por=self.request.user)
            .select_related('paciente', 'profissional')
            .order_by('data_hora')
        )


class ConsultaDetail(BaseLoginMixin, DetailView):
    model = Consulta
    template_name = 'campeonato/detail/consulta.html'

    def get_queryset(self):
        return (
            super()
            .get_queryset()
            .filter(criado_por=self.request.user)
            .select_related('paciente', 'profissional')
        )


##########################################################


class CampeonatoCreate(GroupRequiredMixin, SuccessMessageMixin, CreateView):
    group_required = ['Administrador', 'Organização']
    model = Campeonato
    fields = ['nome', 'campus', 'data', 'data_inscricao', 'modalidades']
    template_name = 'campeonato/form.html'
    success_url = reverse_lazy('campeonato-list')
    success_message = 'Campeonato cadastrado com sucesso.'
    extra_context = {
        'titulo': 'Cadastro de Campeonato',
        'botao': 'Criar Campeonato',
    }

    def get_success_url(self):
        return reverse_lazy('campeonato-detail', kwargs={'pk': self.object.pk})

    def form_valid(self, form):
        form.instance.cadastrado_por = self.request.user
        return super().form_valid(form)


class CampeonatoUpdate(GroupRequiredMixin, SuccessMessageMixin, UpdateView):
    group_required = ['Administrador', 'Organização']
    model = Campeonato
    fields = ['nome', 'campus', 'data', 'data_inscricao', 'modalidades']
    template_name = 'campeonato/form.html'
    success_url = reverse_lazy('campeonato-list')
    success_message = 'Campeonato atualizado com sucesso.'
    extra_context = {
        'titulo': 'Editar dados do Campeonato',
        'botao': 'Atualizar Campeonato',
    }

    def get_queryset(self):
        return super().get_queryset().filter(cadastrado_por=self.request.user)


class CampeonatoDelete(GroupRequiredMixin, ProtectedDeleteMessageMixin, DeleteView):
    group_required = ['Administrador']
    model = Campeonato
    template_name = 'campeonato/form.html'
    success_url = reverse_lazy('campeonato-list')
    success_message = 'Campeonato excluído com sucesso.'
    extra_context = {
        'titulo': 'Excluir Campeonato',
        'botao': 'Sim, excluir!',
    }

    def get_queryset(self):
        return super().get_queryset().filter(cadastrado_por=self.request.user)


class CampeonatoList(BaseLoginMixin, ListView):
    model = Campeonato
    template_name = 'campeonato/list/campeonato.html'
    paginate_by = 30

    def get_queryset(self):
        qs = super().get_queryset()
        qs = qs.filter(cadastrado_por=self.request.user)
        qs = qs.select_related('campus')
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['total_campeonatos'] = Campeonato.objects.all().count()
        context['total_filtrado'] = self.get_queryset().count()
        return context


class CampeonatoDetail(BaseLoginMixin, DetailView):
    model = Campeonato
    template_name = 'campeonato/detail/campeonato.html'

    def get_queryset(self):
        return super().get_queryset().filter(cadastrado_por=self.request.user)


class InscricaoCreate(BaseLoginMixin, SuccessMessageMixin, CreateView):
    model = Inscricao
    fields = ['nome_time', 'jogadores', 'campeonato', 'modalidade', 'inscrito_por']
    template_name = 'campeonato/form.html'
    success_url = reverse_lazy('inscricao-list')
    success_message = 'Inscrição realizada com sucesso.'
    extra_context = {
        'titulo': 'Cadastro de Inscrição',
        'botao': 'Criar Inscrição',
    }


class InscricaoUpdate(BaseLoginMixin, SuccessMessageMixin, UpdateView):
    model = Inscricao
    fields = ['nome_time', 'jogadores', 'campeonato', 'modalidade', 'confirmada', 'confirmada_em', 'inscrito_por']
    template_name = 'campeonato/form.html'
    success_url = reverse_lazy('inscricao-list')
    success_message = 'Inscrição atualizada com sucesso.'
    extra_context = {
        'titulo': 'Editar dados da Inscrição',
        'botao': 'Atualizar Inscrição',
    }


class InscricaoDelete(BaseLoginMixin, ProtectedDeleteMessageMixin, DeleteView):
    model = Inscricao
    template_name = 'campeonato/form.html'
    success_url = reverse_lazy('inscricao-list')
    success_message = 'Inscrição excluída com sucesso.'
    extra_context = {
        'titulo': 'Excluir Inscrição',
        'botao': 'Sim, excluir!',
    }


class InscricaoList(BaseLoginMixin, ListView):
    model = Inscricao
    template_name = 'campeonato/list/inscricao.html'
    paginate_by = 30

    def get_queryset(self):
        return super().get_queryset().select_related('campeonato', 'modalidade')


class InscricaoDetail(BaseLoginMixin, DetailView):
    model = Inscricao
    template_name = 'campeonato/detail/inscricao.html'


class JogoCreate(GroupRequiredMixin, SuccessMessageMixin, CreateView):
    group_required = ['Administrador', 'Organização']
    model = Jogo
    fields = ['time_1', 'time_2', 'data_hora', 'etapa', 'modalidade', 'vencedor', 'resultado', 'cadastrado_por']
    template_name = 'campeonato/form.html'
    success_url = reverse_lazy('jogo-list')
    success_message = 'Jogo cadastrado com sucesso.'
    extra_context = {
        'titulo': 'Cadastro de Jogo',
        'botao': 'Criar Jogo',
    }


class JogoUpdate(GroupRequiredMixin, SuccessMessageMixin, UpdateView):
    group_required = ['Administrador', 'Organização']
    model = Jogo
    fields = ['time_1', 'time_2', 'data_hora', 'etapa', 'modalidade', 'vencedor', 'resultado', 'cadastrado_por']
    template_name = 'campeonato/form.html'
    success_url = reverse_lazy('jogo-list')
    success_message = 'Jogo atualizado com sucesso.'
    extra_context = {
        'titulo': 'Editar dados do Jogo',
        'botao': 'Atualizar Jogo',
    }


class JogoDelete(GroupRequiredMixin, ProtectedDeleteMessageMixin, DeleteView):
    group_required = ['Administrador', 'Organização']
    model = Jogo
    template_name = 'campeonato/form.html'
    success_url = reverse_lazy('jogo-list')
    success_message = 'Jogo excluído com sucesso.'
    extra_context = {
        'titulo': 'Excluir Jogo',
        'botao': 'Sim, excluir!',
    }


class JogoList(ListView):
    model = Jogo
    template_name = 'campeonato/list/jogo.html'
    paginate_by = 30

    def get_queryset(self):
        return super().get_queryset().select_related(
            'time_1', 'time_2', 'etapa'
        )


class JogoDetail(DetailView):
    model = Jogo
    template_name = 'campeonato/detail/jogo.html'
