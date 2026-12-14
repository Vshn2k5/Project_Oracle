# Project Oracle

Project Oracle is a neuro-symbolic, GraphRAG-based decision-support system for urban flood preparedness and infrastructure planning. It brings flood risk, infrastructure, budget, policy, mitigation, and evidence-based decision support into one workspace.

## Features

- Responsive sign-in experience with project branding
- Backend authentication and session handling
- Protected dashboard and workspace routes
- Dashboard metrics, query submission, and graph data loaded from the backend API

## Technology

React, TypeScript, Vite, Tailwind CSS, React Hook Form, Zod, and Lucide icons.

## Run Locally

Use Node.js and npm, then install dependencies and start the Vite development server:

```sh
npm install
npm run dev
```

Other project checks:

```sh
npm run build
npm run lint
```

## Authentication

Local preview authentication is enabled by default so the frontend can be explored before the authentication backend is available. Preview credentials are not verified and do not grant access to backend data. Ask Oracle identifies preview mode and disables question analysis instead of showing sample results. To use the FastAPI authentication and query services, create a local `.env.local` file:

```dotenv
VITE_USE_MOCK_AUTH=false
VITE_API_BASE_URL=http://localhost:8000/api
```

Restart the Vite development server after changing environment settings. Setting `VITE_USE_MOCK_AUTH=true` enables local preview login. Never use preview authentication for production or enter real credentials while it is enabled.

The frontend sends login requests to `POST /v1/auth/login` under the configured API base URL. The query API uses that same base URL (default `http://localhost:8000/api`) and sends the session bearer token.

## Backend data

The dashboard requests `GET /dashboard` and renders only the values returned by that endpoint. Empty arrays and missing optional activity or flood-map data render as empty states; no sample metrics, activity, or map layers are inserted into the page. The optional `recentActivity` field is an array of `{ id, label, detail, occurredAt }` objects. To display a flood map, return `floodRisk: { mapImageUrl, description? }`.

The Knowledge Graph page requests `GET /graph`. It expects a response shaped like:

```json
{
  "entities": [{ "id": "entity-1", "label": "River Corridor", "type": "Location" }],
  "relationships": [{ "id": "relationship-1", "source": "entity-1", "target": "entity-2", "type": "AFFECTS" }]
}
```

Both arrays may be empty until graph data is available. Invalid graph responses are reported in the interface rather than silently replaced with example data.

Ask Oracle submits questions to `POST /query` as `{ "question": "..." }`. The endpoint may return a complete `QuerySummary` immediately, or an acknowledgement shaped as `{ "queryId": "...", "status": "submitted" }`; for the acknowledgement form, the frontend retrieves the result from `GET /query/{queryId}`. The result contract is defined by `QuerySummary` in `src/types/query.ts`, including the verification status and optional synthesis, recommendation, specialist analyses, evidence sources, and related entities. The UI only displays analysis and source details returned by the backend; it does not invent progress, evidence, graph traces, or recommendations. Backend request failures are shown to the user and are not silently replaced with sample output.

When `VITE_USE_MOCK_AUTH=true` (the local preview default), Ask Oracle clearly identifies preview mode and disables question analysis; it does not return sample results. For real backend requests, set `VITE_USE_MOCK_AUTH=false`, configure `VITE_API_BASE_URL`, and restart Vite. The frontend sends the saved bearer token with query requests. Ensure the backend implements the authentication and query endpoints and response shapes above, and allows the frontend origin in its CORS configuration. A configured URL does not confirm the backend is reachable; submit a question with the backend running to verify connectivity.

The Documents workspace uses clearly labelled development sample data by default (`VITE_USE_MOCK_DATA=true`). Set it to `false` and restart Vite to use the FastAPI document service. The frontend expects `GET /documents`, `GET /documents/{documentId}`, `GET /documents/{documentId}/content`, `GET /documents/{documentId}/pages/{page}`, `GET /documents/{documentId}/entities`, `GET /documents/{documentId}/relationships`, `GET /documents/{documentId}/analyses`, `GET /documents/{documentId}/trace`, `GET /documents/{documentId}/status`, and `POST /documents/upload`. Original file download uses `GET /documents/{documentId}/download`. The library metadata editor sends `PATCH /documents/{documentId}` with `{ "title", "type", "category", "source", "year" }` and expects the updated document object in the response; delete sends `DELETE /documents/{documentId}` and expects a successful 2xx response. These write routes must be implemented and authorized by the backend for editing/deletion to work. Response types are defined in `src/types/documents.ts`. Provide the actual PDF URL or page text from the backend; no source document, extracted text, entities, analysis use, or provenance is fabricated in backend mode. Mock examples are illustrative development data only; document edits/deletions are disabled there rather than simulated.

Environment variables prefixed with `VITE_` are included in client-side code, so never put secrets in them.

## Routes

- `/` - Sign-in page
- `/dashboard` - Authenticated workspace dashboard
- `/ask` - Backend-connected question submission and decision workflow
- `/graph` - Backend-connected knowledge graph
- `/documents` - Searchable Oracle document library with a selected-document preview, metadata editing, and deletion
- `/documents/:documentId` - Document reader with optional extraction/provenance panel
- `/history`, `/settings` - Authenticated workspace sections

The History and Settings workspace sections are currently placeholders. Production use requires a real identity provider and server-side authorization.

## Project Assets

- `public/oracle-logo.png` - Project logo
- `public/images/oracle-login-bg.png` - Login background image
