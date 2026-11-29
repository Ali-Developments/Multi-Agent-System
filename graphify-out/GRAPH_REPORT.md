# Graph Report - Multi-Agent-System  (2026-11-29)

## Corpus Check
- 169 files · ~302,033 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 58 file(s) not represented in the graph (top: .csv 53, (none) 2, .example 1)

## Summary
- 1929 nodes · 4336 edges · 125 communities (78 shown, 47 thin omitted)
- Extraction: 94% EXTRACTED · 6% INFERRED · 0% AMBIGUOUS · INFERRED: 268 edges (avg confidence: 0.89)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `43715ae1`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- main.py
- os
- pathlib
- GitHub
- Contract
- schema_v1.py
- test_database_integration.py
- tts_adapter.py
- postgres
- asyncio
- VoiceEngine
- re
- ShadcnInstaller
- ArabicEnglishSentenceStream
- VoiceTutWorkerClient
- validate_data.py
- scripts/core.py
- gray
- workplace-simulator
- slide_search_core.py
- spacing
- types/api.ts
- html-token-validator.py
- WorkspaceShell.tsx
- logo/core.py
- DesignSystemGenerator
- package.json
- AgentServices
- generate-slide.py
- TestTailwindConfigGenerator
- TestStyleTaxonomy
- BM25
- fetch-background.py
- color
- TestStyleTaxonomy
- compilerOptions
- TaskWorkspace.tsx
- argparse
- persist_design_system
- fontSize
- extract-colors.cjs
- cip/generate.py
- test_core_data_quality.py
- _palette_is_dark
- CatalogRefreshTest
- validate-asset.cjs
- TailwindConfigGenerator
- read_rows
- TestWebStackFreshness
- design-tokens-starter.json
- VoiceTutChunkedStream
- TestDomainDetection
- TestSearchDomains
- _check_font_catalog
- embed-tokens.cjs
- validate-tokens.cjs
- card
- inject-brand-context.cjs
- split_values
- primitive
- .test_node_check_parses_generated_config
- TestNativeDesktopStackFreshness
- livekit_worker.py
- sync-brand-to-tokens.cjs
- generate-tokens.cjs
- button
- submission_service.py
- EgyptianWhisperSTT
- TestLandingAndStackContract
- pytest
- orchestrator.py
- main.tsx
- input
- radius
- AgentService
- cip/core.py
- TestThresholdGate
- shadow
- render-html.py
- $type
- radius
- lg
- TestMetricMath
- TestTextLayoutRetrieval
- padding-y
- xl
- md
- none
- TestFixtureValidation
- format_ascii_box
- destructive
- destructive-foreground
- muted
- primary-foreground
- ring
- secondary-foreground
- interface
- tsconfig.json
- _check_font_catalog
- _filter_anti_patterns_for_mode
- TestTextLayoutDataContracts
- TestDiagnosticsContracts

## God Nodes (most connected - your core abstractions)
1. `transaction()` - 74 edges
2. `TailwindConfigGenerator` - 58 edges
3. `AgentServices` - 43 edges
4. `DesignSystemGenerator` - 35 edges
5. `TestTailwindConfigGenerator` - 35 edges
6. `ShadcnInstaller` - 34 edges
7. `verify()` - 28 edges
8. `GitHub` - 27 edges
9. `AgentRequest` - 26 edges
10. `TestShadcnInstaller` - 26 edges

## Surprising Connections (you probably didn't know these)
- `chat()` --uses--> `ChatInput`  [INFERRED]
  main.py → api/schemas.py
- `stream()` --uses--> `ChatInput`  [INFERRED]
  main.py → api/schemas.py
- `sessions()` --uses--> `SessionInput`  [INFERRED]
  main.py → api/schemas.py
- `submit_text()` --uses--> `TextSubmissionInput`  [INFERRED]
  main.py → api/schemas.py
- `submissions()` --uses--> `SubmissionInput`  [INFERRED]
  main.py → api/schemas.py

## Import Cycles
- None detected.

## Communities (125 total, 47 thin omitted)

### Community 0 - "main.py"
Cohesion: 0.10
Nodes (47): transaction(), agent_request(), authorized_submission(), chat(), companies(), delivery(), evaluation(), events() (+39 more)

