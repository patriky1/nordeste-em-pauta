"""Catalogo de fontes brasileiras confiaveis (RSS), usado por `manage.py coleta_fontes`.

Criterios: veiculos jornalisticos ou agencias publicas reconhecidas, com feed RSS oficial
e publico (sem scraping, sem paywall). Enderecos conferidos em 10/2026.

Direitos: por padrao so o RESUMO e importado, com credito e link para a materia original.
As agencias publicas (Agencia Brasil, Agencia Camara) autorizam a reproducao com credito;
se quiser o texto integral delas, marque "importar conteudo completo" no /django-admin/
depois de conferir os termos atuais. Para os veiculos comerciais (g1, Folha, BBC, CNN,
Estadao, O Globo etc.), mantenha apenas o resumo.

Testados e deixados de fora (12/2026): R7, El Pais Brasil, Estado de Minas, GZH, O Tempo,
Terra e Ipea (404/vazio), STF e TSE (403), Correio Braziliense e Agencia Gov (feed parado).

Campos: nome, url_feed, url_site, slug da categoria padrao do site.
"""

FONTES_BRASILEIRAS = [
    # agencias publicas
    ("Agência Brasil — Últimas notícias",
     "https://agenciabrasil.ebc.com.br/rss/ultimasnoticias/feed.xml",
     "https://agenciabrasil.ebc.com.br", "brasil"),
    ("Agência Brasil — Economia",
     "https://agenciabrasil.ebc.com.br/rss/economia/feed.xml",
     "https://agenciabrasil.ebc.com.br", "economia"),
    ("Agência Câmara de Notícias",
     "https://www.camara.leg.br/noticias/rss/ultimas-noticias",
     "https://www.camara.leg.br/noticias", "politica"),
    # veiculos nacionais
    ("g1 — Últimas notícias", "https://g1.globo.com/rss/g1/",
     "https://g1.globo.com", "brasil"),
    ("g1 — Política", "https://g1.globo.com/rss/g1/politica",
     "https://g1.globo.com/politica/", "politica"),
    ("g1 — Economia", "https://g1.globo.com/rss/g1/economia",
     "https://g1.globo.com/economia/", "economia"),
    ("g1 — Mundo", "https://g1.globo.com/rss/g1/mundo",
     "https://g1.globo.com/mundo/", "mundo"),
    ("g1 — Ciência e Saúde", "https://g1.globo.com/rss/g1/ciencia-e-saude",
     "https://g1.globo.com/ciencia-e-saude/", "ciencia"),
    ("g1 — Educação", "https://g1.globo.com/rss/g1/educacao",
     "https://g1.globo.com/educacao/", "educacao"),
    ("Folha de S.Paulo — Em cima da hora",
     "https://feeds.folha.uol.com.br/emcimadahora/rss091.xml",
     "https://www.folha.uol.com.br", "brasil"),
    ("BBC News Brasil", "https://feeds.bbci.co.uk/portuguese/rss.xml",
     "https://www.bbc.com/portuguese", "mundo"),

    # ---- ampliacao (feeds conferidos em 12/2026: respondem, tem itens recentes) ----
    # agencias publicas e instituicoes
    ("Agência Brasil — Política", "https://agenciabrasil.ebc.com.br/rss/politica/feed.xml",
     "https://agenciabrasil.ebc.com.br/politica", "politica"),
    ("Agência Brasil — Internacional",
     "https://agenciabrasil.ebc.com.br/rss/internacional/feed.xml",
     "https://agenciabrasil.ebc.com.br/internacional", "mundo"),
    ("Agência Brasil — Saúde", "https://agenciabrasil.ebc.com.br/rss/saude/feed.xml",
     "https://agenciabrasil.ebc.com.br/saude", "saude"),
    ("Agência Brasil — Educação", "https://agenciabrasil.ebc.com.br/rss/educacao/feed.xml",
     "https://agenciabrasil.ebc.com.br/educacao", "educacao"),
    ("Agência Brasil — Esportes", "https://agenciabrasil.ebc.com.br/rss/esportes/feed.xml",
     "https://agenciabrasil.ebc.com.br/esportes", "esportes"),
    ("Agência Brasil — Geral", "https://agenciabrasil.ebc.com.br/rss/geral/feed.xml",
     "https://agenciabrasil.ebc.com.br/geral", "cidades"),
    ("Agência Senado", "https://www12.senado.leg.br/noticias/rss",
     "https://www12.senado.leg.br/noticias", "politica"),
    ("Jornal da USP", "https://jornal.usp.br/feed/", "https://jornal.usp.br", "ciencia"),
    ("Revista Pesquisa FAPESP", "https://revistapesquisa.fapesp.br/feed/",
     "https://revistapesquisa.fapesp.br", "ciencia"),
    # g1 / ge
    ("g1 — Tecnologia", "https://g1.globo.com/rss/g1/tecnologia/",
     "https://g1.globo.com/tecnologia/", "tecnologia"),
    ("g1 — Pop & Arte", "https://g1.globo.com/rss/g1/pop-arte/",
     "https://g1.globo.com/pop-arte/", "entretenimento"),
    ("g1 — São Paulo", "https://g1.globo.com/rss/g1/sp/sao-paulo/",
     "https://g1.globo.com/sp/sao-paulo/", "cidades"),
    ("g1 — Rio de Janeiro", "https://g1.globo.com/rss/g1/rj/rio-de-janeiro/",
     "https://g1.globo.com/rj/rio-de-janeiro/", "cidades"),
    ("ge — Esportes", "https://ge.globo.com/rss/ge/", "https://ge.globo.com", "esportes"),
    # Folha de S.Paulo (editorias)
    ("Folha — Poder", "https://feeds.folha.uol.com.br/poder/rss091.xml",
     "https://www1.folha.uol.com.br/poder/", "politica"),
    ("Folha — Mercado", "https://feeds.folha.uol.com.br/mercado/rss091.xml",
     "https://www1.folha.uol.com.br/mercado/", "economia"),
    ("Folha — Mundo", "https://feeds.folha.uol.com.br/mundo/rss091.xml",
     "https://www1.folha.uol.com.br/mundo/", "mundo"),
    ("Folha — Esporte", "https://feeds.folha.uol.com.br/esporte/rss091.xml",
     "https://www1.folha.uol.com.br/esporte/", "esportes"),
    ("Folha — Equilíbrio e Saúde", "https://feeds.folha.uol.com.br/equilibrioesaude/rss091.xml",
     "https://www1.folha.uol.com.br/equilibrioesaude/", "saude"),
    ("Folha — Ciência", "https://feeds.folha.uol.com.br/ciencia/rss091.xml",
     "https://www1.folha.uol.com.br/ciencia/", "ciencia"),
    ("Folha — Ilustrada", "https://feeds.folha.uol.com.br/ilustrada/rss091.xml",
     "https://www1.folha.uol.com.br/ilustrada/", "cultura"),
    ("Folha — Cotidiano", "https://feeds.folha.uol.com.br/cotidiano/rss091.xml",
     "https://www1.folha.uol.com.br/cotidiano/", "cidades"),
    ("Folha — Tec", "https://feeds.folha.uol.com.br/tec/rss091.xml",
     "https://www1.folha.uol.com.br/tec/", "tecnologia"),
    ("Folha — Educação", "https://feeds.folha.uol.com.br/educacao/rss091.xml",
     "https://www1.folha.uol.com.br/educacao/", "educacao"),
    # veiculos nacionais
    ("O Globo", "https://oglobo.globo.com/rss/oglobo", "https://oglobo.globo.com", "brasil"),
    ("Estadão — Política",
     "https://www.estadao.com.br/arc/outboundfeeds/feeds/rss/sections/politica/",
     "https://www.estadao.com.br/politica/", "politica"),
    ("CNN Brasil", "https://www.cnnbrasil.com.br/feed/", "https://www.cnnbrasil.com.br",
     "brasil"),
    ("Poder360", "https://www.poder360.com.br/feed/", "https://www.poder360.com.br",
     "politica"),
    ("Metrópoles", "https://www.metropoles.com/feed", "https://www.metropoles.com", "brasil"),
    ("Veja", "https://veja.abril.com.br/feed/", "https://veja.abril.com.br", "brasil"),
    ("CartaCapital", "https://www.cartacapital.com.br/feed/",
     "https://www.cartacapital.com.br", "politica"),
    ("Nexo Jornal", "https://www.nexojornal.com.br/rss.xml",
     "https://www.nexojornal.com.br", "brasil"),
    ("Agência Pública", "https://apublica.org/feed/", "https://apublica.org", "brasil"),
    ("Intercept Brasil", "https://www.intercept.com.br/feed/",
     "https://www.intercept.com.br", "politica"),
    ("revista piauí", "https://piaui.folha.uol.com.br/feed/",
     "https://piaui.folha.uol.com.br", "cultura"),
    # economia
    ("InfoMoney", "https://www.infomoney.com.br/feed/", "https://www.infomoney.com.br",
     "economia"),
    ("Exame", "https://exame.com/feed/", "https://exame.com", "economia"),
    ("IstoÉ Dinheiro", "https://www.istoedinheiro.com.br/feed/",
     "https://www.istoedinheiro.com.br", "economia"),
    # tecnologia
    ("Canaltech", "https://www.canaltech.com.br/rss/", "https://canaltech.com.br",
     "tecnologia"),
    ("Tecmundo", "https://rss.tecmundo.com.br/feed", "https://www.tecmundo.com.br",
     "tecnologia"),
    ("Olhar Digital", "https://olhardigital.com.br/feed/", "https://olhardigital.com.br",
     "tecnologia"),
    # internacionais em portugues
    ("DW Brasil", "https://rss.dw.com/xml/rss-br-all", "https://www.dw.com/pt-br", "mundo"),
    ("RFI Brasil", "https://www.rfi.fr/br/rss", "https://www.rfi.fr/br/", "mundo"),

    # as do Nordeste ficam na lista abaixo e entram no catalogo no fim do arquivo
]

