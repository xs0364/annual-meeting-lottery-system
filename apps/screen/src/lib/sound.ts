let ctx: AudioContext | null = null

function audio(): AudioContext | null {
  try {
    if (!ctx) ctx = new AudioContext()
    if (ctx.state === 'suspended') void ctx.resume()
    return ctx
  } catch {
    return null
  }
}

function tone(freq: number, dur: number, type: OscillatorType = 'sine', gain = 0.05, delay = 0) {
  const ac = audio()
  if (!ac) return
  const t0 = ac.currentTime + delay
  const osc = ac.createOscillator()
  const g = ac.createGain()
  osc.type = type
  osc.frequency.setValueAtTime(freq, t0)
  g.gain.setValueAtTime(0.0001, t0)
  g.gain.exponentialRampToValueAtTime(gain, t0 + 0.012)
  g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur)
  osc.connect(g).connect(ac.destination)
  osc.start(t0)
  osc.stop(t0 + dur + 0.02)
}

function noise(dur: number, gain = 0.08, filterFreq = 1800) {
  const ac = audio()
  if (!ac) return
  const length = Math.floor(ac.sampleRate * dur)
  const buffer = ac.createBuffer(1, length, ac.sampleRate)
  const data = buffer.getChannelData(0)
  for (let i = 0; i < length; i++) data[i] = (Math.random() * 2 - 1) * (1 - i / length)
  const src = ac.createBufferSource()
  src.buffer = buffer
  const filter = ac.createBiquadFilter()
  filter.type = 'bandpass'
  filter.frequency.value = filterFreq
  filter.Q.value = 0.7
  const g = ac.createGain()
  g.gain.value = gain
  src.connect(filter).connect(g).connect(ac.destination)
  src.start()
}

export const tick = () => tone(760, 0.08, 'square', 0.025)
export const thud = () => {
  tone(110, 0.16, 'sine', 0.12)
  noise(0.06, 0.05, 500)
}
export const crack = () => {
  noise(0.22, 0.12, 2600)
  tone(180, 0.12, 'square', 0.04)
}
export const scratch = () => noise(0.05, 0.035, 3200)
export const chime = () => {
  ;[523, 659, 784, 1046].forEach((f, i) => tone(f, 0.42, 'sine', 0.05, i * 0.11))
}
export const whoosh = () => noise(0.18, 0.035, 900)
export const gong = () => {
  tone(98, 1.35, 'sine', 0.13)
  tone(196, 0.95, 'triangle', 0.05)
  tone(294, 0.7, 'sine', 0.03)
  noise(0.16, 0.06, 700)
}
