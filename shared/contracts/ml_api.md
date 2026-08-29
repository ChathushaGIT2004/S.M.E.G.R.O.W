# ML Service Contract

Backend -> ML: HTTP JSON only.
ML -> Backend internal data API: HTTP JSON only.
Frontend never calls ML directly.

Default ports:
- Frontend: 5500 (legacy static frontend)
- Backend: 8000
- ML Service: 8001
