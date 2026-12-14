"""Qualquer alteracao na planilha aumenta Apuracao.versao.

E o que permite ao site e as outras telas do admin perceberem mudancas em tempo real
consultando so um numero, sem baixar a tabela inteira.
"""
from django.db.models import F
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver
from django.utils import timezone

from .models import Apuracao, Candidato, Cargo, LocalVotacao, Urna, Voto


def apuracao_id_de(instancia):
    if isinstance(instancia, (LocalVotacao, Cargo)):
        return instancia.apuracao_id
    if isinstance(instancia, Urna):
        return LocalVotacao.objects.filter(pk=instancia.local_id).values_list(
            "apuracao_id", flat=True).first()
    if isinstance(instancia, Candidato):
        return Cargo.objects.filter(pk=instancia.cargo_id).values_list(
            "apuracao_id", flat=True).first()
    if isinstance(instancia, Voto):
        return Candidato.objects.filter(pk=instancia.candidato_id).values_list(
            "cargo__apuracao_id", flat=True).first()
    return None


def nova_versao(apuracao_id):
    if apuracao_id:
        Apuracao.objects.filter(pk=apuracao_id).update(
            versao=F("versao") + 1, atualizado_em=timezone.now())


@receiver(post_save, sender=LocalVotacao)
@receiver(post_save, sender=Urna)
@receiver(post_save, sender=Cargo)
@receiver(post_save, sender=Candidato)
@receiver(post_save, sender=Voto)
@receiver(post_delete, sender=LocalVotacao)
@receiver(post_delete, sender=Urna)
@receiver(post_delete, sender=Cargo)
@receiver(post_delete, sender=Candidato)
@receiver(post_delete, sender=Voto)
def marcar_alteracao(sender, instance, **kwargs):
    nova_versao(apuracao_id_de(instance))


@receiver(post_save, sender=Apuracao)
def marcar_alteracao_apuracao(sender, instance, created, raw=False, **kwargs):
    if not created and not raw:
        nova_versao(instance.pk)
