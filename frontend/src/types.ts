export interface Config {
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
  title: string;
  source: string;
  version: string;
  page: number;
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
