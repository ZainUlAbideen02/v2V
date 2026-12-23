// Send 20 ms of mono audio at a time. The output stays silent.
class Frames extends AudioWorkletProcessor {
  constructor() {
    super()
    this.samples = new Float32Array(Math.round(sampleRate / 50))
    this.index = 0
  }
  process(inputs) {
    const input = inputs[0]?.[0]
    if (input) for (const value of input) {
      this.samples[this.index++] = value
      if (this.index === this.samples.length) {
        this.port.postMessage(this.samples)
        this.index = 0
      }
    }
    return true
  }
}
registerProcessor('frames', Frames)
