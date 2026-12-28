# Como colocar o Nordeste em Pauta online, de graça

| Parte | Onde fica | Configuração |
|---|---|---|
| Banco de dados | Neon (PostgreSQL) | `python manage.py publicar_banco` |
| API e painel (Django) | Render | `render.yaml` |
| Site (React) | Cloudflare Pages | variáveis no painel e `frontend/public/_headers` |
| Coleta a cada 40 min | GitHub Actions | `.github/workflows/coletar-noticias.yml` |

Siga na ordem. Você vai precisar de uma conta em cada serviço:
[GitHub](https://github.com), [Neon](https://neon.com), [Render](https://render.com) e
[Cloudflare](https://dash.cloudflare.com). No Render, entre com a conta do GitHub.

## 1. Banco de dados (Neon)

1. Crie um projeto na região **AWS US East (N. Virginia)**, a mesma do Render.
2. Clique em **Connect** e copie o endereço, que começa com `postgresql://`.
   Ele contém a senha do banco: não mande para ninguém nem cole em arquivos do projeto,
   a não ser no `backend/.env`, que não vai para o GitHub.
3. No fim do arquivo `backend/.env`, em uma linha nova, acrescente:

   ```
   DATABASE_URL_PUBLICACAO=postgresql://...
   ```

4. Feche as janelas do projeto, se estiver aberto, e copie suas notícias:

   ```powershell
   cd backend
   venv\Scripts\python.exe manage.py publicar_banco
   cd ..
   ```

No fim aparece a lista de administradores ativos: são essas contas, com a mesma senha de
hoje, que entram no painel online. As contas de demonstração (`admin`, `editor`, `leitor1`...)
vão **desativadas**, porque a senha delas está escrita no código. Os vídeos e a cobertura ao
vivo de demonstração ficam de fora. O banco do seu computador não é alterado.

Se a senha de algum administrador for fraca, troque antes de copiar:
`venv\Scripts\python.exe manage.py changepassword NOME`

## 2. Código (GitHub)

Na pasta do projeto:

```powershell
git init -b main
git add .
git commit -m "Nordeste em Pauta"
gh auth login -s workflow      # se já tiver login: gh auth refresh -s workflow
gh repo create nordeste-em-pauta --public --source . --push
```

A permissão `workflow` é necessária para enviar a tarefa de coleta (`.github/workflows`).

`--public` deixa o código visível para qualquer pessoa, e a coleta automática fica sem limite
de minutos. Com `--private`, a cota gratuita pode não comportar uma coleta a cada 40 min: mude
os horários (`cron`) em `.github/workflows/coletar-noticias.yml` para algo como a cada 2 horas.

O Git registra seu nome e e-mail em cada commit, e num repositório público eles ficam visíveis.
Para esconder o e-mail, use o endereço `noreply` que o GitHub mostra em **Settings > Emails**:
`git config user.email "SEU-ENDERECO@users.noreply.github.com"`, antes do `git commit`.

## 3. API e painel (Render)

1. **New > Blueprint** e escolha o repositório. O Render lê o `render.yaml` sozinho.
2. Preencha os dois valores pedidos:
   - `DATABASE_URL`: o endereço do Neon, o mesmo do passo 1
   - `SITE_URL`: `https://nordeste-em-pauta.pages.dev` (confirme no passo 4)
3. Espere o primeiro deploy e anote o endereço, algo como
   `https://nordeste-em-pauta-api.onrender.com`.

Para conferir, abra esse endereço com `/api/news/` no final: deve aparecer a lista de notícias.

## 4. Site (Cloudflare Pages)

1. Em **Workers & Pages > Create application**, vá até o fim da página e clique em
   **Get started** (ou **Continue to Pages**). Depois, **Import an existing Git repository**,
   escolha o repositório e clique em **Begin setup**. Confira que é **Pages**, e não Workers:
   o Cloudflare sugere Workers primeiro, mas este projeto está configurado para o Pages.
2. Preencha:

   | Campo | Valor |
   |---|---|
   | Project name | `nordeste-em-pauta` |
   | Production branch | `main` |
   | Build command | `npm run build` |
   | Build output directory | `dist` |
   | Root directory (em *advanced*) | `frontend` |
   | Variável `VITE_API_URL` | endereço do Render + `/api` |
   | Variável `VITE_SITE_URL` | `https://nordeste-em-pauta.pages.dev` |

   A versão do Node vem de `frontend/.node-version`; não precisa configurar.

3. Clique em **Save and Deploy**. Se o nome já estiver em uso, o Cloudflare dá outro endereço. Nesse caso, corrija
   `VITE_SITE_URL` no Cloudflare (e publique de novo) e `SITE_URL` no Render. Se o `SITE_URL`
   do Render for diferente do endereço real, o site abre, mas **sem notícias**.

## 5. Coleta automática (GitHub Actions)

No repositório, em **Settings > Secrets and variables > Actions**:

- aba **Secrets**: `DATABASE_URL` = o endereço do Neon
- aba **Variables**: `SITE_URL` = o endereço do site

Depois, em **Actions > Coletar notícias > Run workflow**, rode a primeira vez na mão. Daí em
diante ela roda sozinha, mesmo com o seu computador desligado. O GitHub pode atrasar alguns
minutos. Ele também **pausa a tarefa após 60 dias sem alterações** no repositório: é só
reativar na mesma tela.

## Atualizar o site depois

```powershell
git add .
git commit -m "o que mudou"
git push
```

O Render e o Cloudflare publicam sozinhos. O banco do seu computador e o online são separados:
notícias criadas em um não aparecem no outro.

## Limites do plano gratuito

- **Primeira visita lenta:** sem acessos por 15 min, o Render dorme e leva cerca de 1 min para
  acordar. Não use serviços que "cutucam" o site para evitar isso: o banco poderia ficar ligado
  o mês todo e passar das 100 horas de processamento gratuitas do Neon.
- **Imagens das notícias:** use o endereço (URL) da imagem. Arquivos enviados pelo painel não
  aparecem no site online, porque o Render gratuito não guarda arquivos.
- **Recuperação de senha:** o e-mail só é enviado depois de configurar um serviço de envio.
  Até lá, troque a senha pelo `/django-admin/`.
- **Banco:** até 1 GB. A cópia inicial ocupa uma parte bem pequena disso.

## Se algo der errado

| Sintoma | Causa provável |
|---|---|
| Site abre sem notícias | `SITE_URL` (Render) ou `VITE_API_URL` (Cloudflare) com endereço errado |
| Erro 400 na API | domínio próprio na API sem `ALLOWED_HOSTS` no Render |
| Build do Cloudflare para em "Configure VITE_API_URL" ou "Configure VITE_SITE_URL" | falta a variável, ou ela não começa com `https://` |
| Coleta falha em "Conferir configuração" | falta o secret `DATABASE_URL` ou a variable `SITE_URL` |
