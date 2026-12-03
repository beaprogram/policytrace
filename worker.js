const runtime = new URL('./runtime/', self.location.href)
const initialized = (async () => {
  importScripts(new URL('pyodide.js', runtime).href)
  const python = await loadPyodide({indexURL: runtime.href})
  const source = await fetch(new URL('policy.py', self.location.href))
  if (!source.ok) throw new Error('Policy engine could not be downloaded.')
  python.FS.writeFile('/home/pyodide/policy.py', await source.text())
  python.runPython('from policy import BrowserLibrary\npolicy_library = BrowserLibrary()')
  return python.runPython('policy_library.handle')
})()

let queue = Promise.resolve()
self.addEventListener('message', event => {
  const {id, action, first, second} = event.data
  queue = queue.then(async () => {
    try {
      const handle = await initialized
      self.postMessage({id, result: JSON.parse(handle(action, first, second))})
    } catch {
      self.postMessage({id, result:{error:'The policy engine could not start. Reload the page to retry.'}})
    }
  })
})
