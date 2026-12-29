# Security, privacy and deployment boundaries

**Release status** — suitable for a controlled technical pilot with nonpersonal inputs. Do not collect real citizen documents or expose the pilot as a government service.

## Controls and remaining risks

| Boundary | Implemented | Remaining work for deployment |
| --- | --- | --- |
| Identity | Pseudonymous accounts, Argon2id password hashes, bounded parallel hashing, 15–128 character passwords. Random opaque session tokens stored as SHA-256 digests. Sign-in rotates the current token. | Self-registration is open. Add managed identity, access policy, recovery, MFA where required and account erasure procedures. |
| Browser | HttpOnly, SameSite Strict, optional Secure cookies. Explicit CORS, Origin checks, cross-site rejection, no-store, frame denial and restricted microphone policy. | Require TLS, SECURE_COOKIE=true and exact HTTPS origins. Enforce trusted hosts, CSP and HSTS at the edge. Same-site framing and CORS alone cannot stop a compromised client. |
| API | Owner checks for every case operation, revision and source checks, fixed-window per-IP limits, 15 auth requests and 20 speech openings per minute, 8 KiB JSON and bounded speech. | Limits are per process. Use shared throttling, forwarded-header trust rules, timeouts, concurrency and provider spending limits at the gateway. Concurrent permitted calls can consume quota before a losing revision is rejected. |
| Content | Browser renders plain text. Markdown escapes inline markup and HTML. Trusted links require HTTPS. Arbitrary uploads cannot modify the index. | Review links, translations and excerpts manually. Hash matching cannot establish correctness, legal permission, or freshness. Use a safe Markdown viewer. |
| Documents | Up to 5 MiB, five pages, five requests per owner per minute, two readers per process, 25-second subprocess timeout, limited environment, additional CPU and address-space limits on Linux. | The process is not a sandbox. Isolate untrusted parsing under a separate low-privilege identity without network access, apply platform resource controls, scan uploads and review parser vulnerabilities before opening public uploads. OCR makes mistakes. |
| Providers | Server secrets, per-case consent, typed plans, local policy gates, short timeouts, bounded PCM. Revoking consent prevents future calls. | Already transmitted data cannot be recalled. Review vendor retention, region, contracts and consent wording. Browser recognition and some voices may transmit content independently. |
| Logging | HTTP timing, method and status, plus provider error class. The documented launch commands disable access logging. | Also configure proxy, monitoring and crash logs to exclude identifiers, content, cookies, query strings and secrets. Review third-party SDK logging. |

## Data lifecycle

The server stores normalized answer labels, case events, controlled responses, consent, language, timestamps and references. It does not intentionally retain original recordings, document uploads or raw free-text turns. The browser stores the current UUID in session storage. An account name, answers, browser state and exported files may still be sensitive. The privacy filter recognizes some common identifiers and contact patterns. It cannot reliably redact every name, spoken identifier or code-switched message. External STT necessarily receives audio before the text guard can run.

**Delete case** removes the owner’s row. Sign-out revokes the current token. Replacing or ending a guest session purges its abandoned cases. Expired sessions are rejected on access. The cleanup job runs at startup and every ten minutes. It removes expired sessions, abandoned guest cases and owned cases past RETENTION_DAYS since last write. The application also hides expired cases between sweeps. Accounts and password hashes persist until administratively removed. Use separate procedures for downloaded summaries, devices, accounts and backup expiration.

SQLite secure_delete is enabled on connections. This does not guarantee forensic erasure of journal files, filesystem snapshots, backups or SSD blocks. The application database is unencrypted. Use restrictive filesystem permissions, encrypted volumes and protected backups. Keep private configuration out of Git, the frontend bundle, container layers and logs. Rotate exposed keys immediately.

## Upgrade, rollback and scale

1. Stop writes. Take a protected, restorable SQLite backup including any associated journal files. Test the upgrade on a copy. Review new defaults, cookie policy, exact origins and the service pack.
2. Startup adds accounts, sessions, indexes and a nullable owner column to existing case tables. Historical cases have no authenticated owner. The application deliberately excludes these rows from access and automatic purging. Decide how to dispose of or migrate them under a separately verified ownership process. Never grant access by possession of a case ID.
3. Run the checks in verification.md, then inspect /ready. When reverting, restore the pre-upgrade database and version together in isolation. Avoid serving the older unscoped API on a public network.
4. For concurrent multi-node writers, high availability or centralized policy, move the persistence interface to PostgreSQL. Keep owner and revision predicates, use transactional migrations, test row-level security with a restricted runtime role, centralize session revocation and throttling, and load-test before cutover. This release implements SQLite only.

Design references include the OWASP [Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) and [Password Storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) cheat sheets. No third-party security assessment has been performed.
