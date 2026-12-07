const apis = {
  mvc: import.meta.env.VITE_API_MVC_URL?.replace(/\/$/, ''),
  clean: import.meta.env.VITE_API_CLEAN_URL?.replace(/\/$/, ''),
}

export const podeAlternarArquitetura = Boolean(apis.mvc && apis.clean)
const escolha = new URLSearchParams(window.location.search).get('arquitetura')
const preferencia = escolha ?? lerPreferencia()
export const arquitetura = preferencia === 'mvc' ? 'mvc' : 'clean'
export const baseApi = podeAlternarArquitetura ? apis[arquitetura] : '/api'

function lerPreferencia() {
  try {
    return sessionStorage.getItem('taskmgr.arquitetura')
  } catch {
    return null
  }
}

if (podeAlternarArquitetura) {
  try {
    sessionStorage.setItem('taskmgr.arquitetura', arquitetura)
  } catch {
    // A seleção também é passada pela URL ao trocar de arquitetura.
  }
}
