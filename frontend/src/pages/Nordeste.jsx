import GradeNoticias from '../components/GradeNoticias'
import Paginacao from '../components/Paginacao'
import useListaPaginada from '../hooks/useListaPaginada'
import useSeo from '../hooks/useSeo'
import { noticias as servico } from '../services/noticias'

const DESCRICAO = 'As últimas notícias dos nove estados da região, publicadas por veículos do Nordeste.'

export default function Nordeste() {
  useSeo({ titulo: 'Nordeste', descricao: DESCRICAO, caminho: '/nordeste' })
  const lista = useListaPaginada((pagina) => servico.listar({ regiao: 'nordeste', page: pagina }), [])

  return (
    <div className="container pagina">
      <header className="pagina__cabecalho" style={{ borderLeft: '4px solid var(--acento)', paddingLeft: 16 }}>
        <div>
          <h1 className="titulo-pagina">Nordeste</h1>
          <p className="pagina__descricao">{DESCRICAO}</p>
        </div>
      </header>
      <GradeNoticias
        noticias={lista.itens}
        carregando={lista.carregando}
        erro={lista.erro}
        aoRecarregar={lista.recarregar}
        vazioTitulo="Ainda não há notícias da região"
      />
      <Paginacao
        pagina={lista.pagina}
        temMais={lista.temMais}
        carregando={lista.carregando}
        total={lista.total}
        aoCarregarMais={lista.carregarMais}
      />
    </div>
  )
}
