import { arquitetura, podeAlternarArquitetura } from './arquitetura'

export default function SeletorArquitetura() {
  if (!podeAlternarArquitetura) return null

  return (
    <label className="seletor-arquitetura">
      Arquitetura
      <select value={arquitetura} onChange={(event) => {
        window.location.assign(`/login?arquitetura=${event.target.value}`)
      }}>
        <option value="mvc">MVC</option>
        <option value="clean">Clean Architecture</option>
      </select>
    </label>
  )
}
