import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'

import AbasFeed from '../components/AbasFeed'
import { EsqueletoLista } from '../components/Esqueleto'
import { EstadoErro, EstadoVazio } from '../components/Estado'
import useIntervalo from '../hooks/useIntervalo'
import useSeo from '../hooks/useSeo'
import { mensagemDeErro } from '../services/api'
import { apuracao as servico } from '../services/apuracao'
import { dataCurta, hora } from '../utils/formatar'
import '../styles/apuracao.css'

// a planilha é preenchida no Django admin; aqui só conferimos se a versão mudou
const INTERVALO_MS = 5000
const FORMATO = new Intl.NumberFormat('pt-BR')
const votos = (valor) => (valor == null ? '—' : FORMATO.format(valor))
const percentual = (valor) =>
  `${(valor || 0).toLocaleString('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 })}%`

const VISOES = [
  { chave: 'ranking', rotulo: 'Ranking' },
  { chave: 'secoes', rotulo: 'Por seção' },
]

/** Células que mudaram entre duas versões (para destacar por alguns segundos). */
export function diferencas(antigo, novo) {
  const mudou = new Set()
  if (!antigo || !novo) return mudou
  const urnasIguais = antigo.urnas.map((u) => u.id).join() === novo.urnas.map((u) => u.id).join()
  const anteriores = new Map()
  antigo.cargos.forEach((cargo) => cargo.candidatos.forEach((c) => anteriores.set(c.id, c)))
  novo.cargos.forEach((cargo) => cargo.candidatos.forEach((candidato) => {
    const antes = anteriores.get(candidato.id)
    if (!antes) return
    if (antes.total !== candidato.total) mudou.add(`t:${candidato.id}`)
    if (!urnasIguais) return
    candidato.votos.forEach((valor, i) => {
      if (valor !== antes.votos[i]) mudou.add(`${candidato.id}:${novo.urnas[i].id}`)
    })
  }))
  return mudou
}

function filtrar(candidatos, busca) {
  const termo = busca.trim().toLowerCase()
  if (!termo) return candidatos
  return candidatos.filter((c) => `${c.nome} ${c.numero} ${c.partido || ''}`.toLowerCase().includes(termo))
}

function Resumo({ dados, cargo }) {
  const { aptos, comparecimento, faltosos, urnas } = dados.totais
  const apuradas = dados.urnas.filter((_, i) => cargo.candidatos.some((c) => c.votos[i] != null)).length
  const itens = [
    { rotulo: 'Eleitores aptos', valor: votos(aptos) },
    {
      rotulo: 'Comparecimento',
      valor: votos(comparecimento),
      detalhe: aptos ? percentual((100 * (comparecimento || 0)) / aptos) : null,
    },
    {
      rotulo: 'Faltosos',
      valor: votos(faltosos),
      detalhe: aptos ? `${percentual((100 * (faltosos || 0)) / aptos)} de abstenção` : null,
    },
    {
      rotulo: 'Seções com votos',
      valor: `${apuradas} de ${urnas}`,
      detalhe: `${votos(cargo.total)} votos contabilizados`,
    },
  ]
  return (
    <dl className="apuracao__resumo">
      {itens.map((item) => (
        <div key={item.rotulo} className="apuracao__cartao">
          <dt>{item.rotulo}</dt>
          <dd>{item.valor}</dd>
          {item.detalhe ? <dd className="apuracao__detalhe">{item.detalhe}</dd> : null}
        </div>
      ))}
    </dl>
  )
}

function Ranking({ cargo, busca, mudou }) {
  const ordenados = useMemo(
    () => [...cargo.candidatos].sort((a, b) => b.total - a.total || a.nome.localeCompare(b.nome)),
    [cargo]
  )
  const posicoes = new Map(ordenados.map((c, i) => [c.id, i + 1]))
  const maior = ordenados[0]?.total || 0
  const lista = filtrar(ordenados, busca)
  if (!lista.length) return <EstadoVazio titulo="Nenhum candidato encontrado" icone="busca" />
  return (
    <ol className="apuracao__ranking">
      {lista.map((candidato) => {
        const posicao = posicoes.get(candidato.id)
        return (
          <li key={candidato.id} className={posicao === 1 && candidato.total > 0 ? 'lider' : undefined}>
            <span className="apuracao__posicao">{posicao}º</span>
            <div className="apuracao__candidato">
              <div className="apuracao__linha">
                <strong>{candidato.nome}</strong>
                {candidato.numero ? <span className="apuracao__numero">{candidato.numero}</span> : null}
                {candidato.partido ? <span className="apuracao__partido">{candidato.partido}</span> : null}
              </div>
              <div className="apuracao__barra" aria-hidden="true">
                <span style={{ width: `${maior ? (100 * candidato.total) / maior : 0}%` }} />
              </div>
            </div>
            <div className={`apuracao__votos${mudou.has(`t:${candidato.id}`) ? ' apuracao-mudou' : ''}`}>
              <strong>{votos(candidato.total)}</strong>
              <span>{percentual(candidato.percentual)}</span>
            </div>
          </li>
        )
      })}
    </ol>
  )
}

