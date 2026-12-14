# Apuração de votos

Tabela de candidatos (formato da planilha "APURAÇÃO 2022") editável no Django admin e
exibida no site em tempo real.

```
Django admin (planilha) ─► banco ─► /api/apuracao/<slug>/ ─► React /apuracao (atualiza a cada 5 s)
```

## Instalação (uma vez)

Dentro de `backend/`, com o `venv` ativado:

```bash
python manage.py migrate
python manage.py importar_apuracao         # carrega a planilha 2022 que vem no projeto
```

Opções do `importar_apuracao`:

| Opção | O que faz |
|---|---|
| `--vazia` | mesma estrutura (locais, urnas, candidatos), votos em branco para preencher |
| `--substituir` | apaga a apuração com o mesmo endereço e importa de novo |
| `--oculta` | importa sem publicar no site |
| `--xlsx ARQUIVO.xlsx` | lê outra planilha no mesmo formato (precisa de `pip install openpyxl`) |
| `--json ARQUIVO.json` | lê um JSON no formato de `dados/apuracao_2022.json` (ex.: `dados/apuracao_2026.json`) |
| `--titulo`, `--ano`, `--slug` | sobrescrevem título, ano e endereço (ex.: para criar a de 2026) |

Exemplo para uma eleição nova com a mesma estrutura e votos zerados:

```bash
python manage.py importar_apuracao --vazia --titulo "Apuração 2026" --ano 2026 --slug apuracao-2026
```

A planilha de 2026 (`PLANILHA_APURACAO_2026_ATUALIZADA_SECAO_140.xlsx`, 26 seções, com partido)
está em `dados/apuracao_2026.json` e foi carregada assim:

```bash
python manage.py importar_apuracao --json apps/apuracao/dados/apuracao_2026.json \
    --slug planilha-apuracao --titulo "planilha apuração 2026" --substituir
```

## Preencher no Django admin

`/django-admin/` → **Apuracoes** → abra a apuração → **Abrir planilha**
(ou direto em `/django-admin/apuracao/apuracao/<id>/planilha/`).

- Clique numa célula e digite. Ela é **salva sozinha** ao sair (Tab, clique) ou com **Enter**,
  que desce para a linha de baixo. Setas ↑ ↓ navegam; **Esc** desfaz a edição.
- **Vazio** = seção ainda não apurada; **0** = zero votos.
- Amarelo = salvando; verde = salvo; vermelho = erro (passe o mouse para ver o motivo).
- Várias pessoas podem preencher ao mesmo tempo: o que uma digita aparece para as outras em
  poucos segundos (azul claro).
- Também são editáveis na tabela: seções, aptos, comparecimento, faltosos, nomes e números
  de candidatos, nomes de locais (no cabeçalho) e de cargos (duplo clique na aba).
- **+ Candidato** adiciona no cargo aberto; **+** no cabeçalho de um local adiciona uma urna;
  **×** remove um candidato. Ordem e exclusão de locais, urnas e cargos ficam nas telas
  "Locais e urnas" e "Cargos e candidatos" (links no topo da planilha).
- Comparecimento vazio aparece como *aptos − faltosos* (em cinza na planilha).
- Quem tem só permissão de **visualizar** apuração vê a planilha sem poder editar.

## No site

Menu **Apuração** (`/apuracao` mostra a mais recente; `/apuracao/<slug>` uma específica).
Abas por cargo, resumo (aptos, comparecimento, abstenção, seções com votos), visão
**Ranking** (barras e %) ou **Por seção** (como a planilha) e busca. A página confere a versão
a cada 5 segundos — só baixa a tabela quando algo mudou — e destaca os números alterados.
Desmarque **Visível no site** na apuração para escondê-la do público.

## API (somente leitura, pública)

- `GET /api/apuracao/` — apurações publicadas.
- `GET /api/apuracao/<slug>/` — tabela completa (`votos` de cada candidato segue a ordem de `urnas`).
- `GET /api/apuracao/<slug>/?versao=N` — devolve só `{"alterado": false}` se nada mudou.

## Arquivos

Tudo novo, em `backend/apps/apuracao/` e `frontend/src/{pages/Apuracao.jsx,services/apuracao.js,styles/apuracao.css}`.
No código existente foram só **adicionadas** 6 linhas de registro: o app em `INSTALLED_APPS`
(`config/settings.py`), a rota da API (`config/urls.py`), a rota da página (`routes/Rotas.jsx`)
e o link no menu (`components/Cabecalho.jsx`).

## Testes

```bash
python manage.py test apps.apuracao   # importação, API, tempo real, permissões, validação
npm test                              # página (ranking, tabela, atualização automática, busca)
```
