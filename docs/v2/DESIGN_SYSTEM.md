# AURORA — Design System Specification

## 1. Brand Identity
- **Product Name:** AURORA
- **Tagline:** *Your data. Understood by AI.*
- **Brand Statement:** *Transform complex business data into actionable, evidence-backed intelligence.*
- **Principles:** *Secure. Intelligent. Explainable.*
- **Logo Asset:** [AuroraLogo.tsx](file:///c:/Users/Praneet/OneDrive/Desktop/Documents/Aurora/Aurora/frontend/src/components/AuroraLogo.tsx) & [favicon.svg](file:///c:/Users/Praneet/OneDrive/Desktop/Documents/Aurora/Aurora/frontend/public/favicon.svg) — 3-triangle geometric mountain mark (`blue` variant on light surfaces, `white` variant on blue branding panels).

## 2. Color Tokens (`frontend/src/index.css`)
- **Brand Deep Blue:** `#082B80` (`--aurora-deep-blue`)
- **Primary Blue:** `#2563EB` (`--aurora-primary`) | Hover: `#1D4ED8` (`--aurora-primary-hover`)
- **Sky Blue:** `#38BDF8` (`--aurora-sky`)
- **Soft Blue Surface:** `#EFF6FF` (`--aurora-soft-blue`)
- **Application Background:** `#F8FAFC` (`--bg-primary`) | Surface: `#FFFFFF` (`--bg-card`)
- **Primary Text:** `#101828` | Secondary: `#64748B` | Muted: `#94A3B8`
- **Border:** `#E2E8F0`
- **Semantic States:** Success `#16A34A`, Warning `#D97706`, Error `#DC2626`

## 3. Typography, Spacing & Motion
- **Font Stack:** `'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif`; `'JetBrains Mono'` for SQL/telemetry traces; `.tabular-nums` on financial & statistical metrics.
- **Transitions:** `150ms` button/input states, `200ms` page fade-in, `220ms` sidebar/mobile drawer slide, with `@media (prefers-reduced-motion: reduce)` support.
- **Shared Primitives (`components/ui/StatePrimitives.tsx`):** `AuroraBadge`, `SkeletonBlock`, `EmptyState`, `ErrorState`.
