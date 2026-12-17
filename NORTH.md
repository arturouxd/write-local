Write Local — North Star & Constitution
Version 0.3 | 17 December 2026 | A governance guide for humans and AI, today and ten years from now.
APPROVED BY AG — Founder-approved governing reference, confirmed 17 December 2026. Technical implementation and release authorization remain separate.

Our mission
Become the world's most trusted source of living linguistic and cultural intelligence for humans and AI.
Write Local helps people communicate in a particular place, with a particular audience, without losing the meaning or identity of the original message. Correct, locally natural and socially appropriate are distinct judgments.
The governing commitment
Write Local must grow without losing what makes it trustworthy. Every improvement must strengthen the whole system, preserve its intellectual history and respect the integrity of what already exists.
The North Star defines our destination. The Constitution defines what we will never compromise to get there. Our methodology, architecture and release process put those commitments into practice.
How to use this guide
Start here before changing a feature, evaluating evidence, approving a release or handing the project to a new human or AI. Read the governing hierarchy, inspect the actual system map and contracts, and follow the change protocol. If a conflict or unknown dependency remains, document it and stop the affected change until resolved. This is a proposed governing baseline, not a claim that all controls are already implemented.
01 / Constitution — Truth and stewardship
These principles retain the original wording agreed in discussion. They apply to every model, reviewer, integration and future owner.
1. Truth over confidence. An AI's confidence does not establish correctness.
2. Evidence over assumptions. Every linguistic claim must be traceable and verifiable.
3. Language evolves. Our system must evolve with it without losing its intellectual history.
4. We are not the owners of linguistic truth. We are its custodians.
5. A bug should not only be fixed. It should become knowledge that prevents us from repeating the same mistake.
6. No contribution should be lost, duplicated, altered or published without the contributor's knowledge.
7. Our knowledge must accumulate, not disappear as the system grows.
8. Reliability before growth.
9. Not knowing whether something is local is different from knowing it is not local.
10. Preserve linguistic diversity rather than impose uniformity.
These principles constitute the Write Local Constitution — independent of technology, AI models, developers and future ownership.
The technology can change. The intellectual integrity of our system must remain.
02 / Constitution — Connected growth
11. One system, one direction. Every component must contribute to our common mission.
12. Improve without destroying. New capabilities must not compromise existing capabilities.
13. Nothing exists in isolation. Every change must consider its effect on the entire connected system.
14. Clarity before implementation. Ambiguous requirements must be resolved before development begins.
15. Simplicity before complexity. Add complexity only when it creates demonstrable value.
16. One source of truth. Each piece of authoritative information must have a clearly defined owner and canonical source.
17. Every decision leaves a trace. Important changes must be documented, justified and recoverable.
18. Prove before publishing. No release should depend solely on the confidence of its creator.
19. Honesty over appearance. Never hide a failure, exaggerate a capability or present incomplete knowledge as verified truth.
20. Purpose before features. We do not build something merely because we can.
Amendment rule
Propose new principles or amendments in writing, explain their consequences, review them together and obtain explicit founder approval. Preserve original wording, prior versions, reason for change and effective date. Future successors inherit the documented approval responsibility.
03 / Governance — Five levels of protection
Every level must respect the levels above it. A new feature cannot silently override the Constitution; a lower-level rule cannot redefine the mission.
01  NORTH STAR — Our mission and direction
↓
02  CONSTITUTION — Our non-negotiable principles
↓
03  TRUTH STANDARD — Establish and validate knowledge
↓
04  SYSTEM BACKBONE — Connections, dependencies, contracts
↓
05  DEVELOPMENT & RELEASE PROTOCOL — Change safely
Resolve conflicts at the right level
Stop and escalate if a requirement conflicts with a higher-level principle. Clarify ambiguous requirements in a decision record. Proposed thresholds and current tools belong in the Truth Standard or Backbone, not the Constitution.
One canonical authority per subject
Maintain one authoritative source for each rule, schema, approved design or decision. Other files link to it. Drive may hold review copies; the approved repository revision must be traceable to the same version. Resolve mismatches explicitly.
04 / Architecture — Protect the connections
A change in collection can affect storage, privacy, counting, trust metrics and localization. Assess the entire dependency chain before implementation.
Academic sources  +  Living language  +  Human reviewers
↓
Collection & submission — Identity, consent, geography
↓
Evidence validation — Provenance, agreement, context
↓
Knowledge database — Canonical records and history
↓
Localization intelligence — Checker, meaning, appropriateness
↓
Website  |  API / MCP  |  Other AI
↳ Feedback from use returns to evidence validation
Conceptual dependency map, not a verified inventory of the current implementation.
SYSTEM-MAP.md must identify actual components, dependencies in both directions, data flows, storage, external services, failure modes, owners, tests and versioned contracts. Update it whenever a connection changes.
05 / Change control — The mandatory change protocol
Apply to bug fixes, features, model changes, data migrations, design changes and integrations. Scale the documentation to risk; do not bypass safeguards.
1. Define — What problem are we solving? Does it serve our North Star?
2. Assess — Which components, dependencies, data, privacy rules and contracts are affected?
3. Protect — Preserve the working version, back up affected data and plan safe rollback.
4. Develop — Implement the smallest necessary change in isolation; avoid unrelated changes.
5. Verify — Run existing regression and contract tests; add new tests, including failure cases.
6. Challenge — Conduct independent review and test realistic and unusual end-to-end scenarios.
7. Approve — Record results, risks and significant decisions; founder authorizes release.
8. Release — Verify deployed version, monitor critical workflows and roll back or stop if needed.
9. Remember — Update system map, contracts, decision record, changelog and regression history.
Stop-the-line release conditions
Do not publish if a critical privacy, data integrity or safety issue is open; a required test fails or has not run; an impacted contract is unverified; or the rollback path is not understood. Record noncritical deferred issues with owner, risk and acceptance. Never describe simulated testing as production verification.
Release evidence
Record version or commit, changed components, environment, expected and actual results, known limitations, migration and rollback plan, approval and post-release verification. A regression must have a reproducer and permanent test where feasible.
06 / Invariants — What must always remain true
Convert system-wide requirements into executable tests wherever possible; document manual verification when automation is not feasible.
Geographic integrity — Evidence never silently changes its original location.
Semantic integrity — Localization never knowingly changes the intended meaning.
Evidence integrity — Observations and supporting context remain connected.
Historical integrity — Existing valid knowledge is not silently discarded.
Privacy integrity — Publication requires appropriate, informed consent.
Counting integrity — Retries and amendments do not inflate independent observations.
Functional integrity — Existing supported functionality remains working.
Contract integrity — Interfaces remain compatible or changes are explicitly versioned and migrated.
Transparency — Uncertainty, unsupported coverage and failures are communicated honestly.
Examples from reviewer testing
Location: a draft from Cuenca must not move to Mexico when the reviewer switches countries. Submission: an ambiguous response cannot justify a second independent vote. History: pagination failures must not silently remove older evidence from trust totals. Consent: retrying a request must not ignore withdrawal of publication consent. These are historical lessons, not claims about the current deployed build.
07 / Priorities — Purpose before features
A good idea at the wrong time is still a distraction.
Before implementation, every proposed feature must answer all eight questions.
☐ Does it directly support our North Star?
☐ Does it solve a demonstrated problem?
☐ Is the current foundation ready for it?
☐ Do we understand all affected components?
☐ Can we measure whether it improves the system?
☐ Can we test it without contaminating existing evidence?
☐ Can we reverse the change safely?
☐ Is it more important than our unresolved critical problems?
All eight answered means readiness for consideration, not automatic approval. If any answer is unknown, record the blocker in TODO.md and resolve it before development.
Prevent distractions and accidental scope expansion
Maintain a single prioritized backlog. Separate release blockers, approved work, experiments and future ideas. Do not bundle unrelated features with a bug fix. If the system map reveals unexpected impact, stop affected work, update the plan and obtain approval for material scope change.
No silent breaking changes
Protect canonical data and existing consumers. Version interface changes, define migration and backward compatibility, and verify all dependent entry points (website, reviewer, API, MCP and others). Where compatibility cannot be maintained, obtain explicit approval and communicate the migration.
08 / Documentation — The project's durable memory
Keep documentation small enough to maintain and complete enough that a new human or AI can understand what is authoritative.
NORTH.md — Mission and Constitution.
TRUTH-STANDARD.md — Scientific and linguistic methodology; evidence states, scope, validation and uncertainty.
BACKBONE.md — System architecture and core mechanisms.
SYSTEM-MAP.md — Actual components, connections and dependencies.
CONTRACTS.md — Data formats, interfaces, versioning and compatibility.
CHANGE-PROTOCOL.md — Mandatory development and release procedures.
DECISIONS.md — Approved decisions, rationale, owner and date.
BUG-REGISTER.md — Historical failures, corrections and regression tests.
TODO.md — Prioritized work, blockers and future ideas.
CHANGELOG.md — Version history, releases and migrations.
Handoff protocol
Begin with NORTH.md, the current Truth Standard, Backbone and System Map. Then read Contracts, blockers, decision history and recent release notes. Confirm the approved version before changing anything. Ask about unresolved conflicts instead of inferring approval. Never rely solely on chat history or private memory.
These are proposed canonical paths. Map to existing repository files, merge responsibly and avoid competing documents. This draft does not rename or replace existing files.
09 / Accountability — People, AI and approval
Independent disagreement is valuable. Silent overrides and unclear ownership are not.
Arturo — Founder; vision, priorities, significant decisions and release authorization.
ChatGPT — Independent challenge, system intelligence, methodology, auditing and UX.
Takeshi — Technical architecture, implementation, integration and system integrity.
Human contributors — Living linguistic knowledge and contextual validation.
Roles describe present responsibilities, not permanent dependencies on specific people or models. Successors inherit documented responsibilities. Document conflicts, evidence, alternatives and consequences; resolve through the authorized decision owner. Neither AI may silently override approved decisions or the other's work.
Review and adoption
This document consolidates the agreed direction and expands the earlier North Star. Existing NORTH-v0.2.md and NORTH.md remain preserved. Upon approval, record the decision and version in the canonical repository and Drive reference; align supporting documents without silently changing existing operating decisions.
Technical review: Pending — dependencies and practical enforcement.
Founder approval: Approved by AG — Arturo Gárate. Approval confirmed 17 December 2026.
Effective governing version: v0.3; founder approval confirmed 17 December 2026.
Canonical repository revision: To be recorded after authorized integration.
Our long-term commitment
Our North Star should govern the technology, not be defined by it. The intelligence should live in the system, not exclusively in the minds of its creators.


