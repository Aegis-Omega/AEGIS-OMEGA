/** River noise and one short note per check. Silent until the visitor turns it on. */
export function createSound() {
  const ac = new AudioContext()
  const master = ac.createGain()
  master.gain.value = 0
  master.connect(ac.destination)

  const noise = ac.createBuffer(1, ac.sampleRate * 4, ac.sampleRate)
  const data = noise.getChannelData(0)
  let low = 0
  for (let i = 0; i < data.length; i++) {
    low = low * 0.96 + (Math.random() * 2 - 1) * 0.04
    data[i] = low * 2.2 + (Math.random() * 2 - 1) * 0.05
  }
  const river = ac.createBufferSource()
  river.buffer = noise
  river.loop = true
  const soften = ac.createBiquadFilter()
  soften.type = 'lowpass'
  soften.frequency.value = 2200
  const volume = ac.createGain()
  volume.gain.value = 0.2
  river.connect(soften).connect(volume).connect(master)
  river.start()

  const SCALE = [0, 2, 4, 7, 9]
  return {
    set(on: boolean) {
      if (on) void ac.resume()
      master.gain.setTargetAtTime(on ? 0.8 : 0, ac.currentTime, 0.15)
    },
    /** Passing notes climb with progress; a failed check is one low note. */
    note(ok: boolean, progress: number) {
      if (ac.state !== 'running') return
      const n = Math.floor(progress * 15)
      const at = ac.currentTime
      const tone = ac.createOscillator()
      const env = ac.createGain()
      tone.frequency.value = ok ? 294 * 2 ** ((Math.floor(n / 5) * 12 + SCALE[n % 5]) / 12) : 98
      env.gain.setValueAtTime(0, at)
      env.gain.linearRampToValueAtTime(ok ? 0.035 : 0.12, at + 0.01)
      env.gain.exponentialRampToValueAtTime(0.0001, at + (ok ? 0.9 : 1.4))
      tone.connect(env).connect(master)
      tone.start(at)
      tone.stop(at + 1.5)
    },
  }
}
