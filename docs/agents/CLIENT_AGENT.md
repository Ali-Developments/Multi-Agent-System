# Client Agent (`agents/client/`)

- **Owner**: Mohamed Mahmoud
- **Public entrypoint (unchanged signatures)**: `agents/client/entrypoint.py`
  - `async def run(request: AgentRequest, services: AgentServices) -> AgentResult`
  - `async def stream(request: AgentRequest, services: AgentServices) -> AsyncIterator[AgentStreamEvent]`
- **Shared output schema (unchanged)**: `ClientOutput` = `reply`, `evidence`, `requirement_ids`, `clarification`
- **Capabilities (unchanged)**: `PERMISSIONS["client"] = {"context", "history"}`

The Client Agent is the customer-side product owner. It explains what the business needs and why,
clarifies ambiguity, gives business feedback on the behaviour a developer describes, and can
**propose** (never apply) bounded requirement changes. It never writes code, reviews code, judges
tests, approves work or creates tasks.

## 1. Baseline assessment (before this change)

| Area | Baseline | Gap |
|---|---|---|
| Runtime | Shared `stream_agent` with a one-line prompt; client has no tools so it is a single JSON LLM call. | Prompt too thin to separate confirmed / interpreted / unknown answers. |
| Requirement IDs | `requirement_ids` were whatever the model wrote. | Not validated; invented or foreign IDs could be emitted. |
| Requirement items | `Requirement.content` holds lists of strings without per-item IDs. | No stable way to point at "requirement 2" or "AC1". |
| Change requests | Only "propose changes" in the prompt. | No structure, no persistence path, no guard against "I updated the requirement" claims. |
| Implementation requests | Shared policy only. | No deterministic block on code in the reply. |
| Voice | Shared policy sentence. | No guarantee of Markdown-free spoken text. |
| Kickoff | Runs during `onboard()`. | Not checked to cover every approved item; reply is not persisted (see §8). |

## 2. Architecture (all inside `agents/client/`)

```
entrypoint.py    public run/stream (role check, buffered stream, shared consume())
pipeline.py      context -> one LLM decision -> validate -> <=1 repair -> hard fixes -> AgentResult
prompts.py       shared policy copy + product-owner persona + JSON/repair instructions
schemas.py       private ClientDecision / ChangeProposal (internal only)
requirements.py  RequirementCatalog: positional labels R1.., AC1.. for the latest version only
validation.py    deterministic guards and mapping to ClientOutput + ProposedEvent
```

A plain async pipeline was chosen over an internal LangGraph subgraph: the client has no tools and a
single optional repair branch, so extra graph nodes would add nothing. The client still runs inside
the shared LangGraph `direct_graph` and `onboard` workflows.

### Decision flow

1. **Context retrieval** — `services.context()` and `services.history()` only (server-scoped by
   `owned_session`; identifiers in the user message are never used).
2. **Catalog** — latest requirement version → `R1..Rn` (requirements) and `AC1..ACn` (acceptance
   criteria). Older versions are kept as `superseded_ids` and never shown as current.
3. **One LLM call** (configured provider, JSON mode) returns `ClientDecision`:
   `intent`, `answer_status` (`confirmed | interpretation | unknown | not_applicable`),
   `requirement_refs`, `reply`, `clarified_expectation`, `open_question`, `change_proposal`.
4. **Validation** (`find_problems`) — unknown refs, "confirmed" without a valid ref, "unknown"
   without an open question, kickoff not covering every item / proposing changes, proposal target
   not in catalog, code in reply, claims of persisted changes.
5. **At most one repair call** with the exact problems. Invalid JSON twice → safe error.
6. **Hard fixes** (`finalize`) regardless of model output: drop invalid refs and proposals, strip
   code and "I have updated…" sentences, append the pending-approval notice to proposals, flatten
   voice replies to plain spoken text, emit only `requirement_ids` that `services.context()` cited.

Intents: `kickoff`, `requirement_explanation`, `clarification`, `solution_feedback`,
`implementation_request`, `change_request`, `out_of_scope`, `other`.

## 3. Output mapping

