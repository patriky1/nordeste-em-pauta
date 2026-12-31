import { render } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'

import useIntervalo from '../hooks/useIntervalo'

function Teste({ funcao }) {
  useIntervalo(funcao, 1000)
  return null
}

afterEach(() => {
  vi.useRealTimers()
  vi.restoreAllMocks()
})

it('não chama enquanto a aba está escondida e volta quando ela aparece', () => {
  vi.useFakeTimers()
  const escondida = vi.spyOn(document, 'hidden', 'get').mockReturnValue(true)
  const funcao = vi.fn()
  render(<Teste funcao={funcao} />)
  vi.advanceTimersByTime(3000)
  expect(funcao).not.toHaveBeenCalled()
  escondida.mockReturnValue(false)
  vi.advanceTimersByTime(1000)
  expect(funcao).toHaveBeenCalledTimes(1)
})
