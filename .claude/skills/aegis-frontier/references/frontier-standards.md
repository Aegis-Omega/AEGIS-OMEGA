# Frontier source register | reviewed 2026-12-11

These are primary sources consulted during authoring. Dates are release/publication dates where supplied, not dates of an AEGIS implementation. Verify changes on every current research task. These references guide design; they do not certify the package or establish the user's access.

| Source | Date / locator | AEGIS application |
|---|---|---|
| Open Agent Skills specification | https://agentskills.io/specification (retrieved 2026-12-11) | One skill per ZIP, valid frontmatter, progressive disclosure, relative resources; do not load unnecessary context. |
| OpenAI Skills API docs | https://developers.openai.com/api/docs/guides/tools-skills (retrieved 2026-12-11) | Single top-level folder and SKILL.md for upload; version and sandbox; inspect security, do not auto-upload/call paid APIs. |
| OpenAI, Testing Agent Skills Systematically with Evals | 2026-01-22 https://developers.openai.com/blog/eval-skills | Test activation, procedure, output and efficiency using observed runs; freeze graders. |
| OpenAI, Harness-aware evaluation of plugins | 2026-09-23 https://developers.openai.com/cookbook/examples/partners/harness_aware_plugin_evals/harness_aware_plugin_evals | Compare direct tool, standalone loop, real harness using same cases; separate model/harness confounds. |
| OpenAI, Codex as a platform | 2026-08-19 https://developers.openai.com/blog/codex-as-a-platform | Harness includes context, approvals and tools; reuse supported runtime instead of speculative replacement. |
| OpenAI, Introducing the Agents API | 2026-09-10 https://openai.com/index/introducing-the-agents-api/ | Managed harness is a candidate architecture, not confirmed available/no-cost for this account. |
| OpenAI, Rethinking skills and prompts for GPT-6 Astra | 2026-09-11 https://developers.openai.com/blog/rethinking-skills-and-prompts-for-gpt-6-astra | Smaller targeted skills, avoid verbose repeated instructions; evaluate changes. |
| OpenAI, Research acceleration: The jagged frontier | 2026-11-18 https://openai.com/index/research-acceleration-jagged-frontier/ | Heterogeneous performance across tasks motivates domain-specific acceptance and human review. |
| OpenAI model release notes | 2026-11-17 GPT-6.2 Astra/Sol API entries; 2026-11-23 targeted retirement notice for 2026-12-23 https://help.openai.com/en/articles/9624314-model-release-notes | Resolve current model availability and exact ID; benchmark per model, no hardcoded default or implied entitlement. |
| MCP 2026-07-28 specification release | 2026-07-28 https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/blog/content/posts/2026-07-28-spec-ga/index.md | Stateless core, routing and extensions; audit actual installed SDK/transport before migration. |
| MCP authorization security considerations | revision 2026-07-28 https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/basic/authorization/security-considerations.mdx | Token audience binding, no token passthrough, secure storage, OAuth security. |
| OWASP Top 10 for Agentic Applications 2026 | https://genai.owasp.org/top-10-for-agentic-applications-2026/ | Design negative tests for injection, tool/identity abuse, poisoned context, cascades and unauthorized behavior. |
| OWASP Agent Control Standard | 2026-09-01 https://genai.owasp.org/resource/agent-control-standard-acs/ | Runtime control hooks, inspectable traces and enforcement; not a claim of conformance. |
| NIST AI Agent Standards Initiative | 2026-02-17 https://www.nist.gov/news-events/news/2026/02/announcing-ai-agent-standards-initiative-interoperable-and-secure | Agent identity, interoperability, security evaluations; distinguish initiative/guidance from mandatory compliance. |

Recent guidance integrated: OpenAI research-acceleration report and model release notes (November 2026); earlier September and July releases establish harness and protocol methodology. This is a targeted research snapshot, not a comprehensive December news feed. Runtime news workflow refreshes it using current sources.
