type Handler = (data: unknown) => void

export class Realtime {
  private ws: WebSocket | null = null
  private handlers = new Map<string, Set<Handler>>()
  private retry = 0
  private timer: number | undefined
  private closed = false
  onClose?: (ev: CloseEvent) => void

  constructor(private path: string) {}

  connect() {
    this.closed = false
    const proto = location.protocol === 'https:' ? 'wss' : 'ws'
    const ws = new WebSocket(`${proto}://${location.host}${this.path}`)
    this.ws = ws
    ws.onopen = () => {
      this.retry = 0
    }
    ws.onmessage = (ev) => {
      try {
        const msg = JSON.parse(ev.data as string) as { type: string; data?: unknown }
        const set = this.handlers.get(msg.type)
        set?.forEach((fn) => fn(msg.data))
        this.handlers.get('*')?.forEach((fn) => fn(msg))
      } catch {
        // ignore malformed frames
      }
    }
    ws.onclose = (ev) => {
      this.onClose?.(ev)
      if (this.closed) return
      this.retry += 1
      const delay = Math.min(8000, 500 * 2 ** this.retry)
      this.timer = window.setTimeout(() => this.connect(), delay)
    }
    ws.onerror = () => ws.close()
  }

  on(type: string, fn: Handler) {
    if (!this.handlers.has(type)) this.handlers.set(type, new Set())
    this.handlers.get(type)!.add(fn)
    return () => this.handlers.get(type)?.delete(fn)
  }

  send(payload: unknown) {
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(payload))
    }
  }

  close() {
    this.closed = true
    window.clearTimeout(this.timer)
    this.ws?.close()
  }
}
