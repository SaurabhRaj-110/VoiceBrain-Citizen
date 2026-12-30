import { measure } from "./metrics";
import type { Config, Case } from "./types";
type Recognition = {
  lang: string;
  interimResults: boolean;
  start(): void;
  abort(): void;
  stop?(): void;
  onend: () => void;
  onaudiostart: () => void;
  onspeechend: () => void;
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
  private limit(n: number, ms: number) {
    const timer = setTimeout(() => this.fail(n), ms);
    this.cleanup.push(() => clearTimeout(timer));
  }
  private cleanup: (() => void)[] = [];
  private token = 0;
  constructor(
    private state: (s: string) => void,
    private warn: (s: string) => void,
    private draft: (s: string) => void,
    private highlight: (word: number) => void,
  ) {}
  stop() {
    this.token++;
    this.highlight(-1);
    this.cleanup.splice(0).forEach((f) => f());
    this.state("idle");
  }
  private fail(n: number) {
    if (n !== this.token) return;
    measure.fail();
    this.stop();
    this.warn(
      "Voice unavailable. Check your microphone and connection or use text. / आवाज़ उपलब्ध नहीं है। लिखकर भेजें।",
    );
  }
  async listen(config: Config, c: Case) {
    this.stop();
    const n = this.token;
    measure.listen(c.id);
    this.limit(n, 52000);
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
        rec.lang = c.language === "en" ? "en-IN" : "hi-IN";
        this.endInput = () => (rec.stop ? rec.stop() : this.stop());
        this.cleanup.push(() => (this.endInput = null));
        rec.interimResults = true;
        rec.onaudiostart = () => {
          if (n === this.token) measure.started();
        };
        rec.onspeechend = () => {
          if (n === this.token) measure.ended();
        };
        let final = false;
        rec.onresult = (e) => {
          if (n !== this.token) return;
          const list = Array.from(e.results);
          final = list.every((r) => r.isFinal);
          measure.transcript(final);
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
        const timer = setTimeout(() => this.finish(), 29000);
        this.cleanup.push(() => clearTimeout(timer));
        rec.start();
        return;
      }
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          channelCount: 1,
          echoCancellation: true,
          noiseSuppression: true,
        },
      });
      const release = () => stream.getTracks().forEach((t) => t.stop());
      if (n !== this.token) {
        release();
        return;
      }
      this.cleanup.push(release);
      const context = new AudioContext({ sampleRate: 16000 });
      this.cleanup.push(() => void context.close());
      stream.getAudioTracks().forEach((t) => (t.onended = () => this.fail(n)));
      await context.audioWorklet.addModule(
        new URL("./pcm.js", import.meta.url),
      );
      if (n !== this.token) return;
      await context.resume();
      if (n !== this.token) return;
      const ws = socket();
      this.cleanup.push(() => ws.close());
      let received = false;
      ws.onmessage = (e) => {
        if (n !== this.token) return;
        let result;
        try {
          result = JSON.parse(e.data);
        } catch {
          return this.fail(n);
        }
        if (
          !result ||
          typeof result.text !== "string" ||
          result.text.length > 500
        )
          return this.fail(n);
        measure.transcript(!result.partial, result.metrics);
        if (result.partial === true) {
          this.draft(result.text);
          return;
        }
        received = true;
        if (result.unclear || !result.text) {
          this.draft("");
          this.warn("Please repeat more clearly. / कृपया दोहराएँ।");
        } else this.draft(result.text);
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
        measure.started();
        const source = context.createMediaStreamSource(stream);
        const proc = new AudioWorkletNode(context, "voicebrain-pcm");
        source.connect(proc);
        proc.connect(context.destination);
        this.cleanup.push(() => {
          source.disconnect();
          proc.disconnect();
          proc.port.close();
        });
        proc.port.onmessage = (e) => {
          if (n !== this.token || ws.readyState !== 1) return;
          if (e.data === "end") {
            if (this.endInput) this.finish();
            return;
          }
          if (ws.bufferedAmount > 262144) {
            this.fail(n);
            return;
          }
          ws.send(e.data ?? new ArrayBuffer(0));
        };
        const timer = setTimeout(() => this.finish(), 29000);
        this.endInput = () => {
          measure.ended();
          this.state("thinking");
          source.disconnect();
          clearTimeout(timer);
          proc.port.postMessage("flush");
          release();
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
    measure.speaking(c.id);
    this.limit(n, 95000);
    this.state("speaking");
    this.highlight(0);
    try {
      if (config.tts === "browser") {
        const utterance = new SpeechSynthesisUtterance(c.history.at(-1)!.reply);
        utterance.lang = c.language === "en" ? "en-IN" : "hi-IN";
        const voices = speechSynthesis
          .getVoices()
          .filter((v) => v.lang.toLowerCase() === utterance.lang.toLowerCase());
        utterance.voice =
          voices.find((v) => v.localService) ?? voices[0] ?? null;
        utterance.onstart = () => {
          if (n === this.token) measure.playback();
        };
        utterance.onboundary = (e) => {
          if (n === this.token) this.highlight(e.charIndex);
        };
        utterance.onend = () => {
          if (n === this.token) this.stop();
        };
        utterance.onerror = () => this.fail(n);
        this.cleanup.push(() => speechSynthesis.cancel());
        speechSynthesis.speak(utterance);
        return;
      }
      const ctx = new AudioContext();
      void ctx.resume().catch(() => this.fail(n));
      const ws = socket();
      this.cleanup.push(() => {
        ws.close();
        void ctx.close();
      });
      const players = new Set<AudioBufferSourceNode>();
      this.cleanup.unshift(() => {
        for (const player of players) {
          player.disconnect();
          player.stop();
        }
        players.clear();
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
        if (
          !(e.data instanceof ArrayBuffer) ||
          e.data.byteLength > 262144 ||
          next - ctx.currentTime > 45
        )
          return this.fail(n);
        measure.bytes();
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
        players.add(player);
        player.onended = () => players.delete(player);
        player.buffer = buffer;
        player.connect(ctx.destination);
        next = Math.max(next, ctx.currentTime + 0.03);
        player.start(next);
        if (players.size === 1) {
          const timer = setTimeout(
            () => {
              if (n === this.token && ctx.state === "running")
                measure.playback();
            },
            Math.max(0, next - ctx.currentTime) * 1000,
          );
          this.cleanup.push(() => clearTimeout(timer));
        }
        next += buffer.duration;
      };
      ws.onclose = (e) => {
        if (n !== this.token) return;
        if (e.code !== 1000 || !next || tail !== undefined) return this.fail(n);
        const timer = setTimeout(
          () => {
            if (n === this.token) this.stop();
          },
          Math.max(0, next - ctx.currentTime) * 1000,
        );
        this.cleanup.push(() => clearTimeout(timer));
      };
    } catch {
      this.fail(n);
    }
  }
}
