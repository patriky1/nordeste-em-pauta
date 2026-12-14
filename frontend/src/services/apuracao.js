import api from './api'

/** Apuração de votos (somente leitura). Editada no Django admin, em tempo real. */
export const apuracao = {
  listar: () => api.get('/apuracao/').then((r) => r.data),
  /** Com `versao`, o servidor responde só { alterado: false } se nada mudou. */
  detalhe: (slug, versao) =>
    api
      .get(`/apuracao/${slug}/`, { params: versao != null ? { versao } : {} })
      .then((r) => r.data),
}

export default apuracao
