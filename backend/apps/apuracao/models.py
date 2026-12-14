"""Apuracao de votos por secao, no formato da planilha "APURACAO 2022".

Apuracao (ex.: "Apuracao 2022")
 |- LocalVotacao (ex.: "CEMEI")            -> colunas agrupadas da planilha
 |   '- Urna (secoes "43/42", aptos, comparecimento, faltosos) -> uma coluna
 '- Cargo (ex.: "Dep. Federal")            -> bloco de linhas
     '- Candidato (nome, numero)           -> uma linha
         '- Voto (candidato x urna)        -> uma celula

Celula vazia (quantidade = None) significa "ainda nao apurado"; 0 significa zero votos.
"""
from django.core.exceptions import ValidationError
from django.db import models
from django.utils.text import slugify


class Apuracao(models.Model):
    titulo = models.CharField("titulo", max_length=120)
    slug = models.SlugField("endereco", max_length=140, unique=True, blank=True,
                            help_text="Usado na URL do site: /apuracao/<endereco>.")
    ano = models.PositiveSmallIntegerField("ano")
    publicada = models.BooleanField(
        "visivel no site", default=True,
        help_text="Desmarque para esconder do site enquanto prepara a planilha.")
    observacao = models.TextField("observacao", blank=True,
                                  help_text="Texto opcional exibido acima da tabela no site.")
    versao = models.PositiveIntegerField(
        "versao", default=0, editable=False,
        help_text="Aumenta a cada alteracao; o site usa para atualizar em tempo real.")
    criado_em = models.DateTimeField("criado em", auto_now_add=True)
    atualizado_em = models.DateTimeField("atualizado em", auto_now=True)

    class Meta:
        verbose_name = "apuracao"
        verbose_name_plural = "apuracoes"
        ordering = ["-ano", "titulo"]

    def __str__(self):
        return self.titulo

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.titulo)[:120] or f"apuracao-{self.ano}"
            slug, n = base, 2
            while Apuracao.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug, n = f"{base}-{n}", n + 1
            self.slug = slug
        super().save(*args, **kwargs)


class LocalVotacao(models.Model):
    apuracao = models.ForeignKey(Apuracao, on_delete=models.CASCADE, related_name="locais")
    nome = models.CharField("local de votacao", max_length=160)
    ordem = models.PositiveIntegerField("ordem", default=0)

    class Meta:
        verbose_name = "local de votacao"
        verbose_name_plural = "locais de votacao"
        ordering = ["ordem", "id"]

    def __str__(self):
        return self.nome


class Urna(models.Model):
    local = models.ForeignKey(LocalVotacao, on_delete=models.CASCADE, related_name="urnas")
    secoes = models.CharField("secoes", max_length=60, blank=True,
                              help_text='Como na planilha, ex.: "41" ou "43/42".')
    aptos = models.PositiveIntegerField("aptos", null=True, blank=True)
    comparecimento = models.PositiveIntegerField(
        "comparecimento", null=True, blank=True,
        help_text="Se ficar vazio, o site mostra aptos - faltosos.")
    faltosos = models.PositiveIntegerField("faltosos", null=True, blank=True)
    ordem = models.PositiveIntegerField("ordem", default=0)

    class Meta:
        verbose_name = "urna / secao"
        verbose_name_plural = "urnas / secoes"
        ordering = ["ordem", "id"]

    def __str__(self):
        return f"{self.local} - secao {self.secoes or '?'}"

    @property
    def comparecimento_efetivo(self):
        if self.comparecimento is not None:
            return self.comparecimento
        if self.aptos is not None and self.faltosos is not None:
            return max(self.aptos - self.faltosos, 0)
        return None


class Cargo(models.Model):
    apuracao = models.ForeignKey(Apuracao, on_delete=models.CASCADE, related_name="cargos")
    nome = models.CharField("cargo", max_length=80)
    ordem = models.PositiveIntegerField("ordem", default=0)

    class Meta:
        verbose_name = "cargo"
        verbose_name_plural = "cargos"
        ordering = ["ordem", "id"]

    def __str__(self):
        return self.nome


class Candidato(models.Model):
    cargo = models.ForeignKey(Cargo, on_delete=models.CASCADE, related_name="candidatos")
    nome = models.CharField("nome", max_length=120)
    numero = models.CharField("numero", max_length=10, blank=True)
    partido = models.CharField("partido", max_length=30, blank=True)
    referencia = models.PositiveIntegerField(
        "referencia", null=True, blank=True,
        help_text="Numero da coluna A da planilha original (uso interno, nao aparece no site).")
    ordem = models.PositiveIntegerField("ordem", default=0)

    class Meta:
        verbose_name = "candidato"
        verbose_name_plural = "candidatos"
        ordering = ["ordem", "id"]

    def __str__(self):
        return f"{self.nome} {self.numero}".strip()


class Voto(models.Model):
    candidato = models.ForeignKey(Candidato, on_delete=models.CASCADE, related_name="votos")
    urna = models.ForeignKey(Urna, on_delete=models.CASCADE, related_name="votos")
    quantidade = models.PositiveIntegerField("votos", null=True, blank=True)

    class Meta:
        verbose_name = "voto"
        verbose_name_plural = "votos"
        constraints = [
            models.UniqueConstraint(fields=["candidato", "urna"], name="voto_unico_por_urna"),
        ]

    def __str__(self):
        return f"{self.candidato} @ {self.urna}: {self.quantidade}"

    def clean(self):
        if (self.candidato_id and self.urna_id
                and self.candidato.cargo.apuracao_id != self.urna.local.apuracao_id):
            raise ValidationError("Candidato e urna precisam ser da mesma apuracao.")
