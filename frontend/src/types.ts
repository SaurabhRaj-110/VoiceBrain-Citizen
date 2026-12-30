export interface Config {
  kind: string;
  require_account: boolean;
  retention_days: number;
  demo: boolean;
  ai: boolean;
  stt: string;
  tts: string;
  notice: string;
  example: string[];
  name: string[];
}
export interface Row {
  key: string;
  name: string;
  role: string;
  condition: string;
  explanation: string;
  status: string;
  value: string | null;
  locked: boolean;
  pending: string | null;
  action: string;
}
export interface Evidence {
  authority: string;
  url: string | null;
  published: string | null;
  checked: string | null;
  sha256: string;
  status: string;
  title: string;
  source: string;
  version: string;
  page: number | null;
  section: string;
  text: string;
  rule: string;
}
export interface Turn {
  input: string;
  reply: string;
  decision: string;
  references: string[];
  engine: string;
}
export interface Case {
  metrics?: Record<string, number>;
  consent: boolean;
  unknown: string[];
  id: string;
  language: string;
  revision: number;
  intent: string;
  history: Turn[];
  current: string | null;
  stage: string;
  question: string;
  rows: Row[];
  sources: Record<string, Evidence[]>;
  final: boolean;
  action: string;
  summary: string;
  referral: string;
  pathway: string;
}
export interface Session {
  guest: boolean;
  username: string | null;
}
export interface Recent {
  id: string;
  updated: string;
  final: boolean;
}
export interface DocumentRead {
  status: string;
  pages: {
    preview: string;
    page: number;
    ocr: boolean;
    needs_review: boolean;
    topics: string[];
  }[];
}
export type Local = (en: string, hi: string, mix?: string) => string;
