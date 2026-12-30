class Microphone extends AudioWorkletProcessor {
  constructor() {
    super();
    this.block = new Int16Array(1024);
    this.offset = 0;
    this.voiced = 0;
    this.quiet = 0;
    this.port.onmessage = () => {
      this.finished = true;
      if (this.offset)
        this.port.postMessage(this.block.slice(0, this.offset).buffer);
      this.port.postMessage(null);
    };
  }
  process(inputs) {
    if (this.finished) return false;
    const channel = inputs[0]?.[0];
    if (channel)
      for (const v of channel) {
        this.block[this.offset++] = Math.round(
          Math.max(-1, Math.min(1, v)) * 32767,
        );
        if (this.offset === this.block.length) {
          const loud =
            this.block.reduce((sum, x) => sum + x * x, 0) / this.block.length >
            450 ** 2;
          if (loud) {
            this.voiced++;
            this.quiet = 0;
          } else this.quiet++;
          this.port.postMessage(this.block.buffer, [this.block.buffer]);
          // At 16 kHz one block is 64 ms. Avoid cutting off the first pause.
          if (this.voiced >= 3 && this.quiet === 19)
            this.port.postMessage("end");
          this.block = new Int16Array(1024);
          this.offset = 0;
        }
      }
    return true;
  }
}
registerProcessor("voicebrain-pcm", Microphone);
