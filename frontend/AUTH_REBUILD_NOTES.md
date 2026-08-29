# SMEGROW Authentication Rebuild

The authentication UI has been rebuilt as a single full-screen glass system.

## Active authentication files
- `src/features/auth/page.js` — authentication page structure and all onboarding views
- `public/assets/css/auth.css` — the only authentication stylesheet
- `public/legacy/js/auth.js` — authentication behaviour/API integration
- `src/components/LegacyFeatureHost.jsx` — legacy script loader/cache version

## Removed obsolete authentication CSS
- `auth-2026.css`
- `auth-business-split-glass.css`
- `auth-clean-rebuild.css`
- `auth-flow.css`
- `auth-fullscreen-clean.css`
- `auth-fullscreen-v6.css`
- `auth-glass-2026.css`
- `auth-redesign.css`

## Removed unused authentication scripts
- `auth-opaque.js`
- `login.js`

## Business selection security
Initial business selection uses the opaque `switch_ref` only:

```json
{ "switch_ref": "sw_..." }
```

The authentication frontend does not submit `business_user_id` for business selection.

## Run
Create/restore your `.env` locally, then:

```powershell
npm install
npm run dev
```

Frontend: `http://localhost:5500`
