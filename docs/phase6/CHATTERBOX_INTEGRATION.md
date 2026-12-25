# Phase 6.6B — Chatterbox Multilingual V3 Integration

- **Repository:** `ResembleAI/chatterbox` @ `5bb1f6ee58e50c3b8d408bc82a6d3740c2db6e18`
- **License:** `MIT` (`commercial_status: allowed`)
- **Artifacts (all SHA-256 verified, outside Git):** `t3_mtl23ls_v3.safetensors` (`1.997 GiB`), `s3gen_v3.safetensors` (`0.984 GiB`), `ve.safetensors`, `conds.pt` → `conds.safetensors`, `grapheme_mtl_merged_expanded_v1.json`, `mtl_tokenizer.json`, `tokenizer.json`, `Cangjie5_TC.json`.
- **Key runtime fixes discovered:**
  1. V3 vocab sizes dynamically written into local `config.json` (`text_tokens_dict_size=2454`, `speech_tokens_dict_size=8194`).
  2. Derived `prompt_feat_len` & `prompt_token_len` from `conds.safetensors` for `CausalMaskedDiffWithXvec.inference()`.
  3. Called `model.eval()` before inference so `xvector.py` `BatchNorm` works cleanly during `ref_audio` conditioning.
- **Real hardware results (Apple M4 Pro 24 GB):**
  - TR ad (diacritics `ç, ğ, ı, ö, ş, ü`, date, `₺1.250`): `11.60s` audio in `5.86s` (`RTF=0.505`).
  - Mixed TR-EN: `4.44s` in `2.35s` (`RTF=0.529`).
  - EN: `4.32s` in `2.04s` (`RTF=0.473`).
  - Synthetic-ref conditioning (Kokoro EN clip as ref): `5.90s` in `4.38s` (`RTF=0.743`).
