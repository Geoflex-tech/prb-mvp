# Architecture (MVP)

Phone → USSD/IVR/SMS aggregator → Backend API → Postgres
                                        ↓
                                  Manual price entry
                                  (admin form)

## Stack
- Backend: <Django / FastAPI>
- DB: Postgres
- Aggregator: <Africa's Talking / Termii>
- Hosting: <VPS, Nigerian region preferred>

## Sync / offline
Not applicable in MVP (no hub, no agent app yet).

## Data
- Users: phone number + language + community (minimal)
- Consent: recorded via USSD confirmation
- No health data in MVP