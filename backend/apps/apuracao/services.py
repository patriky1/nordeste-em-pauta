"""Montagem da tabela e edicao celula a celula (usadas pela API e pelo admin)."""
from django.core.exceptions import ValidationError
from django.db import transaction

from .models import Apuracao, Candidato, Cargo, LocalVotacao, Urna, Voto
from .signals import nova_versao

LIMITE_VOTOS = 1_000_000


def _soma(valores):
    numeros = [v for v in valores if v is not None]
    return sum(numeros) if numeros else None


def montar_tabela(apuracao):
    """Tabela inteira em poucas consultas. `votos` de cada candidato segue a ordem de `urnas`."""
    locais = list(LocalVotacao.objects.filter(apuracao=apuracao).prefetch_related("urnas"))
    urnas = [urna for local in locais for urna in local.urnas.all()]
    cargos = list(Cargo.objects.filter(apuracao=apuracao).prefetch_related("candidatos"))
    candidatos_ids = [c.pk for cargo in cargos for c in cargo.candidatos.all()]
    votos = {
        (candidato_id, urna_id): quantidade
        for candidato_id, urna_id, quantidade in Voto.objects.filter(
            candidato_id__in=candidatos_ids).values_list("candidato_id", "urna_id", "quantidade")
    }

    dados_urnas = [{
        "id": urna.pk, "local_id": urna.local_id, "secoes": urna.secoes,
        "aptos": urna.aptos, "comparecimento": urna.comparecimento_efetivo,
        "comparecimento_informado": urna.comparecimento is not None,
        "faltosos": urna.faltosos,
    } for urna in urnas]

    dados_cargos = []
    for cargo in cargos:
        linhas = []
        for candidato in cargo.candidatos.all():
            lista = [votos.get((candidato.pk, urna.pk)) for urna in urnas]
            linhas.append({
                "id": candidato.pk, "nome": candidato.nome, "numero": candidato.numero,
                "partido": candidato.partido,
                "referencia": candidato.referencia, "votos": lista, "total": _soma(lista) or 0,
            })
        total_cargo = sum(linha["total"] for linha in linhas)
        for linha in linhas:
            linha["percentual"] = round(100 * linha["total"] / total_cargo, 2) if total_cargo else 0
        por_urna = [_soma(linha["votos"][i] for linha in linhas) for i in range(len(urnas))]
        dados_cargos.append({
            "id": cargo.pk, "nome": cargo.nome, "candidatos": linhas,
            "total": total_cargo, "total_por_urna": por_urna,
        })

    return {
        "id": apuracao.pk, "slug": apuracao.slug, "titulo": apuracao.titulo,
        "ano": apuracao.ano, "observacao": apuracao.observacao,
        "publicada": apuracao.publicada, "versao": apuracao.versao,
        "atualizado_em": apuracao.atualizado_em.isoformat(),
        "locais": [{
            "id": local.pk, "nome": local.nome,
            "urnas": [u for u in dados_urnas if u["local_id"] == local.pk],
        } for local in locais],
        "urnas": dados_urnas,
        "cargos": dados_cargos,
        "totais": {
            "aptos": _soma(u["aptos"] for u in dados_urnas),
            "comparecimento": _soma(u["comparecimento"] for u in dados_urnas),
            "faltosos": _soma(u["faltosos"] for u in dados_urnas),
            "urnas": len(dados_urnas),
        },
    }


# ----------------------------------------------------------------- edicao (admin)

def _inteiro(valor, campo="valor"):
    """'' / None -> None (celula vazia); texto numerico -> int >= 0."""
    if valor is None:
        return None
    texto = str(valor).strip().replace(".", "")
    if texto == "":
        return None
    if not texto.isdigit():
        raise ValidationError(f"{campo}: use so numeros inteiros (ou deixe vazio).")
    numero = int(texto)
    if numero > LIMITE_VOTOS:
        raise ValidationError(f"{campo}: valor alto demais.")
    return numero


def _texto(valor, campo, maximo, obrigatorio=True):
    texto = " ".join(str(valor or "").split())
    if obrigatorio and not texto:
        raise ValidationError(f"{campo} nao pode ficar vazio.")
    if len(texto) > maximo:
        raise ValidationError(f"{campo}: no maximo {maximo} caracteres.")
    return texto


CAMPOS_URNA = {"secoes": "texto", "aptos": "int", "comparecimento": "int", "faltosos": "int"}
CAMPOS_CANDIDATO = {"nome": 120, "numero": 10, "partido": 30}


