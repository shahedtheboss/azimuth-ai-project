# Azimuth AI: frontend prototype (Round 1)

Rooftop solar design tool for EPC companies in Bangladesh: site → roof layout → energy → inverter sizing → strings → financials → proposal.

**Live demo:** https://shahedtheboss.github.io/azimuth-ai-project/

This repository holds the **static Round 1 frontend mockup and documentation only**, as the competition rules require.
- Plain HTML, CSS and vanilla JS. No build step, no backend, no AI/LLM code.
- All numbers are sample data from one example design (Rahman Textiles, 135.8 kWp).
- The "Ask Azimuth" assistant uses scripted answers.
- External resources: Google Fonts, Leaflet 1.9.4 (cdnjs), Esri World Imagery tiles.

Run locally: open `index.html`, or `python3 -m http.server` in this folder.
Design notes: `docs/`.

## Category and SDG
- Aethermind 2026 category: **2.5 Industry and Enterprise Automation**
- UN SDG: **Target 7.2**, increase the share of renewable energy

## AI tools and outside resources used (rule 7.2)
- **Claude (Anthropic)**, via Claude Code, helped write the frontend code, the design specs and the pitch deck.
- **Leaflet 1.9.4** (BSD-2), map library loaded from cdnjs.
- **Esri World Imagery** satellite tiles.
- **Google Fonts**: Archivo, Public Sans, IBM Plex Mono, Noto Sans Bengali.
- No AI-generated images or videos are used in this repository.

## License
MIT — see [LICENSE](LICENSE).
