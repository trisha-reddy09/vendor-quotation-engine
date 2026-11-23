# Testing (Sprint 14)

| Layer | Tool | Where | Count |
|---|---|---|---|
| Unit: ranking, normaliser, PDF extractor | PyTest | `backend/tests/test_ranking.py`, `test_normalizer.py`, `test_pdf_extractor.py` | 39 |
| API integration (real PostgreSQL) | PyTest + FastAPI TestClient | `backend/tests/test_api_*.py` | 51 |
| Frontend units and components | Jest + Testing Library | `frontend/dashboard/__tests__/` | 52 |
| Browser end-to-end | PyTest + Playwright (Edge) | `backend/tests/e2e/` | 6 |

## Backend

    cd backend
    python -m pip install -r requirements-dev.txt
    python -m pytest                    # unit + API tests
    python -m pytest --cov=app          # with coverage (85%)

The API tests never touch the development data: `tests/conftest.py` drops and
re-creates `<your database>_test`, applies every migration, loads the seed data
into tenant 1 and creates one test user per role.

## Frontend

    cd frontend/dashboard
    npm test                 # 52 tests
    npm run test:coverage

## End-to-end (needs both servers running and the demo users)

    cd backend
    $env:E2E = "1"; python -m pytest tests/e2e -v

## Bugs the tests found
* Duplicate GSTIN returned **500** (unhandled `IntegrityError`) -> explicit 409 check + global handler.
* `GET /extraction/{id}` did not return `saved_by`.
* Pydantic v1-style `class Config` deprecation warnings -> `ConfigDict`.