### Community 1 - "os"
Cohesion: 0.20
Nodes (5): enhance_prompt(), generate_batch(), generate_logo(), load_env(), main()

### Community 2 - "pathlib"
Cohesion: 0.13
Nodes (3): format_output(), read_rows(), read_rows()

### Community 3 - "GitHub"
Cohesion: 0.08
Nodes (18): Settings, extract_snapshot(), parse_report(), Runner, import_project(), seed_projects(), main(), GitHub (+10 more)

### Community 4 - "Contract"
Cohesion: 0.28
Nodes (11): ChatInput, DeliveryInput, RegisterUserInput, SessionInput, SubmissionInput, TextSubmissionInput, UpdateUserPreferencesInput, VoiceInput (+3 more)

### Community 5 - "schema_v1.py"
Cohesion: 0.14
Nodes (19): Base, Company, Entity, Evaluation, Event, Message, PrivateArtifact, Project (+11 more)

### Community 6 - "test_database_integration.py"
Cohesion: 0.14
Nodes (30): Base, Company, Entity, Evaluation, Event, PrivateArtifact, Project, Requirement (+22 more)

### Community 7 - "tts_adapter.py"
Cohesion: 0.18
Nodes (4): _resolve_tts_python(), log_metrics(), log_trace(), summarize_latencies()

### Community 8 - "postgres"
Cohesion: 0.12
Nodes (15): POSTGRES_DB, POSTGRES_PASSWORD, POSTGRES_USER, interval, retries, test, environment, healthcheck (+7 more)

### Community 9 - "asyncio"
Cohesion: 0.17
Nodes (13): authenticated_user(), onboard(), default_registry(), engine(), run_onboarding(), main(), operation(), claim_job() (+5 more)

### Community 10 - "VoiceEngine"
Cohesion: 0.11
Nodes (6): test_conversation_bridge_rejects_invalid_role(), test_dynamic_workplace_room_parsing_and_isolation(), test_voice_engine_streaming_completion_and_truncation_detection(), ConversationBridge, parse_workplace_room(), VoiceEngine

### Community 11 - "re"
Cohesion: 0.17
Nodes (8): apply_color(), apply_viewbox_size(), extract_svgs(), generate_batch(), generate_icon(), generate_sizes(), load_env(), main()

### Community 12 - "ShadcnInstaller"
Cohesion: 0.05
Nodes (3): main(), ShadcnInstaller, TestShadcnInstaller

### Community 14 - "VoiceTutWorkerClient"
Cohesion: 0.18
Nodes (3): create_streaming_voicetut_tts(), VoiceTutTashkeelTTS, VoiceTutWorkerClient

### Community 15 - "validate_data.py"
Cohesion: 0.13
Nodes (25): _check_app_interface_contract(), _check_chart_contract(), _check_color_contract(), _check_core_data_contract(), _check_file(), _check_icon_contract(), _check_landing_claims(), _check_motion_contract() (+17 more)

### Community 16 - "scripts/core.py"
Cohesion: 0.06
Nodes (31): BM25, _contains_phrase(), detect_domain(), _domain_keywords(), _exact_match_diagnostic(), _exact_row_identity(), _exact_stack_identifier(), _file_signature() (+23 more)

### Community 24 - "gray"
Cohesion: 0.05
Nodes (53): $type, $value, $type, $value, $type, $value, $type, $value (+45 more)

### Community 35 - "slide_search_core.py"
Cohesion: 0.08
Nodes (17): format_context(), format_result(), main(), BM25, calculate_pattern_break(), detect_domain(), get_background_config(), get_color_for_emotion() (+9 more)

### Community 36 - "spacing"
Cohesion: 0.06
Nodes (34): $type, $value, $type, $value, $type, $value, $type, $value (+26 more)

### Community 37 - "types/api.ts"
Cohesion: 0.11
Nodes (33): WorkflowPipelineProps, WorkspaceContext, WorkspaceContextValue, WorkspaceProvider(), ApiError, getStoredSessionId(), getStoredToken(), requestJson() (+25 more)