# Alimentam tambem a aba "Nordeste" do site (GET /api/news/?regiao=nordeste)
FONTES_NORDESTE = [
    # ---- Nordeste (feeds conferidos em 28/12/2026: respondem, tem noticias do dia) ----
    # g1 nos nove estados
    ("g1 — Paraíba", "https://g1.globo.com/rss/g1/pb/paraiba/",
     "https://g1.globo.com/pb/paraiba/", "cidades"),
    ("g1 — Pernambuco", "https://g1.globo.com/rss/g1/pe/pernambuco/",
     "https://g1.globo.com/pe/pernambuco/", "cidades"),
    ("g1 — Caruaru e Região", "https://g1.globo.com/rss/g1/pe/caruaru-regiao/",
     "https://g1.globo.com/pe/caruaru-regiao/", "cidades"),
    ("g1 — Petrolina e Região", "https://g1.globo.com/rss/g1/pe/petrolina-regiao/",
     "https://g1.globo.com/pe/petrolina-regiao/", "cidades"),
    ("g1 — Bahia", "https://g1.globo.com/rss/g1/ba/bahia/",
     "https://g1.globo.com/ba/bahia/", "cidades"),
    ("g1 — Ceará", "https://g1.globo.com/rss/g1/ce/ceara/",
     "https://g1.globo.com/ce/ceara/", "cidades"),
    ("g1 — Rio Grande do Norte", "https://g1.globo.com/rss/g1/rn/rio-grande-do-norte/",
     "https://g1.globo.com/rn/rio-grande-do-norte/", "cidades"),
    ("g1 — Alagoas", "https://g1.globo.com/rss/g1/al/alagoas/",
     "https://g1.globo.com/al/alagoas/", "cidades"),
    ("g1 — Sergipe", "https://g1.globo.com/rss/g1/se/sergipe/",
     "https://g1.globo.com/se/sergipe/", "cidades"),
    ("g1 — Piauí", "https://g1.globo.com/rss/g1/pi/piaui/",
     "https://g1.globo.com/pi/piaui/", "cidades"),
    ("g1 — Maranhão", "https://g1.globo.com/rss/g1/ma/maranhao/",
     "https://g1.globo.com/ma/maranhao/", "cidades"),
    # Paraiba
    ("Jornal da Paraíba", "https://jornaldaparaiba.com.br/feed",
     "https://jornaldaparaiba.com.br", "cidades"),
    ("Portal Correio (PB)", "https://portalcorreio.com.br/feed/",
     "https://portalcorreio.com.br", "cidades"),
    ("MaisPB", "https://www.maispb.com.br/feed", "https://www.maispb.com.br", "cidades"),
    ("Paraíba Já", "https://paraibaja.com.br/feed/", "https://paraibaja.com.br", "cidades"),
    ("Diário do Sertão (PB)", "https://www.diariodosertao.com.br/feed",
     "https://www.diariodosertao.com.br", "cidades"),
    # Pernambuco
    ("Marco Zero Conteúdo (PE)", "https://marcozero.org/feed/", "https://marcozero.org",
     "cidades"),
    ("Blog do Magno (PE)", "https://blogdomagno.com.br/feed/", "https://blogdomagno.com.br",
     "politica"),
    # Bahia
    ("Bahia Notícias", "https://www.bahianoticias.com.br/principal/rss.xml",
     "https://www.bahianoticias.com.br", "cidades"),
    ("Metro1 (BA)", "https://www.metro1.com.br/rss", "https://www.metro1.com.br", "cidades"),
    # Ceara
    ("Diário do Nordeste (CE)",
     "https://diariodonordeste.verdesmares.com.br/cmlink/feed-1.3009099",
     "https://diariodonordeste.verdesmares.com.br", "cidades"),
    ("Opinião CE", "https://www.opiniaoce.com.br/feed/", "https://www.opiniaoce.com.br",
     "cidades"),
    # Rio Grande do Norte
    ("Tribuna do Norte (RN)", "https://tribunadonorte.com.br/feed/",
     "https://tribunadonorte.com.br", "cidades"),
    ("Saiba Mais (RN)", "https://saibamais.jor.br/feed/", "https://saibamais.jor.br",
     "cidades"),
    ("Agora RN", "https://agorarn.com.br/feed/", "https://agorarn.com.br", "cidades"),
    # Alagoas, Sergipe, Maranhao e regional
    ("TNH1 (AL)", "https://www.tnh1.com.br/feed/completo", "https://www.tnh1.com.br",
     "cidades"),
    ("Infonet (SE)", "https://infonet.com.br/feed/", "https://infonet.com.br", "cidades"),
    ("O Imparcial (MA)", "https://oimparcial.com.br/feed/", "https://oimparcial.com.br",
     "cidades"),
    ("Jornal Pequeno (MA)", "https://jornalpequeno.com.br/feed/",
     "https://jornalpequeno.com.br", "cidades"),
    ("Agência Eco Nordeste", "https://agenciaeconordeste.com.br/feed/",
     "https://agenciaeconordeste.com.br", "brasil"),
]

FONTES_BRASILEIRAS += FONTES_NORDESTE