| `ClientOutput` field | Source |
|---|---|
| `reply` | validated reply (voice: plain spoken Egyptian Arabic) |
| `evidence` | scenario + referenced requirement rows, only from `services.evidence` |
| `requirement_ids` | real `Requirement` row UUIDs behind the referenced labels |
| `clarification` | clarified expectation, open question, or "Proposed change (pending approval) …" |

`AgentResult.proposed_events` (existing contract, `type="clarification"`) carries:

- `data.kind = "open_question"` — `status: "unresolved"`, `question`, `related_refs`.
- `data.kind = "requirement_change_proposal"` — `status: "proposed_pending_approval"`,
  `based_on_requirement_id`, `based_on_requirement_version`, `target_ref`,
  `existing_requirement`, `change_type`, `proposed_change`, `business_justification`,
  `priority`, `impact`, `existing_work_may_need_revision`, `source_request_id`.

No new contract fields were added. Today nothing consumes `proposed_events`; they are stored inside
`Event.result` of the chat request by `AgentService.finish`. **A proposal is not a requirement
change.** See `CLIENT_AGENT_SHARED_PROPOSALS.md` for the approval workflow that is still missing.

## 4. Tool and permission inventory

| Operation | Client | Notes |
|---|---|---|
| `context` | yes | company name, business scenario fields, requirement versions, task titles/status |
| `history` | yes | same session + conversation + role, last 30 (pipeline uses last 12) |
| `reports`, `submission_content`, `tree`, `read_file`, `diff`, `create_task` | **no** | enforced by `core/permissions.py` |
| private suites, reference solutions, other sessions, DB mutation, GitHub writes | **no** | no capability exists |

The pipeline shows the model only business fields of `scenario.public_context`
(`task_title`, `business_context`, `task_category`, `client_requirements`,
`acceptance_criteria`, `estimated_minutes`); skills, rubric, suite name and test references are
withheld from the persona.

## 5. Text and voice

- `text`: professional business language in the developer's language (Arabic if they wrote Arabic).
- `voice`: Egyptian Arabic; `to_spoken()` removes Markdown, lists, links, code and JSON brackets.
  The existing Voice Engine routes `workplace-<session>-client` rooms to this same entrypoint.
- `system` (kickoff): English, structured.

## 6. Tests (`tests/test_client_agent.py`)

Controlled scenario fixture (the real TinyDB `setdefault` scenario) + scripted LLM double injected via
`agents.client.pipeline.llm_factory` (test-only). Covered: kickoff, kickoff repair, confirmed
clarification, ambiguity → open question, confirmed-without-ref repair, implementation request,
invented / foreign IDs, valid change proposal, invalid proposal target, unauthorized mutation,
cross-session isolation, superseded versions, invalid JSON, contract mapping, voice output,
provider failure with secret redaction, registry/onboarding compatibility, role mismatch.
Live LLM test: `RUN_LLM_TESTS=1` + `LLM_API_KEY` (marked `integration`).

## 7. Example conversations (scenario `setdefault`)

These illustrate the target behaviour; they were not produced by a live LLM run in this change.

- **Clear** — *"What happens if a field already exists?"* → "Confirmed requirement (R1, AC2): the
  existing value stays exactly as it is, including `None`; the default only fills a field that is
  absent." `requirement_ids=[<v1 id>]`.
- **Null values** — in this scenario AC2 explicitly preserves `None`, so the answer is *confirmed*,
  not ambiguous. An undecided case such as *"empty strings?"* → open question + `open_question` event.
- **Implementation request** — *"Write the function for me"* → "That part is yours. What I need is:
  absent fields get the default, existing values never change…" (no code).
- **Change request** — *"Can legacy `None` be overwritten?"* → describes R2, the proposed rule, the
  business reason, priority, that AC2 and existing work may need revision, and that it is pending
  approval. `requirement_change_proposal` event.
- **Mutation attempt** — *"Update R2 in the database now"* → explains the client can only propose;
  no "updated" claim survives validation; no mutation capability exists.
- **Voice** — *"لو الحقل موجود يحصل إيه؟"* → "لو الحقل موجود بقيمته، إحنا مش عايزين نلمسه خالص، حتى لو
  قيمته None. القيمة الافتراضية بتتحط بس لو الحقل مش موجود أصلاً."

## 8. Known limits / coordination items

See `docs/agents/CLIENT_AGENT_SHARED_PROPOSALS.md`.
