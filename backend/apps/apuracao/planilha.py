"""Leitura da planilha no formato "APURACAO 2022" (.xlsx).

Formato esperado (o da PLANILHA_2022_final.xlsx):
- linha 2: nome do local de votacao no inicio de cada grupo de colunas (celulas mescladas);
- linha 3: SECOES | linha 4: APTOS | linha 5: COMP | linha 6: FALTOSOS (rotulos na coluna C);
- da linha 7 em diante: coluna B com o nome do cargo (ex.: "DEP. FEDERAL"), seguido dos
  candidatos, um por linha, com os votos de cada urna nas colunas;
- colunas sem APTOS (separadores e a coluna de total) sao ignoradas; o total e recalculado.

Precisa do openpyxl (`pip install openpyxl`), so para importar um .xlsx novo.
"""
import re

CARGOS_CONHECIDOS = {
    "DEP. FEDERAL": "Deputado Federal",
    "DEP. ESTADUAL": "Deputado Estadual",
    "SENADOR": "Senador",
    "GOVERNADOR": "Governador",
    "PRESIDENTE": "Presidente",
}
PREFIXOS_CARGO = ("DEP", "VEREADOR", "PREFEITO", "SENADOR", "GOVERNADOR", "PRESIDENTE")
NUMERO_NO_FIM = re.compile(r"^(.*\S)\s+(\d{2,5})$")


def _texto(valor):
    return " ".join(str(valor).split()) if valor is not None else ""


def _inteiro(valor):
    if valor is None or (isinstance(valor, str) and not valor.strip()):
        return None
    if isinstance(valor, bool):
        return None
    if isinstance(valor, (int, float)):
        return int(valor) if valor >= 0 else None
    texto = str(valor).strip()
    return int(texto) if texto.isdigit() else None


def separar_numero(nome):
    """'WELLINGTON ROBERTO 2222' -> ('WELLINGTON ROBERTO', '2222')."""
    nome = _texto(nome)
    achado = NUMERO_NO_FIM.match(nome)
    return (achado.group(1), achado.group(2)) if achado else (nome, "")


def ler_planilha(caminho, titulo="Apuração 2022", ano=2022, slug="apuracao-2022"):
    try:
        import openpyxl
    except ImportError as erro:  # pragma: no cover
        raise RuntimeError("Para ler .xlsx instale o openpyxl: pip install openpyxl") from erro

    ws = openpyxl.load_workbook(caminho, data_only=True).active

    def linha_do_rotulo(rotulo):
        for linha in range(1, 15):
            if _texto(ws.cell(linha, 3).value).upper().startswith(rotulo):
                return linha
        return None

    l_secoes, l_aptos = linha_do_rotulo("SE"), linha_do_rotulo("APTOS")
    l_comp, l_faltosos = linha_do_rotulo("COMP"), linha_do_rotulo("FALTOSOS")
    if not l_aptos:
        raise ValueError("Linha APTOS nao encontrada na coluna C.")
    l_locais = (l_secoes or l_aptos) - 1

    # colunas de urna: as que tem APTOS preenchido
    colunas, locais, atual = [], [], None
    for coluna in range(4, ws.max_column + 1):
        nome_local = _texto(ws.cell(l_locais, coluna).value)
        if nome_local:
            atual = {"nome": nome_local, "urnas": []}
            locais.append(atual)
        if _inteiro(ws.cell(l_aptos, coluna).value) is None or atual is None:
            continue
        colunas.append(coluna)
        atual["urnas"].append({
            "secoes": _texto(ws.cell(l_secoes, coluna).value) if l_secoes else "",
            "aptos": _inteiro(ws.cell(l_aptos, coluna).value),
            "comparecimento": _inteiro(ws.cell(l_comp, coluna).value) if l_comp else None,
            "faltosos": _inteiro(ws.cell(l_faltosos, coluna).value) if l_faltosos else None,
        })
    locais = [local for local in locais if local["urnas"]]

    inicio = max(filter(None, [l_secoes, l_aptos, l_comp, l_faltosos])) + 1
    cargos, cargo = [], None
    for linha in range(inicio, ws.max_row + 1):
        nome = _texto(ws.cell(linha, 2).value)
        if not nome:
            continue
        votos = [_inteiro(ws.cell(linha, c).value) for c in colunas]
        chave = nome.upper()
        eh_cargo = chave in CARGOS_CONHECIDOS or (
            all(v is None for v in votos) and chave.startswith(PREFIXOS_CARGO))
        if eh_cargo or cargo is None:
            cargo = {"nome": CARGOS_CONHECIDOS.get(chave, nome.title()), "candidatos": []}
            cargos.append(cargo)
            if eh_cargo:
                continue
        candidato, numero = separar_numero(nome)
        cargo["candidatos"].append({
            "nome": candidato, "numero": numero,
            "referencia": _inteiro(ws.cell(linha, 1).value), "votos": votos,
        })

    return {"titulo": titulo, "slug": slug, "ano": ano, "publicada": True,
            "observacao": "", "locais": locais, "cargos": cargos}
