/* Planilha de apuracao no Django admin: edicao celula a celula com salvamento automatico
   e atualizacao em tempo real (consulta a versao a cada poucos segundos). Sem dependencias. */
(function () {
  'use strict'

  var raiz = document.getElementById('planilha-apuracao')
  if (!raiz) return

  var URLS = {
    dados: raiz.dataset.urlDados,
    salvar: raiz.dataset.urlSalvar,
    adicionar: raiz.dataset.urlAdicionar,
    remover: raiz.dataset.urlRemover,
  }
  var PODE_EDITAR = raiz.dataset.podeEditar === '1'
  var CSRF = raiz.dataset.csrf
  var INTERVALO_MS = 4000

  var caixa = document.getElementById('ap-tabela-caixa')
  var abas = document.getElementById('ap-abas')
  var busca = document.getElementById('ap-busca')
  var status = document.getElementById('ap-status')
  var botaoNovo = document.getElementById('ap-novo-candidato')

  var dados = null
  var versao = null
  var cargoAtivoId = null
  var pendentes = {}          // chave -> true enquanto a celula esta sendo editada/salva
  var salvando = 0
  var geracao = 0             // muda a cada gravacao: descarta consultas iniciadas antes dela
  var ultimoErro = ''

  // ---------------------------------------------------------------- utilitarios
  function esc(texto) {
    return String(texto == null ? '' : texto)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
  }
  function numero(valor) {
    return valor == null ? '' : Number(valor).toLocaleString('pt-BR')
  }
  function soma(lista) {
    var total = null
    lista.forEach(function (v) { if (v != null) total = (total || 0) + v })
    return total
  }
  function hora() {
    return new Date().toLocaleTimeString('pt-BR')
  }
  function mostrarStatus(texto, tipo) {
    status.textContent = texto
    status.className = 'ap-status' + (tipo ? ' ' + tipo : '')
  }
  function atualizarStatus() {
    if (ultimoErro) return mostrarStatus(ultimoErro, 'erro')
    if (salvando) return mostrarStatus('Salvando ' + salvando + '…')
    mostrarStatus('Tudo salvo · sincronizado às ' + hora(), 'ok')
  }

  function pedir(url, corpo) {
    var opcoes = { credentials: 'same-origin', headers: { 'X-Requested-With': 'fetch' } }
    if (corpo !== undefined) {
      opcoes.method = 'POST'
      opcoes.headers['Content-Type'] = 'application/json'
      opcoes.headers['X-CSRFToken'] = CSRF
      opcoes.body = JSON.stringify(corpo)
    }
    return fetch(url, opcoes).then(function (resposta) {
      return resposta.json().catch(function () { return {} }).then(function (json) {
        if (!resposta.ok) {
          var erro = new Error(json.erro || ('Erro ' + resposta.status))
          erro.status = resposta.status
          throw erro
        }
        return json
      })
    })
  }

  function cargoAtivo() {
    if (!dados) return null
    var achado = dados.cargos.filter(function (c) { return c.id === cargoAtivoId })[0]
    return achado || dados.cargos[0] || null
  }

  // valor atual (no estado em memoria) de cada celula, pela chave da celula
  function valorDe(chave) {
    var p = chave.split(':')
    if (p[0] === 'v') {
      var cargo = cargoAtivo()
      var cand = cargo && cargo.candidatos.filter(function (c) { return c.id === +p[1] })[0]
      var i = indiceUrna(+p[2])
      return cand && i >= 0 ? cand.votos[i] : null
    }
    if (p[0] === 'u') {
      var urna = dados.urnas[indiceUrna(+p[1])]
      if (!urna) return null
      if (p[2] === 'comparecimento') return urna.comparecimento_informado ? urna.comparecimento : null
      return urna[p[2]]
    }
    if (p[0] === 'c') {
      var c2 = cargoAtivo()
      var cand2 = c2 && c2.candidatos.filter(function (c) { return c.id === +p[1] })[0]
      return cand2 ? cand2[p[2]] : ''
    }
    if (p[0] === 'l') {
      var local = dados.locais.filter(function (l) { return l.id === +p[1] })[0]
      return local ? local.nome : ''
    }
    return null
  }
  function indiceUrna(id) {
    for (var i = 0; i < dados.urnas.length; i++) if (dados.urnas[i].id === id) return i
    return -1
  }
  function comparecimentoCalculado(urna) {
    if (urna.aptos == null || urna.faltosos == null) return null
    return Math.max(urna.aptos - urna.faltosos, 0)
  }

  // "assinatura" da estrutura: se mudar (alguem adicionou candidato/urna), redesenha tudo
  function assinatura(d) {
    return JSON.stringify([
      d.urnas.map(function (u) { return u.id }),
      d.cargos.map(function (c) { return [c.id, c.candidatos.map(function (x) { return x.id })] }),
    ])
  }
  function emEdicao() {
    var foco = document.activeElement
    return Object.keys(pendentes).length > 0 || (foco && foco.classList && foco.classList.contains('cel'))
  }

  // ---------------------------------------------------------------- desenho
  function desenharAbas() {
    abas.innerHTML = dados.cargos.map(function (cargo) {
      var ativa = cargoAtivo() && cargoAtivo().id === cargo.id
      return '<button type="button" role="tab" data-cargo="' + cargo.id + '" aria-selected="' + ativa + '"' +
        (PODE_EDITAR ? ' title="Clique duas vezes para renomear"' : '') + '>' +
        esc(cargo.nome) + ' <small>(' + cargo.candidatos.length + ')</small></button>'
    }).join('')
  }

  function celula(chave, valor, extras) {
    extras = extras || {}
    var classes = 'cel ' + (extras.classe || '')
    return '<input class="' + classes + '" data-k="' + esc(chave) + '"' +
      (extras.lin != null ? ' data-lin="' + extras.lin + '" data-col="' + extras.col + '"' : '') +
      ' value="' + esc(valor == null ? '' : valor) + '"' +
      (extras.placeholder != null ? ' placeholder="' + esc(extras.placeholder) + '"' : '') +
      (extras.texto ? '' : ' inputmode="numeric" autocomplete="off"') +
      (extras.rotulo ? ' aria-label="' + esc(extras.rotulo) + '"' : '') +
      (extras.titulo ? ' title="' + esc(extras.titulo) + '"' : '') +
      (PODE_EDITAR ? '' : ' readonly') + '>'
  }

  function desenhar() {
    var cargo = cargoAtivo()
    desenharAbas()
    if (!cargo) {
      caixa.innerHTML = '<p class="ap-vazio">Nenhum cargo cadastrado. Use "Cargos e candidatos" no topo.</p>'
      return
    }
    cargoAtivoId = cargo.id
    var urnas = dados.urnas
    var h = ['<table class="ap-tabela"><thead>']

    // linha 1: locais
    h.push('<tr><th class="fixa">Local</th>')
    dados.locais.forEach(function (local) {
      if (!local.urnas.length) return
      h.push('<th class="local local-inicio" colspan="' + local.urnas.length + '"><div class="ap-local-cab">' +
        celula('l:' + local.id, local.nome, { classe: 'texto local-nome', texto: true, rotulo: 'Nome do local', titulo: local.nome }) +
        (PODE_EDITAR ? '<button type="button" class="ap-mais" data-nova-urna="' + local.id +
          '" title="Adicionar urna/seção neste local">+</button>' : '') + '</div></th>')
    })
    h.push('<th class="total">Total</th></tr>')

    var linhasUrna = [
      ['secoes', 'Seções'], ['aptos', 'Aptos'], ['comparecimento', 'Comparecimento'], ['faltosos', 'Faltosos'],
    ]
    linhasUrna.forEach(function (linha, n) {
      var campo = linha[0]
      h.push('<tr><th class="fixa ap-rotulo">' + linha[1] + '</th>')
      urnas.forEach(function (urna, i) {
        var inicio = i === 0 || urnas[i - 1].local_id !== urna.local_id
        var valor = campo === 'comparecimento' ? (urna.comparecimento_informado ? urna.comparecimento : null) : urna[campo]
        h.push('<th' + (inicio ? ' class="local-inicio"' : '') + '>' + celula('u:' + urna.id + ':' + campo, valor, {
          classe: campo === 'secoes' ? 'secoes' : '', texto: campo === 'secoes', lin: n + 1, col: i,
          placeholder: campo === 'comparecimento' ? comparecimentoCalculado(urna) : null,
          rotulo: linha[1] + ' da seção ' + (urna.secoes || i + 1),
        }) + '</th>')
      })
      h.push('<th class="total" data-total-campo="' + campo + '"></th></tr>')
    })
    h.push('</thead><tbody>')

    cargo.candidatos.forEach(function (cand, k) {
      var lin = 5 + k
      h.push('<tr data-busca="' + esc((cand.nome + ' ' + cand.numero).toLowerCase()) + '"><td class="fixa"><div class="ap-candidato">' +
        celula('c:' + cand.id + ':nome', cand.nome, { classe: 'texto', texto: true, lin: lin, col: -2, rotulo: 'Nome' }) +
        celula('c:' + cand.id + ':numero', cand.numero, { classe: 'numero', texto: true, lin: lin, col: -1, placeholder: 'nº', rotulo: 'Número' }) +
        (PODE_EDITAR ? '<button type="button" class="ap-remover" data-remover="' + cand.id + '" title="Remover candidato">×</button>' : '') +
        '</div></td>')
      urnas.forEach(function (urna, i) {
        var inicio = i === 0 || urnas[i - 1].local_id !== urna.local_id
        h.push('<td' + (inicio ? ' class="local-inicio"' : '') + '>' + celula('v:' + cand.id + ':' + urna.id, cand.votos[i], {
          lin: lin, col: i, rotulo: cand.nome + ', seção ' + (urna.secoes || i + 1),
        }) + '</td>')
      })
      h.push('<td class="total" data-total-cand="' + cand.id + '"></td></tr>')
    })
    if (!cargo.candidatos.length) {
      h.push('<tr><td class="fixa" colspan="' + (urnas.length + 2) + '"><span class="ap-vazio">Nenhum candidato neste cargo.</span></td></tr>')
    }
    h.push('</tbody><tfoot><tr><td class="fixa">Total do cargo</td>')
    urnas.forEach(function (urna, i) {
      var inicio = i === 0 || urnas[i - 1].local_id !== urna.local_id
      h.push('<td data-total-urna="' + i + '"' + (inicio ? ' class="local-inicio"' : '') + '></td>')
    })
    h.push('<td class="total" data-total-geral="1"></td></tr></tfoot></table>')

    caixa.innerHTML = h.join('')
    desenharTotais()
    filtrar()
  }

  function desenharTotais() {
    var cargo = cargoAtivo()
    if (!cargo) return
    var porUrna = dados.urnas.map(function () { return null })
    var geral = 0
    cargo.candidatos.forEach(function (cand) {
      var total = soma(cand.votos)
      geral += total || 0
      cand.votos.forEach(function (v, i) { if (v != null) porUrna[i] = (porUrna[i] || 0) + v })
      var td = caixa.querySelector('[data-total-cand="' + cand.id + '"]')
      if (td) td.textContent = numero(total || 0)
    })
    porUrna.forEach(function (v, i) {
      var td = caixa.querySelector('[data-total-urna="' + i + '"]')
      if (td) td.textContent = numero(v)
    })
    var tdGeral = caixa.querySelector('[data-total-geral]')
    if (tdGeral) tdGeral.textContent = numero(geral)
    ;[['aptos', function (u) { return u.aptos }], ['comparecimento', function (u) { return u.comparecimento }],
      ['faltosos', function (u) { return u.faltosos }]].forEach(function (par) {
      var th = caixa.querySelector('[data-total-campo="' + par[0] + '"]')
      if (th) th.textContent = numero(soma(dados.urnas.map(par[1])))
    })
  }

  function filtrar() {
    var termo = (busca.value || '').trim().toLowerCase()
    caixa.querySelectorAll('tbody tr[data-busca]').forEach(function (tr) {
      tr.classList.toggle('ap-oculto', termo !== '' && tr.dataset.busca.indexOf(termo) === -1)
    })
  }

  // valores novos vindos do servidor, sem redesenhar (mantem o foco de quem esta digitando)
  function aplicarValores() {
    caixa.querySelectorAll('input.cel[data-k]').forEach(function (input) {
      var chave = input.dataset.k
      if (pendentes[chave] || input === document.activeElement) return
      var novo = valorDe(chave)
      var texto = novo == null ? '' : String(novo)
      if (input.value !== texto) {
        input.value = texto
        input.classList.remove('salvo', 'falhou')
        input.classList.add('remoto')
        setTimeout(function () { input.classList.remove('remoto') }, 1500)
      }
      if (chave.slice(-15) === ':comparecimento') {
        var urna = dados.urnas[indiceUrna(+chave.split(':')[1])]
        if (urna) input.placeholder = comparecimentoCalculado(urna) == null ? '' : comparecimentoCalculado(urna)
      }
    })
    desenharTotais()
    desenharAbas()
  }

  // ---------------------------------------------------------------- servidor
  function carregar(forcar) {
    var minhaGeracao = geracao
    var url = URLS.dados + (versao != null && !forcar ? '?versao=' + versao : '')
    return pedir(url).then(function (resposta) {
      if (minhaGeracao !== geracao) return        // houve gravacao no meio: proxima consulta
      if (!resposta.alterado) { atualizarStatus(); return }
      var estruturaMudou = !dados || forcar || assinatura(resposta) !== assinatura(dados)
      if (estruturaMudou && dados && emEdicao()) return  // aplica quando a pessoa sair da celula
      dados = resposta
      versao = resposta.versao
      if (estruturaMudou) desenhar()
      else aplicarValores()
      atualizarStatus()
    }).catch(function (erro) {
      mostrarStatus(erro.status === 403 || erro.status === 302
        ? 'Sessão expirada: recarregue a página e entre de novo.'
        : 'Sem conexão com o servidor; tentando de novo…', 'erro')
    })
  }

  function corpoDaCelula(chave, valor) {
    var p = chave.split(':')
    if (p[0] === 'v') return { tipo: 'voto', candidato: +p[1], urna: +p[2], valor: valor }
    if (p[0] === 'u') return { tipo: 'urna', id: +p[1], campo: p[2], valor: valor }
    if (p[0] === 'c') return { tipo: 'candidato', id: +p[1], campo: p[2], valor: valor }
    if (p[0] === 'l') return { tipo: 'local', id: +p[1], campo: 'nome', valor: valor }
    if (p[0] === 'g') return { tipo: 'cargo', id: +p[1], campo: 'nome', valor: valor }
    return null
  }

  function registrarNoEstado(chave, valor) {
    var p = chave.split(':')
    if (p[0] === 'v') {
      var i = indiceUrna(+p[2])
      dados.cargos.forEach(function (cargo) {
        cargo.candidatos.forEach(function (c) { if (c.id === +p[1] && i >= 0) c.votos[i] = valor })
      })
    } else if (p[0] === 'u') {
      var urna = dados.urnas[indiceUrna(+p[1])]
      if (!urna) return
      if (p[2] === 'comparecimento') {
        urna.comparecimento_informado = valor != null
        urna.comparecimento = valor != null ? valor : comparecimentoCalculado(urna)
      } else {
        urna[p[2]] = valor
        if (!urna.comparecimento_informado) urna.comparecimento = comparecimentoCalculado(urna)
      }
    } else if (p[0] === 'c') {
      dados.cargos.forEach(function (cargo) {
        cargo.candidatos.forEach(function (c) { if (c.id === +p[1]) c[p[2]] = valor })
      })
    } else if (p[0] === 'l') {
      dados.locais.forEach(function (l) { if (l.id === +p[1]) l.nome = valor })
    } else if (p[0] === 'g') {
      dados.cargos.forEach(function (c) { if (c.id === +p[1]) c.nome = valor })
    }
  }

  function salvar(input) {
    var chave = input.dataset.k
    var anterior = valorDe(chave)
    var texto = input.value.trim()
    if (String(anterior == null ? '' : anterior) === texto) {   // nada mudou
      delete pendentes[chave]
      input.classList.remove('falhou')
      return
    }
    pendentes[chave] = true
    salvando++
    input.classList.remove('salvo', 'falhou')
    input.classList.add('salvando')
    atualizarStatus()
    pedir(URLS.salvar, corpoDaCelula(chave, texto)).then(function (resposta) {
      geracao++
      delete pendentes[chave]
      registrarNoEstado(chave, resposta.valor)
      if (input !== document.activeElement) input.value = resposta.valor == null ? '' : resposta.valor
      input.classList.remove('salvando')
      input.classList.add('salvo')
      input.removeAttribute('title')
      setTimeout(function () { input.classList.remove('salvo') }, 1200)
      ultimoErro = ''
      desenharTotais()
      if (chave.charAt(0) === 'u') aplicarValores()
    }).catch(function (erro) {
      input.classList.remove('salvando')
      input.classList.add('falhou')
      input.title = erro.message
      ultimoErro = 'Não salvou: ' + erro.message
    }).then(function () {
      salvando--
      atualizarStatus()
    })
  }

  // ---------------------------------------------------------------- eventos
  caixa.addEventListener('input', function (evento) {
    var input = evento.target
    if (input.dataset && input.dataset.k) pendentes[input.dataset.k] = true
  })
  caixa.addEventListener('change', function (evento) {
    if (PODE_EDITAR && evento.target.dataset && evento.target.dataset.k) salvar(evento.target)
  })
  caixa.addEventListener('focusout', function (evento) {
    var input = evento.target
    // saiu sem alterar: libera para receber atualizacoes de outras pessoas
    if (input.dataset && input.dataset.k && !input.classList.contains('falhou') &&
        String(valorDe(input.dataset.k) == null ? '' : valorDe(input.dataset.k)) === input.value.trim()) {
      delete pendentes[input.dataset.k]
    }
  })
  caixa.addEventListener('keydown', function (evento) {
    var input = evento.target
    if (!input.dataset || !input.dataset.k) return
    if (evento.key === 'Escape') {
      var original = valorDe(input.dataset.k)
      input.value = original == null ? '' : original
      delete pendentes[input.dataset.k]
      input.classList.remove('falhou')
      input.blur()
      return
    }
    var passo = { Enter: 1, ArrowDown: 1, ArrowUp: -1 }[evento.key]
    if (!passo) return
    if (input.dataset.lin == null) { if (evento.key === 'Enter') input.blur(); return }
    evento.preventDefault()
    var lin = +input.dataset.lin
    var col = input.dataset.col
    for (var alvo = lin + passo; alvo >= 1 && alvo < 5000; alvo += passo) {
      var proximo = caixa.querySelector('input[data-lin="' + alvo + '"][data-col="' + col + '"]')
      if (!proximo) { if (evento.key === 'Enter') input.blur(); return }
      if (!proximo.closest('tr').classList.contains('ap-oculto')) {
        proximo.focus()
        proximo.select()
        return
      }
    }
  })
  caixa.addEventListener('focusin', function (evento) {
    if (evento.target.classList && evento.target.classList.contains('cel')) evento.target.select()
  })

  caixa.addEventListener('click', function (evento) {
    var remover = evento.target.closest('[data-remover]')
    if (remover) {
      var nome = remover.closest('tr').querySelector('input.texto').value
      if (!window.confirm('Remover "' + nome + '" e todos os votos dele? Isso não pode ser desfeito.')) return
      pedir(URLS.remover, { tipo: 'candidato', id: +remover.dataset.remover })
        .then(function () { return carregar(true) })
        .catch(function (erro) { window.alert(erro.message) })
      return
    }
    var novaUrna = evento.target.closest('[data-nova-urna]')
    if (novaUrna) {
      var secoes = window.prompt('Seções da nova urna (ex.: 52 ou 53/244):', '')
      if (secoes === null) return
      pedir(URLS.adicionar, { tipo: 'urna', local: +novaUrna.dataset.novaUrna, secoes: secoes })
        .then(function () { return carregar(true) })
        .catch(function (erro) { window.alert(erro.message) })
    }
  })

  abas.addEventListener('click', function (evento) {
    var botao = evento.target.closest('[data-cargo]')
    if (!botao) return
    cargoAtivoId = +botao.dataset.cargo
    desenhar()
  })
  abas.addEventListener('dblclick', function (evento) {
    var botao = evento.target.closest('[data-cargo]')
    if (!botao || !PODE_EDITAR) return
    var cargo = dados.cargos.filter(function (c) { return c.id === +botao.dataset.cargo })[0]
    var nome = window.prompt('Novo nome do cargo:', cargo.nome)
    if (!nome || nome === cargo.nome) return
    pedir(URLS.salvar, { tipo: 'cargo', id: cargo.id, campo: 'nome', valor: nome })
      .then(function () { geracao++; cargo.nome = nome; desenharAbas() })
      .catch(function (erro) { window.alert(erro.message) })
  })

  busca.addEventListener('input', filtrar)

  if (botaoNovo) {
    botaoNovo.addEventListener('click', function () {
      var cargo = cargoAtivo()
      if (!cargo) return
      var nome = window.prompt('Nome do novo candidato (' + cargo.nome + '):', '')
      if (!nome) return
      var numeroCand = window.prompt('Número (opcional):', '') || ''
      pedir(URLS.adicionar, { tipo: 'candidato', cargo: cargo.id, nome: nome, numero: numeroCand })
        .then(function () { return carregar(true) })
        .then(function () { caixa.scrollTop = caixa.scrollHeight })
        .catch(function (erro) { window.alert(erro.message) })
    })
  }

  window.addEventListener('beforeunload', function (evento) {
    if (salvando > 0) { evento.preventDefault(); evento.returnValue = '' }
  })
  document.addEventListener('visibilitychange', function () {
    if (!document.hidden) carregar(false)
  })

  carregar(true)
  setInterval(function () { if (!document.hidden) carregar(false) }, INTERVALO_MS)
})()
