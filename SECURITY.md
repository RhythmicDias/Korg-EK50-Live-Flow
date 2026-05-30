# Security Policy

## Supported Versions

Currently, only the latest release on the `main` branch is officially supported with security updates.

## Reporting a Vulnerability

As this is a fully localized offline tool with no network facing services or telemetry, traditional remote security vulnerabilities are highly unlikely.

However, if you discover a security issue (e.g., a vulnerability involving arbitrary code execution via maliciously crafted `.PCG` or `.STY` files being parsed by the app, or path traversal issues in the preset loader), please report it by opening a GitHub Issue.

Please provide:
1. A detailed description of the vulnerability.
2. Steps to reproduce the issue.
3. Your OS and Python version.

We will endeavor to patch any local file-handling vulnerabilities promptly.
