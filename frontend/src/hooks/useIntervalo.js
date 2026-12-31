import { useEffect, useRef } from 'react'

/** Repete uma chamada em intervalo fixo, parando enquanto a aba está escondida
 *  (senão uma aba esquecida aberta mantém o banco ligado o dia todo). */
export default function useIntervalo(funcao, intervalo) {
  const salvo = useRef(funcao)

  useEffect(() => { salvo.current = funcao }, [funcao])

  useEffect(() => {
    if (!intervalo) return undefined
    const id = setInterval(() => { if (!document.hidden) salvo.current() }, intervalo)
    return () => clearInterval(id)
  }, [intervalo])
}