### Community 38 - "html-token-validator.py"
Cohesion: 0.13
Nodes (12): get_context(), is_allowed_exception(), is_allowed_rgba(), is_inside_block(), load_css_variables(), main(), print_result(), print_summary() (+4 more)

### Community 39 - "WorkspaceShell.tsx"
Cohesion: 0.25
Nodes (13): AgentAvatar(), AgentAvatarProps, ROLE_ICON, NAV_ITEMS, WorkspaceShell(), AGENT_DIRECTORY, AGENT_ROLES, AgentIdentity (+5 more)

### Community 40 - "logo/core.py"
Cohesion: 0.12
Nodes (6): BM25, detect_domain(), _load_csv(), search(), search_all(), _search_csv()

### Community 42 - "package.json"
Cohesion: 0.05
Nodes (50): dependencies, clsx@^2.1.1, livekit-client@^2.9.1, lucide-react@^0.475.0, motion@^12.4.7, react@^19.0.0, react-dom@^19.0.0, react-markdown@^10.0.0 (+42 more)

### Community 43 - "AgentServices"
Cohesion: 0.05
Nodes (43): run(), stream(), run(), stream(), run(), stream(), run(), stream() (+35 more)

### Community 44 - "generate-slide.py"
Cohesion: 0.12
Nodes (11): _e(), generate_chart_slide(), generate_cta_slide(), generate_deck(), generate_metrics_slide(), generate_problem_slide(), generate_solution_slide(), generate_testimonial_slide() (+3 more)

### Community 46 - "TestStyleTaxonomy"
Cohesion: 0.21
Nodes (4): _query_wants_dark(), _resolve_color_mode(), _style_is_dark_primary(), TestModeResolution

### Community 47 - "BM25"
Cohesion: 0.11
Nodes (3): BM25, TestBm25CoreBehavior, TestTokenizer

### Community 48 - "fetch-background.py"
Cohesion: 0.16
Nodes (9): generate_css_for_background(), get_background_image(), get_curated_images(), get_overlay_css(), get_pexels_search_url(), load_backgrounds_config(), load_brand_colors(), main() (+1 more)

### Community 49 - "color"
Cohesion: 0.11
Nodes (19): $type, $value, background, foreground, muted-foreground, primary, primary-hover, secondary (+11 more)

### Community 51 - "compilerOptions"
Cohesion: 0.11
Nodes (18): compilerOptions, allowImportingTsExtensions, isolatedModules, jsx, lib, module, moduleDetection, moduleResolution (+10 more)

### Community 52 - "TaskWorkspace.tsx"
Cohesion: 0.18
Nodes (23): ChatPage(), ProfilePage(), Assessment(), numberFmt, dateTimeFmt, PerformancePage(), Badge(), EmptySession() (+15 more)

### Community 53 - "argparse"
Cohesion: 0.09
Nodes (11): format_brief(), format_results(), main(), format_output(), generate_design_brief(), main(), apply_decision_rules(), _object_without_duplicates() (+3 more)

### Community 54 - "persist_design_system"
Cohesion: 0.13
Nodes (7): _detect_page_type(), format_master_md(), format_page_override_md(), _generate_intelligent_overrides(), persist_design_system(), safe_slug(), _write_persisted_file()

### Community 55 - "fontSize"
Cohesion: 0.12
Nodes (16): $type, $value, $type, $value, $type, $value, $type, $value (+8 more)

### Community 57 - "extract-colors.cjs"
Cohesion: 0.20
Nodes (11): calculateCompliance(), colorDistance(), displayPalette(), extractHexColors(), findNearestBrandColor(), fs, generateImageMagickCommand(), hexToRgb() (+3 more)

### Community 58 - "cip/generate.py"
Cohesion: 0.21
Nodes (7): build_cip_prompt(), check_logo_required(), generate_cip_set(), generate_with_nano_banana(), load_env(), load_logo_image(), main()

### Community 59 - "test_core_data_quality.py"
Cohesion: 0.15
Nodes (10): read_rows(), TestAccessibilityGuidance, TestChartsTypographyAndIcons, TestCurrentReactGuidance, TestSemanticColors, _check_typography_contract(), _configured_font_names(), _declared_weights() (+2 more)

