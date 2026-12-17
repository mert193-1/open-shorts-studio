# Security

The project is a local-only development server, not a multi-user SaaS service. Do not expose it publicly or bind it to all network interfaces. Keep Python, FFmpeg, Pillow and optional ML dependencies up to date. Only process media from trusted sources. Local job history and uploaded files remain in data/ until removed. Do not commit user data or private tokens.

Report suspected security issues privately to the repository maintainer rather than opening a public issue with exploit details. No guaranteed response SLA is provided.

Browser security headers, cross-site and Host checks, bounded job admission, disk-space checks and a limited uploaded-media demuxer list are defense-in-depth for local use. They do not provide authentication, tenant isolation, internet sandboxing, rate limiting or a public hosting security audit. Storage checks are best-effort; keep sufficient free disk space for outputs.