@transaction.atomic
def salvar_celula(apuracao, dados):
    """Aplica uma edicao vinda da planilha do admin. Devolve o valor gravado.

    dados = {"tipo": "voto", "candidato": id, "urna": id, "valor": "12"}
          | {"tipo": "urna", "id": id, "campo": "aptos", "valor": "300"}
          | {"tipo": "candidato", "id": id, "campo": "nome", "valor": "Fulano"}
          | {"tipo": "local" | "cargo", "id": id, "campo": "nome", "valor": "..."}
    """
    tipo = dados.get("tipo")
    if tipo == "voto":
        candidato = Candidato.objects.filter(
            pk=dados.get("candidato"), cargo__apuracao=apuracao).first()
        urna = Urna.objects.filter(pk=dados.get("urna"), local__apuracao=apuracao).first()
        if candidato is None or urna is None:
            raise ValidationError("Celula nao encontrada nesta apuracao.")
        valor = _inteiro(dados.get("valor"), "Votos")
        Voto.objects.update_or_create(candidato=candidato, urna=urna,
                                      defaults={"quantidade": valor})
        return valor

    if tipo == "urna":
        urna = Urna.objects.filter(pk=dados.get("id"), local__apuracao=apuracao).first()
        campo = dados.get("campo")
        if urna is None or campo not in CAMPOS_URNA:
            raise ValidationError("Campo da urna invalido.")
        if CAMPOS_URNA[campo] == "int":
            valor = _inteiro(dados.get("valor"), campo.capitalize())
        else:
            valor = _texto(dados.get("valor"), "Secoes", 60, obrigatorio=False)
        setattr(urna, campo, valor)
        urna.save(update_fields=[campo])
        return valor

    if tipo == "candidato":
        candidato = Candidato.objects.filter(
            pk=dados.get("id"), cargo__apuracao=apuracao).first()
        campo = dados.get("campo")
        if candidato is None or campo not in CAMPOS_CANDIDATO:
            raise ValidationError("Campo do candidato invalido.")
        valor = _texto(dados.get("valor"), campo.capitalize(), CAMPOS_CANDIDATO[campo],
                       obrigatorio=campo == "nome")
        setattr(candidato, campo, valor)
        candidato.save(update_fields=[campo])
        return valor

    if tipo in ("local", "cargo"):
        modelo = LocalVotacao if tipo == "local" else Cargo
        objeto = modelo.objects.filter(pk=dados.get("id"), apuracao=apuracao).first()
        if objeto is None or dados.get("campo") != "nome":
            raise ValidationError("Campo invalido.")
        objeto.nome = _texto(dados.get("valor"), "Nome", 160 if tipo == "local" else 80)
        objeto.save(update_fields=["nome"])
        return objeto.nome

    raise ValidationError("Tipo de edicao desconhecido.")


@transaction.atomic
def adicionar_candidato(apuracao, cargo_id, nome, numero=""):
    cargo = Cargo.objects.filter(pk=cargo_id, apuracao=apuracao).first()
    if cargo is None:
        raise ValidationError("Cargo nao encontrado.")
    ultimo = cargo.candidatos.order_by("-ordem").values_list("ordem", flat=True).first() or 0
    return Candidato.objects.create(
        cargo=cargo, nome=_texto(nome, "Nome", 120),
        numero=_texto(numero, "Numero", 10, obrigatorio=False), ordem=ultimo + 1)


@transaction.atomic
def adicionar_urna(apuracao, local_id, secoes=""):
    local = LocalVotacao.objects.filter(pk=local_id, apuracao=apuracao).first()
    if local is None:
        raise ValidationError("Local nao encontrado.")
    ultimo = local.urnas.order_by("-ordem").values_list("ordem", flat=True).first() or 0
    return Urna.objects.create(local=local, secoes=_texto(secoes, "Secoes", 60, False),
                               ordem=ultimo + 1)


# ----------------------------------------------------------------- importacao

@transaction.atomic
def importar(dados, substituir=False):
    """Cria uma apuracao a partir do dicionario de `planilha.ler_planilha` (ou do JSON)."""
    slug = dados["slug"]
    existente = Apuracao.objects.filter(slug=slug).first()
    if existente is not None:
        if not substituir:
            raise ValidationError(
                f"Ja existe a apuracao '{slug}'. Use --substituir para apagar e importar de novo.")
        existente.delete()

    apuracao = Apuracao.objects.create(
        titulo=dados["titulo"], slug=slug, ano=dados["ano"],
        publicada=dados.get("publicada", True), observacao=dados.get("observacao", ""))
    urnas = []
    for i, local_dados in enumerate(dados["locais"], 1):
        local = LocalVotacao.objects.create(apuracao=apuracao, nome=local_dados["nome"], ordem=i)
        for j, u in enumerate(local_dados["urnas"], 1):
            urnas.append(Urna(local=local, ordem=j, secoes=u.get("secoes", ""),
                              aptos=u.get("aptos"), comparecimento=u.get("comparecimento"),
                              faltosos=u.get("faltosos")))
    urnas = Urna.objects.bulk_create(urnas)

    votos = []
    for i, cargo_dados in enumerate(dados["cargos"], 1):
        cargo = Cargo.objects.create(apuracao=apuracao, nome=cargo_dados["nome"], ordem=i)
        candidatos = Candidato.objects.bulk_create([
            Candidato(cargo=cargo, nome=c["nome"], numero=c.get("numero", ""),
                      partido=c.get("partido", ""),
                      referencia=c.get("referencia"), ordem=j)
            for j, c in enumerate(cargo_dados["candidatos"], 1)
        ])
        for candidato, c in zip(candidatos, cargo_dados["candidatos"]):
            for urna, quantidade in zip(urnas, c["votos"]):
                if quantidade is not None:
                    votos.append(Voto(candidato=candidato, urna=urna, quantidade=quantidade))
    Voto.objects.bulk_create(votos, batch_size=1000)
    nova_versao(apuracao.pk)
    apuracao.refresh_from_db()
    return apuracao
