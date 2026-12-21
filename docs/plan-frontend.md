# Plan: Frontend (React + Vite + TypeScript)

## Goal and scope
A chat interface where analysts ask questions, see structured answers, and inspect the agent's reasoning and data sources. A small hub dashboard shows scores and alerts.
**Out:** i18n, offline mode, real user management.
**Added later:** demo login (analyst/admin roles), Risk Map page, admin Dashboard / FinOps / Evals pages, light+dark themes (Tailwind v4, Recharts, d3-geo).

## Components / files (`frontend/src`)
- `api/client.ts` — typed fetch wrapper; `api/types.ts` — types generated from backend OpenAPI.
- `pages/ChatPage.tsx`, `pages/RiskMapPage.tsx`, `pages/LoginPage.tsx`, `pages/admin/{Dashboard,FinOps,Evals}Page.tsx`.
- `components/`: `MessageList`, `MessageBubble`, `AnswerCard` (answer text, ranking table, confidence badge, assumptions & limitations), `ReasoningPanel` (collapsible: steps, tool inputs/outputs, provider, latency, tokens, sources), `SessionSidebar`, `SuggestedQuestions`, `ChatInput`, `ScoreHistoryChart`, `AlertsList`, `VoiceButton` (last).
- `hooks/useChat.ts` (session state, streaming), `hooks/useSessions.ts`.
- `Dockerfile` (build + nginx serving, proxy `/api` to backend), `vite.config.ts` dev proxy.

## Contracts with backend
- `POST /api/chat` -> plain JSON `{session_id, trace_id, response, steps, provider_used}`; `response` is `AgentResponse` (answer, ranking, evidence, confidence, assumptions, limitations, follow_ups). Steps feed the reasoning panel directly.
- `GET /api/sessions`, `/api/sessions/{id}/messages` — restore conversation after reload/restart.
- `GET /api/traces/{trace_id}` — load the reasoning panel for past messages.
- `GET /api/hubs`, `/api/hubs/{id}/scores`, `/api/alerts` — dashboard.
Session id is kept in localStorage and sent with each message.

## UX notes
- While waiting, show a typing indicator; the reasoning panel is filled from the returned `steps`.
- Confidence badge (low/medium/high) and a visible "Assumptions & limitations" section on every answer.
- Suggested questions = the four example questions + `follow_ups` from the last response.
- Errors shown inline with trace id for debugging.

## Implementation tasks
1. Vite + TS scaffold, lint, dev proxy.
2. Types from OpenAPI; API client.
3. `useChat` (request/response).
4. Chat page: input, message list, session sidebar, history restore.
5. AnswerCard with ranking table + badges.
6. ReasoningPanel from returned steps / traces endpoint.
7. Hubs dashboard with score history chart and alerts list.
8. Dockerfile + compose wiring.
9. **Last, optional:** voice — Web Speech API `SpeechRecognition` for input (feature-detected, hidden if unsupported), optional `speechSynthesis` to read the answer.

## Testing
Vitest for the API client and `useChat` reducer; component tests for AnswerCard; manual smoke test against running compose stack (the four example questions + a follow-up).

## Risks and open questions
- Web Speech API works mainly in Chromium; document the limit.
- Keep UI small; do not over-invest in styling.
- Voice decided: Web Speech API only; hide the mic button when unsupported; built last.
