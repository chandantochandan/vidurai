# Vidurai Cloudflare Pages Deployment Guide

Both public sites deploy cleanly as static bundles on **Cloudflare Pages** from this monorepo.

## 1. Main Site — `vidurai.ai` (`website/`, Next.js 14 Static Export)

| Setting | Value |
| :--- | :--- |
| **Root directory** | `website` |
| **Build command** | `npm run build` |
| **Build output directory** | `out` |
| **Node.js version** | `20` (or `>=18.17`) |
| **Custom domain** | `vidurai.ai` (and optional `www.vidurai.ai` redirect) |

Notes:
- `website/next.config.js` sets `output: 'export'`, `images: { unoptimized: true }`, and `trailingSlash: true` for clean static routing (`/`, `/changelog/`, `/pricing/`).
- `website/public/_headers` applies `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `Referrer-Policy: strict-origin-when-cross-origin`.

## 2. Documentation — `docs.vidurai.ai` (`docs/`, Docusaurus 3.9.2)

| Setting | Value |
| :--- | :--- |
| **Root directory** | `docs` |
| **Build command** | `npm run build` |
| **Build output directory** | `build` |
| **Node.js version** | `20` (`engines.node: ">=20.0"` in `docs/package.json`) |
| **Custom domain** | `docs.vidurai.ai` |

Notes:
- `docs/docusaurus.config.ts` sets `url: 'https://docs.vidurai.ai'` and `baseUrl: '/'` with `onBrokenLinks: 'throw'`. No GitHub-Pages-only settings block Cloudflare Pages root serving.

## Go-Live Options

### Option A (Recommended): GitHub-Linked Cloudflare Pages
1. Push `main` to GitHub after reviewing all local commits.
2. In Cloudflare Dashboard → **Workers & Pages → Create → Pages → Connect to Git**, create two projects pointing to `chandantochandan/vidurai` using the exact tables above.
3. Attach `vidurai.ai` and `docs.vidurai.ai` custom domains; future pushes to `main` auto-deploy both sites with preview deployments on PRs.

### Option B: Direct Upload via `wrangler`
```bash
# Main site
cd website && npm ci && npm run build && npx wrangler pages deploy out --project-name vidurai-site

# Docs site
cd docs && npm ci && npm run build && npx wrangler pages deploy build --project-name vidurai-docs
```
