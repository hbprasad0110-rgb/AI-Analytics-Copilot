# React frontend

Install dependencies with `npm ci`, then run `npm run dev`. The development server
proxies `/api` to `http://127.0.0.1:8000`. Set `VITE_API_URL` at build time when
the API is hosted elsewhere, and configure the API's CORS origins accordingly.

Run `npm test` for component and workflow tests and `npm run build` for the
production bundle. CI runs both checks.

## Structure

- `src/api/client.js` centralizes API requests, error handling and page endpoints.
- `src/hooks/usePageData.js` owns page loading and cancels stale requests.
- `src/features/data-sources/` implements database and upload workflows.
- `src/features/admin/` contains the administration view.
- `src/test/` covers user workflows with mocked HTTP responses.

The frontend currently depends on the backend's authentication, query safety,
tenant isolation and upload-session implementation. It is not production-ready
until those backend concerns are resolved and the React authentication flow and
live end-to-end tests are implemented.
