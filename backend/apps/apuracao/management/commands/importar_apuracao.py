"""Importa a apuracao para o banco.

    python manage.py importar_apuracao                       # dados de 2022 que vem no projeto
    python manage.py importar_apuracao --xlsx PLANILHA.xlsx  # outra planilha no mesmo formato
    python manage.py importar_apuracao --json apps/apuracao/dados/apuracao_2026.json  # outro JSON
    python manage.py importar_apuracao --substituir          # apaga a existente e importa de novo
    python manage.py importar_apuracao --vazia               # mesma estrutura, votos em branco

Depois edite tudo em /django-admin/ > Apuracoes > (abrir) > "Abrir planilha".
"""
import json
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from apps.apuracao.services import importar

DADOS_2022 = Path(__file__).resolve().parents[2] / "dados" / "apuracao_2022.json"


class Command(BaseCommand):
    help = "Importa a planilha de apuracao (por padrao, a de 2022 incluida no projeto)."

    def add_arguments(self, parser):
        parser.add_argument("--xlsx", help="Caminho de um .xlsx no formato da planilha 2022.")
        parser.add_argument("--json", help="Caminho de um .json no formato de dados/apuracao_2022.json.")
        parser.add_argument("--titulo", help="Titulo (padrao: o do arquivo).")
        parser.add_argument("--ano", type=int, help="Ano (padrao: o do arquivo).")
        parser.add_argument("--slug", help="Endereco no site (padrao: o do arquivo).")
        parser.add_argument("--substituir", action="store_true",
                            help="Apaga a apuracao com o mesmo endereco antes de importar.")
        parser.add_argument("--vazia", action="store_true",
                            help="Importa locais, urnas e candidatos com os votos em branco.")
        parser.add_argument("--oculta", action="store_true",
                            help="Importa sem publicar no site.")

    def handle(self, *args, **opcoes):
        if opcoes["xlsx"]:
            from apps.apuracao.planilha import ler_planilha

            try:
                dados = ler_planilha(opcoes["xlsx"])
            except (OSError, RuntimeError, ValueError) as erro:
                raise CommandError(str(erro)) from erro
        else:
            arquivo = Path(opcoes["json"]) if opcoes["json"] else DADOS_2022
            try:
                dados = json.loads(arquivo.read_text(encoding="utf-8"))
            except (OSError, ValueError) as erro:
                raise CommandError(str(erro)) from erro

        for campo in ("titulo", "ano", "slug"):
            if opcoes[campo]:
                dados[campo] = opcoes[campo]
        if opcoes["oculta"]:
            dados["publicada"] = False
        if opcoes["vazia"]:
            for cargo in dados["cargos"]:
                for candidato in cargo["candidatos"]:
                    candidato["votos"] = [None] * len(candidato["votos"])

        try:
            apuracao = importar(dados, substituir=opcoes["substituir"])
        except ValidationError as erro:
            raise CommandError(" ".join(erro.messages)) from erro

        urnas = sum(len(local["urnas"]) for local in dados["locais"])
        candidatos = sum(len(cargo["candidatos"]) for cargo in dados["cargos"])
        self.stdout.write(self.style.SUCCESS(
            f"'{apuracao.titulo}' importada: {len(dados['locais'])} locais, {urnas} urnas, "
            f"{len(dados['cargos'])} cargos, {candidatos} candidatos."))
        self.stdout.write(f"Site: /apuracao/{apuracao.slug}  |  "
                          f"Edicao: /django-admin/apuracao/apuracao/{apuracao.pk}/planilha/")
