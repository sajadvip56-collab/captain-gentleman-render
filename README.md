# Captain Gentleman — long-form render pipeline

Render pipeline for the **TREND CUT** YouTube channel's weekly long-form episodes (EP01–EP07…), run entirely on GitHub Actions.

- **Voice:** Google Gemini TTS, prebuilt voice **Charon** (Arabic Fusha read from the fully diacritized `ar_tts` field, English from `en`).
- **Montage:** Remotion `LongForm` composition (ZI1 style), 1920×1080, 30 fps, camera-realism pass, music/SFX generated in code (CC0).
- **Output:** AR and EN MP4s + metadata + QA screenshots in the GitHub Release `epxx-assets`. This repo never uploads to YouTube.

## Run an episode
Actions → **Long-form episode** → Run workflow:
1. `stage = tts` — voice only (8 Gemini requests) + listening sample artifact and speech length in the run summary.
2. `stage = full` — voice + plates + AR/EN renders in parallel + audio mix, mux, QA, metadata, verification pack.

Needs the repository secret `GEMINI_API_KEY`. Source clips live in `assets/source_clips/` (checked with `SHA256SUMS.txt`).

## Write a new episode
Add `longform/epNN_script.json` with the same schema as `ep02_script.json` (50 segments, same ids/scenes as EP01), then check it:

```bash
python3 longform/check_script.py EP03
```

Optional per segment: `"geo": [{"flag": "us", "countries": ["840"], "label_ar": "…", "label_en": "…", "match_ar": ["أمريكا"], "match_en": ["US"]}]` shows the flag and a map with the country (or several countries for a region) highlighted at the moment the matching word is spoken. Flags come from `flag-icons` (MIT), maps from `world-atlas` (Natural Earth, public domain).

The checker verifies the card/scene pairs, geo cues, the case vowel on every `ة` in `ar_tts`, identical words in `ar` and `ar_tts`, the brand spelling `كَابْتِن جِنتِل مَان`, and the estimated length (13–16 min).

## Layout
| Path | What |
|---|---|
| `longform/` | Episode scripts, week plan, TTS (`gemini_tts.py`), timeline/render/QA (`lf_produce.py`), metadata, verification pack |
| `remotion-zi1/` | Remotion project (`src/LongForm.tsx`), Cairo font, edge mask, plate/audio pipeline |
| `ci/lf_layout.sh` | Recreates the `/workspace` paths the scripts expect on a runner |
| `final-metadata/` | Lighting rotation and generated episode metadata |

Educational content, not financial advice. Visuals and voice are AI-generated and disclosed on every video.
