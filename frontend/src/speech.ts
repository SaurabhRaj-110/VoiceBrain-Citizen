import type { Config, Case } from "./types";
type Recognition = {
  lang: string;
  interimResults: boolean;
  start(): void;
  abort(): void;
  onend: () => void;
  onerror: () => void;
  onresult: (e: {
    results: ArrayLike<{
      isFinal: boolean;
      0: { transcript: string; confidence: number };
    }>;
  }) => void;
};
const socket = () =>
  new WebSocket(
    (location.protocol === "https:" ? "wss://" : "ws://") +
      location.host +
      "/api/speech",
  );
export class Speech {
  private cleanup: (() => void)[] = [];
  private token = 0;
  constructor(
    private state: (s: string) => void,
    private warn: (s: string) => void,
    private draft: (s: string) => void,
  ) {}
  stop() {
    this.token++;
    this.cleanup.splice(0).forEach((f) => f());
    this.state("idle");
  }
  private fail(n: number) {
    if (n !== this.token) return;
    this.stop();
    this.warn(
      "Voice unavailable. Check your microphone and connection or use text. / आवाज़ उपलब्ध नहीं है। लिखकर भेजें।",
    );
  }
  async listen(config: Config, c: Case) {
    this.stop();
    const n = this.token;
    this.draft("");
    this.state("listening");
    try {
      if (config.stt === "browser") {
        const api = window as Window & {
          SpeechRecognition?: new () => Recognition;
          webkitSpeechRecognition?: new () => Recognition;
        };
        const R = api.SpeechRecognition || api.webkitSpeechRecognition;
        if (!R) throw Error();
        const rec = new R();
        this.cleanup.push(() => rec.abort());
        rec.lang = c.language + "-IN";
        rec.interimResults = true;
        let final = false;
        rec.onresult = (e) => {
          if (n !== this.token) return;
          const list = Array.from(e.results);
          final = list.every((r) => r.isFinal);
          const low = list.some(
            (r) => r[0].confidence > 0 && r[0].confidence < 0.65,
          );
          this.draft(
            low && final ? "" : list.map((r) => r[0].transcript).join(" "),
          );
          if (low && final)
            this.warn("Unclear sound. Please repeat. / कृपया दोहराएँ।");
        };
        rec.onend = () => {
          if (n === this.token) {
            if (!final) this.draft("");
            this.stop();
          }
        };
        rec.onerror = () => this.fail(n);
        rec.start();
        return;
      }
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const release = () => stream.getTracks().forEach((t) => t.stop());
      if (n !== this.token) {
        release();
        return;
      }
      this.cleanup.push(release);
      const context = new AudioContext({ sampleRate: 16000 });
      this.cleanup.push(() => void context.close());
      const ws = socket();
      this.cleanup.push(() => ws.close());
      let received = false;
      ws.onmessage = (e) => {
        if (n !== this.token) return;
        received = true;
        const result = JSON.parse(e.data);
        if (result.unclear || !result.text)
          this.warn("Please repeat more clearly. / कृपया दोहराएँ।");
        else this.draft(result.text);
        this.stop();
      };
      ws.onclose = () => {
        if (!received) this.fail(n);
      };
      ws.onopen = () => {
        if (n !== this.token) return;
        ws.send(
          JSON.stringify({
            case: c.id,
            revision: c.revision,
            rate: context.sampleRate,
          }),
        );
        const source = context.createMediaStreamSource(stream);
        const proc = context.createScriptProcessor(2048, 1, 1);
        source.connect(proc);
        proc.connect(context.destination);
        proc.onaudioprocess = (e) => {
          if (ws.readyState === 1 && n === this.token)
            ws.send(
              Int16Array.from(e.inputBuffer.getChannelData(0), (v) =>
                Math.round(Math.max(-1, Math.min(1, v)) * 32767),
              ),
            );
        };
        const timer = setTimeout(() => this.finish(), 29000);
        this.endInput = () => {
          source.disconnect();
          proc.disconnect();
          release();
          if (ws.readyState === 1) ws.send(new ArrayBuffer(0));
          this.state("thinking");
        };
        this.cleanup.push(() => {
          clearTimeout(timer);
          this.endInput = null;
        });
      };
    } catch {
      this.fail(n);
    }
  }
  private endInput: (() => void) | null = null;
  finish() {
    const end = this.endInput;
    this.endInput = null;
    if (end) end();
    else this.stop();
  }
  speak(config: Config, c: Case) {
    this.stop();
    const n = this.token;
    this.state("speaking");
    try {
      if (config.tts === "browser") {
        const utterance = new SpeechSynthesisUtterance(c.history.at(-1)!.reply);
        utterance.lang = c.language + "-IN";
        utterance.onend = () => {
          if (n === this.token) this.stop();
        };
        utterance.onerror = () => this.fail(n);
        this.cleanup.push(() => speechSynthesis.cancel());
        speechSynthesis.speak(utterance);
        return;
      }
      const ctx = new AudioContext();
      void ctx.resume();
      const ws = socket();
      this.cleanup.push(() => {
        ws.close();
        void ctx.close();
      });
      let next = 0,
        tail: number | undefined;
      ws.binaryType = "arraybuffer";
      ws.onopen = () => {
        if (n === this.token)
          ws.send(JSON.stringify({ case: c.id, revision: c.revision }));
      };
      ws.onmessage = (e) => {
        if (n !== this.token) return;
        const part = new Uint8Array(e.data);
        const bytes = new Uint8Array(part.length + Number(tail !== undefined));
        if (tail !== undefined) bytes[0] = tail;
        bytes.set(part, bytes.length - part.length);
        tail = bytes.length % 2 ? bytes.at(-1) : undefined;
        if (bytes.length < 2) return;
        const pcm = new Int16Array(bytes.buffer, 0, bytes.length >> 1);
        const buffer = ctx.createBuffer(1, pcm.length, 24000);
        buffer.copyToChannel(
          Float32Array.from(pcm, (v) => v / 32768),
          0,
        );
        const player = ctx.createBufferSource();
        player.buffer = buffer;
        player.connect(ctx.destination);
        next = Math.max(next, ctx.currentTime + 0.03);
        player.start(next);
        next += buffer.duration;
      };
      ws.onclose = (e) => {
        if (n !== this.token) return;
        if (e.code !== 1000 || !next || tail !== undefined) return this.fail(n);
        setTimeout(
          () => {
            if (n === this.token) this.stop();
          },
          Math.max(0, next - ctx.currentTime) * 1000,
        );
      };
    } catch {
      this.fail(n);
    }
  }
}