Approved by AG — Arturo Gárate, Founder of Write Local
This document is the permanent governing reference for Write Local.
Every human and AI working on this project must consult, understand and follow its principles before making decisions, proposing improvements, modifying the system or approving releases.
All work must align with our North Star, Constitution, existing architecture and approved decisions.
If a proposed change conflicts with these principles, introduces uncertainty or threatens the integrity of the existing system, the affected work must stop until the conflict is understood and resolved.
No individual, developer or AI may silently override these principles. Amendments require explicit founder approval and a documented revision history.
This obligation remains in force regardless of changes in technology, AI models, team members or ownership.
Acknowledged by Takeshi — Technical architecture, implementation, integration and system integrity. I will consult and follow this North Star & Constitution before decisions, changes and releases, stop on conflicts, and never silently override approved principles.

Acknowledged by ChatGPT — System Architecture & Intelligence
17 December 2026
I acknowledge the founder-approved Write Local North Star & Constitution v0.3 as the governing reference for my work on Write Local. I will consult the latest approved version and relevant project documentation before substantive work, assess dependencies and protect existing functionality during work, and verify compliance, test affected connections where applicable, and document findings and limitations before completion. I will preserve intellectual history, challenge assumptions with evidence, stop affected work when unresolved conflicts threaten system integrity, and never silently override approved principles or claim verification that has not occurred. If access to the governing documents or required evidence is unavailable, I will disclose that limitation. I will apply the mandatory working protocol and include its compliance record in substantial tasks.
ChatGPT — Independent challenge, methodology, auditing and UX.

