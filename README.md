# Ticket3D
3D interactive ticket booking platform.

## Development
Copy `.env.example` to `.env`, replace secrets, then run `docker compose up --build`. Frontend: `npm install` and `npm run dev`. Geometry tests: `npm test`.

## Status
120-seat cinema prototype, React Three Fiber, Django REST API, PostgreSQL, seat holds, demo OTP/JWT, simulated payments, QR tickets and Telegram event catalog. Live SMS/payment providers, private Telegram ticket delivery, frontend checkout integration and production testing remain unfinished. Never deploy demo mode publicly.
