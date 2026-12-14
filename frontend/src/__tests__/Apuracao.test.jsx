import { act, fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import Apuracao, { diferencas } from '../pages/Apuracao'
import { apuracao as servico } from '../services/apuracao'

vi.mock('../services/apuracao', () => ({
  apuracao: { listar: vi.fn(), detalhe: vi.fn() },
}))

function tabela({ versao = 1, votosLula = [10, null] } = {}) {
  const total = votosLula.reduce((s, v) => s + (v || 0), 0)
  return {
    alterado: true, slug: 'apuracao-2022', titulo: 'Apuração 2022', ano: 2022, observacao: '',
    publicada: true, versao, atualizado_em: '2026-10-02T20:00:00Z',
    locais: [{ id: 1, nome: 'CEMEI', urnas: [{ id: 11 }, { id: 12 }] }],
    urnas: [
      { id: 11, local_id: 1, secoes: '41', aptos: 192, comparecimento: 171, comparecimento_informado: false, faltosos: 21 },
      { id: 12, local_id: 1, secoes: '43/42', aptos: 325, comparecimento: 271, comparecimento_informado: false, faltosos: 54 },
    ],
    cargos: [{
      id: 5, nome: 'Presidente', total: total + 4, total_por_urna: [14, null],
      candidatos: [
        { id: 1, nome: 'LULA', numero: '', votos: votosLula, total, percentual: 71.4 },
        { id: 2, nome: 'BOLSO', numero: '22', votos: [4, null], total: 4, percentual: 28.6 },
      ],
    }],
    totais: { aptos: 517, comparecimento: 442, faltosos: 75, urnas: 2 },
  }
}

function abrir() {
  return render(
    <MemoryRouter initialEntries={['/apuracao']}>
      <Routes><Route path="/apuracao" element={<Apuracao />} /></Routes>
    </MemoryRouter>
  )
}

describe('página de apuração', () => {
  beforeEach(() => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    servico.listar.mockResolvedValue([{ slug: 'apuracao-2022', titulo: 'Apuração 2022' }])
  })
  afterEach(() => {
    vi.useRealTimers()
    vi.clearAllMocks()
  })

  it('mostra ranking, resumo e a tabela por seção', async () => {
    servico.detalhe.mockResolvedValue(tabela())
    abrir()
    expect(await screen.findByRole('heading', { name: 'Apuração 2022' })).toBeInTheDocument()
    expect(screen.getByText('1 de 2')).toBeInTheDocument() // seções com votos
    const ranking = screen.getAllByRole('listitem')
    expect(within(ranking[0]).getByText('LULA')).toBeInTheDocument()
    expect(within(ranking[0]).getByText('71,4%')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Por seção' }))
    expect(screen.getByRole('columnheader', { name: '43/42' })).toBeInTheDocument()
    expect(screen.getAllByText('—').length).toBeGreaterThan(0) // seção ainda não apurada
  })

  it('atualiza sozinha quando a versão muda (tempo real)', async () => {
    servico.detalhe.mockResolvedValueOnce(tabela())
    abrir()
    await screen.findByText('LULA')
    servico.detalhe.mockResolvedValueOnce(tabela({ versao: 2, votosLula: [10, 90] }))
    await act(async () => { vi.advanceTimersByTime(5100) })
    expect(servico.detalhe).toHaveBeenLastCalledWith('apuracao-2022', 1)
    expect(await screen.findByText('100')).toBeInTheDocument()
  })

  it('não refaz a tela quando nada mudou', async () => {
    servico.detalhe.mockResolvedValueOnce(tabela())
    abrir()
    await screen.findByText('LULA')
    servico.detalhe.mockResolvedValue({ alterado: false, versao: 1 })
    await act(async () => { vi.advanceTimersByTime(5100) })
    expect(screen.getByText('LULA')).toBeInTheDocument()
  })

  it('busca filtra candidatos', async () => {
    servico.detalhe.mockResolvedValue(tabela())
    abrir()
    await screen.findByText('LULA')
    fireEvent.change(screen.getByRole('searchbox', { name: 'Buscar candidato' }), { target: { value: 'bol' } })
    expect(screen.queryByText('LULA')).not.toBeInTheDocument()
    expect(screen.getByText('BOLSO')).toBeInTheDocument()
  })

  it('mostra estado vazio sem apurações publicadas', async () => {
    servico.listar.mockResolvedValue([])
    abrir()
    expect(await screen.findByText('Nenhuma apuração publicada')).toBeInTheDocument()
  })
})

describe('diferencas', () => {
  it('aponta só as células e totais que mudaram', () => {
    const mudou = diferencas(tabela(), tabela({ versao: 2, votosLula: [10, 7] }))
    expect([...mudou].sort()).toEqual(['1:12', 't:1'])
  })
})
