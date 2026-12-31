# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Personal portfolio website for Om Surve built with Next.js 16 (Pages Router, static export). The site showcases work projects, experience, blog posts, and a resume. Based on a React portfolio template with custom modifications. Live at https://asach.co/

## Development Commands

```bash
pnpm install      # pnpm only (pnpm-lock.yaml); no npm/yarn lockfiles
pnpm dev          # development server
pnpm build        # next build with output: 'export' -> static site in out/
pnpm lint         # eslint . (flat config in eslint.config.mjs)
```

## Architecture

### Data-Driven Content

Portfolio content is centrally managed in `data/portfolio.json`, which contains:
- Personal info (name, taglines, contact)
- Projects list with images and URLs
- Services/experience items
- Social media links
- Resume data (experiences, education, skills, achievements)
- Feature flags (`showBlog`, `showResume`, `darkMode`)

### Pages Structure

- `/` (pages/index.js) - Scroll-driven journey (`components/Journey`): Om on a meadow, right of centre with the hero copy on the left (`components/HeroCopy`; top bar `components/JourneyNav`) → his eye → Earth from orbit → solar system → nearby stars → a lensed black hole (raymarched Schwarzschild disc, `scenes/blackhole.js`) → a supernova (`scenes/supernova.js`) → a pulsar with sweeping beams and pulse rings (`scenes/pulsar.js`) → Milky Way → Local Group → cosmic web/observable universe → back through the eye to the meadow. One fixed WebGL canvas; a 21-viewport spacer provides the scroll range. Each stage is a three.js scene in `components/Journey/scenes/`, rendered to HDR targets and cross-faded in `components/Journey/index.js` (stage windows in `STAGES`). Textures live in `public/space/` (see `public/space/CREDITS.md`); Om is built procedurally from three.js primitives in `scenes/character.js` (no model file) and staged on the meadow in `scenes/hero.js`. If `public/models/om.glb` exists it replaces the placeholder (Mixamo rigs supported; build it with `blender -b -P scripts/mixamo-to-glb.py -- idle.fbx waving.fbx -o public/models/om.glb`, then meshopt-compress it with the gltf-transform steps in that script's docstring). `?debug` exposes `window.__journey` (incl. the renderer, for profiling), `?hour=18.3` previews a time of day. Performance rules for the journey: scroll progress is written to the DOM from the render loop (no React state per frame); the pixel ratio adapts down only while frames run long; nothing is drawn while the footer covers the screen; additive haze layers are drawn from every n-th particle at n× brightness (they piled tens of millions of blended pixels onto a few hundred and dropped the supernova and cosmic-web stages to 9–25 fps), and anything fully faded is set invisible rather than drawn at alpha 0. `.claude/launch.json` "static" serves `out/` on :3013 for profiling the production build. The composite pass (`index.js`) adds an HDR bloom mip chain (only pixels above ~1.0 linear glow; a scene can scale it with a `bloom` property) and a final dither, so bright things should be emitted as real HDR values rather than faked with big additive sprites. The supernova's gas is one raymarched filament volume (`makeRemnant`), not sprite haze. `public/models/om.glb` is Mixamo's Remy reshaped into Om by `scripts/om-likeness.py` (Blender: slimmer head and build, repainted face, hair built from cards, normal maps on), unpacked and packed around it by `scripts/avatar.mjs`; the input is the pre-likeness om.glb from git (commit 6cc17fc), so do not run it on its own output. Large space textures are WebP with smaller files for phones (`tier`). The journey container is `100lvh` tall so a phone's address bar never resizes the canvas; `hero.js` reshades it per mesh (skin sheen, clear-coat eyes, alpha-to-coverage hair).
- `/blogs` (pages/blogs.js) - Writing index on the Ayu palette, listing `writing` from portfolio.json (newest first) with each post's `cover.jpg`; the nav's blogs icon links here
- `/blog` (pages/blog/index.js) - Blog listing page (only shown if `showBlog: true` in portfolio.json)
- `/blog/[slug]` (pages/blog/[slug].js) - Individual blog post pages
- `/edit` (pages/edit.js) - Development-only page for editing portfolio data via UI

### Blog System

- Blog posts are stored as Markdown files with frontmatter in `_posts/` directory
- Posts use gray-matter for parsing frontmatter (title, date, image, preview, author)
- Blog functions (`getAllPosts`, `getPostBySlug`) are in `utils/api.js`
- Markdown is converted to HTML using `remark` and `remark-html` (see `utils/markdownToHtml.js`)

### Component Architecture

Key reusable components in `components/`:
- `SiteFooter` - Footer on `/` and `/blogs`: Ayu's finalised "F5a · Dusk hills" footer (ayu-app-website `design/new-website/HEADER-FOOTER-SPEC.md`) adapted for Om — Dark Orange sky, coral hills rolling in three bands (`public/footer/*.webp`, loaded only when the footer is near, animated only while on screen), link columns and a giant "Om Surve" wordmark sinking behind the front hills. On `/` the closing meadow turns into this same dusk whatever the hour (`EMBER` in `scenes/hero.js`), and `--dark` is the exact top tone of the hill images, so scene and footer meet without a seam. `id="end"` is the hero's "More about me" target; the top bar turns solid once it reaches the bar
- `Header` - Navigation with scroll handlers for work/about sections
- `WorkCard` - Project card with image, title, description
- `ServiceCard` - Experience/service card
- `ProjectResume` - Resume experience item with dates, position, bullets
- `Cursor` - Custom cursor component using `custom-cursor-react`
- `Socials` - Social media links from portfolio.json
- `Footer` - Site footer
- `BlogEditor` - Development-only editor for blog posts

### Animations

GSAP animations are centralized in `animations/index.js`:
- `stagger()` function provides consistent entrance animations across pages
- Used for text reveals and element entrance effects

### Styling

- Tailwind CSS with custom configuration in `tailwind.config.js`
- Custom breakpoints: mob (375px), tablet (768px), laptop (1024px), desktop (1280px), laptopl (1440px)
- Dark mode support via `next-themes` (class-based strategy)
- Global styles in `styles/globals.css`

### Development-Only Features

Several features only work in `NODE_ENV === "development"`:
- Edit Data button on homepage (links to `/edit`)
- Edit Resume button on resume page
- Blog post create/delete functionality
- API route `/api/portfolio` for updating portfolio.json
- API routes `/api/blog` and `/api/blog/edit` for blog CRUD operations

### Deployment

Configured for Netlify deployment:
- `netlify.toml`: build command `pnpm run build`, publish `out/` (Next.js static export), Node 22
- `out/` is a build artifact and is gitignored
- `/resume` redirects (in `netlify.toml`) to `public/resume/Om-Surve-Resume.pdf`; replace that file to update it. The site's own Resume links still use `/om-surve-resume.pdf`
- Standalone static pages (e.g. interactive blog posts) live in `public/blog/<slug>/index.html` and are copied as-is into `out/`. `next dev` doesn't serve directory indexes, so `next.config.js` rewrites `/blog/<slug>/` to its `index.html` in dev only (and drops `output: 'export'` there, since the two can't coexist). Add new posts to `writing` in portfolio.json, `public/sitemap.xml` and `public/llms.txt`

## Important Notes

- To update portfolio content, modify `data/portfolio.json`
- Blog posts must be added to `_posts/` directory as `.md` files with proper frontmatter
- The `react-portfolio-template-main/` directory appears to be the original template source - main code is in root
- Blog and resume features can be toggled via `showBlog` and `showResume` flags in portfolio.json