### Community 60 - "_palette_is_dark"
Cohesion: 0.11
Nodes (8): _contrast_ratio(), _derive_dark_palette(), _palette_is_dark(), _relative_luminance(), _select_palette_for_mode(), TestEndToEndCoherence, TestLuminance, TestPaletteSelection

### Community 62 - "validate-asset.cjs"
Cohesion: 0.25
Nodes (13): checkManifest(), formatBytes(), formatOutput(), fs, main(), parseFilename(), path, RULES (+5 more)

### Community 64 - "read_rows"
Cohesion: 0.16
Nodes (3): _resolve_dial(), read_rows(), TestReasoningContract

### Community 66 - "design-tokens-starter.json"
Cohesion: 0.15
Nodes (12): component, $type, $value, dark, semantic, $schema, $type, $value (+4 more)

### Community 70 - "_check_font_catalog"
Cohesion: 0.32
Nodes (8): _catalog_date(), _check_catalog_contract(), _check_catalog_summary(), _check_font_catalog(), _check_phosphor_catalog(), _imported_weights(), _load_catalog_json(), _valid_google_fonts_exclusion_source()

### Community 71 - "embed-tokens.cjs"
Cohesion: 0.17
Nodes (8): args, fs, minimal, MINIMAL_TOKENS, path, projectRoot, tokensPath, wrapStyle

### Community 72 - "validate-tokens.cjs"
Cohesion: 0.24
Nodes (11): extensions, formatReport(), fs, getFiles(), main(), parseArgs(), path, patterns (+3 more)

### Community 73 - "card"
Cohesion: 0.20
Nodes (12): $type, $value, bg, bg, padding, shadow, card, bg (+4 more)

### Community 74 - "inject-brand-context.cjs"
Cohesion: 0.31
Nodes (10): extractColorsFromTable(), extractCoreAttributes(), extractHexColors(), extractImageStyle(), extractTypography(), extractVoice(), fs, generatePromptAddition() (+2 more)

### Community 75 - "split_values"
Cohesion: 0.47
Nodes (3): split_values(), style_identities(), TestStyleIdentityContract

### Community 76 - "primitive"
Cohesion: 0.18
Nodes (11): fast, normal, slow, $type, $value, $type, $value, primitive (+3 more)

### Community 79 - "livekit_worker.py"
Cohesion: 0.11
Nodes (3): TurnTracker, entrypoint(), WorkplaceVoiceAgent

### Community 80 - "sync-brand-to-tokens.cjs"
Cohesion: 0.29
Nodes (8): adjustBrightness(), { execFileSync }, extractColorsFromMarkdown(), fs, generateColorScale(), main(), path, updateDesignTokens()

### Community 81 - "generate-tokens.cjs"
Cohesion: 0.36
Nodes (9): flattenTokens(), fs, generateCSS(), generateTailwind(), main(), parseArgs(), path, resolveReference() (+1 more)

### Community 82 - "button"
Cohesion: 0.20
Nodes (10): fg, font-size, hover-bg, button, $type, $value, $type, $value (+2 more)

### Community 85 - "submission_service.py"
Cohesion: 0.23
Nodes (12): settings(), now(), submit_pdf(), create_pdf_submission(), create_revision(), create_text_submission(), _enqueue_submission_event(), get_submission_content() (+4 more)

### Community 88 - "pytest"
Cohesion: 0.10
Nodes (8): test_sync_parses_bundled_starter_template(), main(), _run(), test_flags_hardcoded_hex_sharing_line_with_token(), test_token_only_line_reports_no_violation(), main(), main(), run_snapshot()

### Community 89 - "orchestrator.py"
Cohesion: 0.26
Nodes (11): submission_graph(), load(), qa(), senior(), transition(), workflow_agent(), completion_allowed(), validate_task_transition() (+3 more)

### Community 90 - "main.tsx"
Cohesion: 0.17
Nodes (11): react-router-dom@^7.2.0, OnboardingPage(), ProjectCatalogPage(), App(), Chat, client, Performance, Profile (+3 more)

### Community 91 - "input"
Cohesion: 0.29
Nodes (8): padding-x, input, $type, $value, focus-ring, padding-x, $type, $value

