# 1.44 Floppy — World Architecture, Scale & Geography Principles

> **Canonical Standing Design Contract (User-Defined, 2026-12-24).** Every future region, Blender architectural kit, terrain sculpt, and streaming prototype MUST follow these principles.

## 1. Architectural Scale & Honesty
- **Grand castles must be truly grand:** Castles, citadels, and fortresses must feel imposing, monumental, and proportionate to the `1.30 m` wizard — with explorable vaulted gate passages, courtyards, and interiors, often anchored directly into mountain spurs or cliff faces.
- **Never shrink a castle to house size:** When a clearing or outpost calls for a smaller structure, use a thematically appropriate building — **woodland lodge, timber cabin, stone manor, mill, watchtower, or wayside shrine** — never a miniature castle.
- **Medieval Gothic Dark-Fantasy Identity:** Move away from whimsical, fairytale, theme-park turrets and toward grounded medieval fortifications, heavy bevelled Gothic masonry, buttresses, iron portcullises, and dark-fantasy mood.

## 2. Regional Connectivity & Transitional Architecture
- Castles, cliffside fortresses, vaulted gatehouses, mountain passes, stone bridges, and root-hollow tunnels serve as **transitional spaces** connecting adjacent regions of the world — turning traversal between biomes into an atmospheric event.

## 3. Active 4×4 Streaming Window vs. Geographically Consistent Distant World
- **Technical boundary, never a visual wall:** The active `4×4` cell/region streaming window bounds high-detail gameplay, AI, micro-foliage, and full collision — it must NEVER read as a floating edge or empty void.
- **Macro-LOD / Distant Horizon Continuity:** Beyond the active `4×4` area, render low-detail sculpted terrain, simplified distant architectural landmarks (cliff fortresses, hillside town roofs with warm amber lantern clusters, winding rivers, forest ridges), atmospheric twilight fog, and HLOD meshes that stay **geographically consistent** with the actual world map coordinates.

## 4. Terrain Elevation, Controlled Visibility & Scenic Vistas
- **No flat enclosed boxes:** Build real rolling hills, valleys, winding slopes, elevated ridges, and mountain ranges with meaningful vertical elevation change.
- **Cozy at immediate scale, expansive at world scale:**
  - Use dense forests, rock cuttings, ridges, ruin walls, and warm lantern light-pools to keep local pockets intimate, handcrafted, and discovered through exploration (**Miegakure / Enclosure**).
  - Contrast enclosed exploration with **earned panoramic vistas** ("overlooking Los Angeles from the hills") when the player climbs a mountain summit, exits a forest treeline, or steps onto an elevated fortress terrace — revealing distant towns, cliff castles, rivers, and valleys far below.

## 5. Selective ASCII-Reality Coexistence (from `ASCII_REALITY_STUDY.md`)
- Preserve cozy dark-fantasy warmth as the primary visual identity (≥85% solid painted stone/wood/foliage, warm amber lanterns driving primary light).
- Selectively bleed crisp, colorful monospace ASCII glyphs (`@#%&*+=~:;01{}/\`) into portals, ancient inscriptions, magical relics, spell wakes, and localized bark/wall fracture seams — surging cleanly during `Tab` Reveal without strobing or cluttering combat sightlines.

## 6. Target World Dimensions — Bright Sands Scale, Original Geography (Added 2026-12-25)
- **Match the dimensions, NOT the layout:** Copying the layout or POI floorplan of Bright Sands (*The Cycle: Frontier*) is explicitly **deprecated** (`game/province/` is kept only as a historical reference build).
- **Target footprint:** Eventually scale **1.44 Floppy's own original dark-fantasy world** (`game/cozy_lab/` and its successors) up to **Bright Sands' open-world dimensions and traversal pacing** (~`1.5 km × 1.5 km` to `2.0 km × 2.0 km` playable basin, `~2–4 km²`), where multi-minute cross-biome expeditions, sightline-blocking terrain ridges, mountain-integrated castles, and earned high-elevation panoramas pay off naturally.
- **Streaming & density rule:** Achieve that full footprint via chunked active-window streaming + HLOD distant terrain/architecture (Principle 3) so the world stays cozy, handcrafted, and high-FPS rather than sparse or flat.
