from __future__ import annotations

from app.main import app

paths = sorted(
    r.path for r in app.routes
    if "analytics/explain" in getattr(r, "path", "")
)

print("Registered AI Explanation routes:")
for path in paths:
    print(" -", path)

required = {
    "/api/analytics/explain/status",
    "/api/analytics/explain/{domain}",
}

missing = sorted(required.difference(paths))
if missing:
    raise SystemExit("MISSING: " + ", ".join(missing))

print("\nOK: AI Explanation routes are registered.")