### Community 92 - "radius"
Cohesion: 0.29
Nodes (8): $type, $value, $type, $value, radius, default, full, default

### Community 94 - "AgentService"
Cohesion: 0.29
Nodes (6): direct_graph(), Message, generate(), generate(), AgentService, fingerprint()

### Community 95 - "cip/core.py"
Cohesion: 0.20
Nodes (6): detect_domain(), get_cip_brief(), _load_csv(), search(), search_all(), _search_csv()

### Community 98 - "shadow"
Cohesion: 0.47
Nodes (6): sm, shadow, sm, sm, $type, $value

### Community 100 - "render-html.py"
Cohesion: 0.29
Nodes (4): generate_html(), get_deliverable_info(), get_image_base64(), main()

### Community 101 - "$type"
Cohesion: 0.60
Nodes (5): $type, $value, border, border, border

### Community 102 - "radius"
Cohesion: 0.60
Nodes (5): radius, radius, radius, $type, $value

### Community 103 - "lg"
Cohesion: 0.60
Nodes (5): lg, $type, $value, lg, lg

### Community 106 - "padding-y"
Cohesion: 0.67
Nodes (4): padding-y, padding-y, $type, $value

### Community 107 - "xl"
Cohesion: 0.67
Nodes (4): xl, xl, $type, $value

### Community 108 - "md"
Cohesion: 0.67
Nodes (4): $type, $value, md, md

### Community 109 - "none"
Cohesion: 0.67
Nodes (4): $type, $value, none, none

### Community 112 - "format_ascii_box"
Cohesion: 0.12
Nodes (7): ansi_ljust(), format_ascii_box(), format_markdown(), generate_design_system(), hex_to_ansi(), section_header(), TestPersistence

### Community 113 - "destructive"
Cohesion: 0.67
Nodes (3): destructive, $type, $value

### Community 114 - "destructive-foreground"
Cohesion: 0.67
Nodes (3): destructive-foreground, $type, $value

### Community 115 - "muted"
Cohesion: 0.67
Nodes (3): muted, $type, $value

### Community 116 - "primary-foreground"
Cohesion: 0.67
Nodes (3): primary-foreground, $type, $value

### Community 117 - "ring"
Cohesion: 0.67
Nodes (3): ring, $type, $value

### Community 118 - "secondary-foreground"
Cohesion: 0.67
Nodes (3): secondary-foreground, $type, $value

### Community 119 - "interface"
Cohesion: 0.29
Nodes (6): interface, default_prompt, display_name, icon_large, icon_small, short_description

## Knowledge Gaps
- **1 isolated node(s):** `workplace-simulator`
  These have ≤1 connection - possible missing edges. (Counts symbols only; 704 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **47 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `TailwindConfigGenerator` connect `TailwindConfigGenerator` to `.add_plugins`, `.recommend_plugins`, `.test_node_check_parses_generated_config`, `TestTailwindConfigGenerator`, `._base_config`, `.test_full_configuration_typescript`, `argparse`, `.generate_config_string`, `pytest`, `.add_colors`?**
  _High betweenness centrality (0.039) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `TailwindConfigGenerator` (e.g. with `TestGeneratedConfigIsValidJs` and `TestTailwindConfigGenerator`) actually correct?**
  _`TailwindConfigGenerator` has 2 INFERRED edges - model-reasoned connections that need verification._
- **What connects `workplace-simulator` to the rest of the system?**
  _1 weakly-connected nodes found - possible missing edges._
- **Should `main.py` be split into smaller, more focused modules?**
  _Cohesion score 0.09728622631848438 - nodes in this community are weakly interconnected._
- **Why does `ShadcnInstaller` connect `ShadcnInstaller` to `pytest`?**
  _High betweenness centrality (0.024) - this node is a cross-community bridge._
- **Are the 20 inferred relationships involving `AgentServices` (e.g. with `run()` and `stream()`) actually correct?**
  _`AgentServices` has 20 INFERRED edges - model-reasoned connections that need verification._
- **Should `pathlib` be split into smaller, more focused modules?**
  _Cohesion score 0.12834224598930483 - nodes in this community are weakly interconnected._