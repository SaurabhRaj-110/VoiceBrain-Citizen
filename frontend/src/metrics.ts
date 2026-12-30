// Private, ephemeral turn samples. Only an explicit local study listener collects them.
const now = () => performance.now();
class TurnTiming {
  private stats: Record<string, number> = {};
  private owner = "";
  private start = 0;
  private end = 0;
  private sent = 0;
  private tts = 0;
  reset() {
    this.owner = "";
    this.start = this.end = this.sent = this.tts = 0;
    this.stats = {};
  }
  listen(id: string) {
    this.reset();
    this.owner = id;
  }
  started() {
    this.start = now();
  }
  ended() {
    if (this.start && !this.end) {
      this.end = now();
      this.stats.capture_ms = this.end - this.start;
    }
  }
  transcript(final: boolean, metrics?: Record<string, number>) {
    if (this.start) this.stats.stt_first_ms ??= now() - this.start;
    if (final && this.end) this.stats.stt_final_ms = now() - this.end;
    if (metrics?.gemini_tokens !== undefined)
      this.stats.stt_tokens = metrics.gemini_tokens;
  }
  submit(id: string) {
    if (this.owner !== id || this.sent) this.listen(id);
    this.sent = now();
  }
  reply(values: Record<string, number>) {
    Object.assign(this.stats, values);
    this.stats.text_response_ms = now() - this.sent;
  }
  speaking(id: string) {
    if (this.owner === id && this.sent) this.tts = now();
  }
  bytes() {
    if (this.tts) this.stats.tts_first_byte_ms ??= now() - this.tts;
  }
  playback() {
    if (!this.tts) return;
    this.stats.playback_start_ms = now() - this.tts;
    this.stats.send_to_audio_ms = now() - this.sent;
    if (this.start) this.stats.voice_end_to_end_ms = now() - this.start;
    this.finish(true);
  }
  fail() {
    if (this.owner) {
      this.stats.voice_failures = 1;
      this.finish(false);
    }
  }
  finish(success: boolean) {
    if (!this.owner) return;
    window.dispatchEvent(
      new CustomEvent("voicebrain:turn", {
        detail: { success, metrics: { ...this.stats } },
      }),
    );
    this.reset();
  }
}
export const measure = new TurnTiming();