function TabelaSecoes({ dados, cargo, busca, mudou }) {
  const linhas = filtrar(cargo.candidatos, busca)
  const inicioDeLocal = (i) => i === 0 || dados.urnas[i - 1].local_id !== dados.urnas[i].local_id
  const classeInicio = (i) => (inicioDeLocal(i) ? 'inicio-local' : undefined)
  const locais = dados.locais.filter((local) => local.urnas.length)
  return (
    <div className="apuracao__tabela-caixa" tabIndex={0} aria-label="Tabela de votos por seção (role para os lados)">
      <table className="apuracao__tabela">
        <caption className="sr-only">{`${cargo.nome}: votos por seção`}</caption>
        <thead>
          <tr>
            <th scope="col" className="fixa">Local</th>
            {locais.map((local) => (
              <th key={local.id} scope="colgroup" colSpan={local.urnas.length} className="local inicio-local">
                {local.nome}
              </th>
            ))}
            <th scope="col" className="total" rowSpan={2}>Total</th>
          </tr>
          <tr>
            <th scope="col" className="fixa">Seção</th>
            {dados.urnas.map((urna, i) => (
              <th key={urna.id} scope="col" className={classeInicio(i)}>{urna.secoes || '—'}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {linhas.map((candidato) => (
            <tr key={candidato.id}>
              <th scope="row" className="fixa">
                {candidato.nome}
                {candidato.numero ? <span className="apuracao__numero">{candidato.numero}</span> : null}
                {candidato.partido ? <span className="apuracao__partido">{candidato.partido}</span> : null}
              </th>
              {candidato.votos.map((valor, i) => {
                const urna = dados.urnas[i]
                const classes = [classeInicio(i), mudou.has(`${candidato.id}:${urna.id}`) ? 'apuracao-mudou' : '',
                  valor == null ? 'vazio' : ''].filter(Boolean).join(' ')
                return <td key={urna.id} className={classes || undefined}>{votos(valor)}</td>
              })}
              <td className={`total${mudou.has(`t:${candidato.id}`) ? ' apuracao-mudou' : ''}`}>
                {votos(candidato.total)}
              </td>
            </tr>
          ))}
        </tbody>
        <tfoot>
          <tr>
            <th scope="row" className="fixa">Total</th>
            {cargo.total_por_urna.map((valor, i) => (
              <td key={dados.urnas[i].id} className={classeInicio(i)}>{votos(valor)}</td>
            ))}
            <td className="total">{votos(cargo.total)}</td>
          </tr>
          {[['aptos', 'Aptos'], ['comparecimento', 'Comparecimento'], ['faltosos', 'Faltosos']].map(([campo, rotulo]) => (
            <tr key={campo} className="apuracao__linha-urna">
              <th scope="row" className="fixa">{rotulo}</th>
              {dados.urnas.map((urna, i) => (
                <td
                  key={urna.id}
                  className={classeInicio(i)}
                  title={campo === 'comparecimento' && !urna.comparecimento_informado && urna.comparecimento != null
                    ? 'Calculado: aptos − faltosos' : undefined}
                >
                  {votos(urna[campo])}
                </td>
              ))}
              <td className="total">{votos(dados.totais[campo])}</td>
            </tr>
          ))}
        </tfoot>
      </table>
    </div>
  )
}

export default function Apuracao() {
  const { slug: slugDaUrl } = useParams()
  const navegar = useNavigate()
  const [lista, setLista] = useState(null)
  const [dados, setDados] = useState(null)
  const [erro, setErro] = useState(null)
  const [carregando, setCarregando] = useState(true)
  const [semConexao, setSemConexao] = useState(false)
  const [cargoId, setCargoId] = useState(null)
  const [visao, setVisao] = useState('ranking')
  const [busca, setBusca] = useState('')
  const [mudou, setMudou] = useState(() => new Set())
  const atual = useRef(null)

  const slug = slugDaUrl || lista?.[0]?.slug

  useSeo({ titulo: dados?.titulo || 'Apuração', caminho: slugDaUrl ? `/apuracao/${slugDaUrl}` : '/apuracao' })

  useEffect(() => {
    let vivo = true
    servico.listar()
      .then((resposta) => { if (vivo) setLista(resposta) })
      .catch((falha) => {
        if (!vivo) return
        setLista([])
        if (!slugDaUrl) { setErro(mensagemDeErro(falha)); setCarregando(false) }
      })
    return () => { vivo = false }
  }, [slugDaUrl])

  const carregar = useCallback(async (completo = false) => {
    if (!slug) return
    const anterior = atual.current
    const mesma = anterior && anterior.slug === slug
    try {
      const resposta = await servico.detalhe(slug, !completo && mesma ? anterior.versao : undefined)
      setSemConexao(false)
      if (!resposta.alterado) return
      if (mesma) setMudou(diferencas(anterior, resposta))
      atual.current = resposta
      setDados(resposta)
      setErro(null)
    } catch (falha) {
      if (atual.current) setSemConexao(true)
      else setErro(mensagemDeErro(falha))
    } finally {
      setCarregando(false)
    }
  }, [slug])

  useEffect(() => {
    if (!slug) return
    atual.current = null
    setDados(null)
    setCarregando(true)
    carregar(true)
  }, [slug, carregar])

  useEffect(() => {
    if (lista && !lista.length && !slugDaUrl) setCarregando(false)
  }, [lista, slugDaUrl])

  // tempo real: confere a versão a cada 5 s (pausa com a aba em segundo plano)
  useIntervalo(() => { if (!document.hidden) carregar() }, slug ? INTERVALO_MS : null)
  useEffect(() => {
    const aoVoltar = () => { if (!document.hidden) carregar() }
    document.addEventListener('visibilitychange', aoVoltar)
    return () => document.removeEventListener('visibilitychange', aoVoltar)
  }, [carregar])

  useEffect(() => {
    if (!mudou.size) return undefined
    const id = setTimeout(() => setMudou(new Set()), 2500)
    return () => clearTimeout(id)
  }, [mudou])

  const cargo = dados?.cargos.find((c) => c.id === cargoId) || dados?.cargos[0]

  let corpo
  if (carregando && !dados) {
    corpo = <EsqueletoLista quantidade={6} />
  } else if (erro && !dados) {
    corpo = <EstadoErro mensagem={erro} aoTentarNovamente={() => { setCarregando(true); carregar(true) }} />
  } else if (!dados) {
    corpo = (
      <EstadoVazio
        titulo="Nenhuma apuração publicada"
        descricao="Quando a redação publicar uma apuração no painel, ela aparece aqui."
        icone="leitura"
      />
    )
  } else if (!cargo) {
    corpo = <EstadoVazio titulo="Apuração ainda sem cargos" />
  } else {
    corpo = (
      <>
        <AbasFeed
          abas={dados.cargos.map((c) => ({ chave: c.id, rotulo: c.nome }))}
          ativa={cargo.id}
          aoTrocar={setCargoId}
        />
        <Resumo dados={dados} cargo={cargo} />
        <div className="apuracao__controles">
          <div className="apuracao__visoes" role="group" aria-label="Forma de exibição">
            {VISOES.map((v) => (
              <button
                key={v.chave}
                type="button"
                className="botao botao--pequeno"
                aria-pressed={visao === v.chave}
                onClick={() => setVisao(v.chave)}
              >
                {v.rotulo}
              </button>
            ))}
          </div>
          <input
            type="search"
            className="apuracao__busca"
            placeholder="Buscar candidato"
            aria-label="Buscar candidato"
            value={busca}
            onChange={(e) => setBusca(e.target.value)}
          />
        </div>
        {visao === 'ranking'
          ? <Ranking cargo={cargo} busca={busca} mudou={mudou} />
          : <TabelaSecoes dados={dados} cargo={cargo} busca={busca} mudou={mudou} />}
        <p className="apuracao__nota">
          Percentuais sobre os votos já contabilizados neste cargo. "—" indica seção ainda não apurada.
        </p>
      </>
    )
  }

  return (
    <div className="container pagina apuracao">
      <header className="pagina__cabecalho">
        <div>
          <h1 className="titulo-pagina">{dados?.titulo || 'Apuração'}</h1>
          {dados ? (
            <p className={`apuracao__status${semConexao ? ' sem-conexao' : ''}`} role="status" aria-live="polite">
              {semConexao ? (
                'Sem conexão no momento. Tentando de novo…'
              ) : (
                <>
                  <span className="ao-vivo-ponto" aria-hidden="true" />
                  Ao vivo · atualizado em {dataCurta(dados.atualizado_em)} às {hora(dados.atualizado_em)}
                </>
              )}
            </p>
          ) : null}
        </div>
        {lista && lista.length > 1 ? (
          <select
            className="apuracao__seletor"
            aria-label="Escolher apuração"
            value={slug || ''}
            onChange={(e) => navegar(`/apuracao/${e.target.value}`)}
          >
            {lista.map((item) => <option key={item.slug} value={item.slug}>{item.titulo}</option>)}
          </select>
        ) : null}
      </header>
      {dados?.observacao ? <p className="apuracao__observacao">{dados.observacao}</p> : null}
      {corpo}
    </div>
  )
}
