# CP04 integration and commercial-use gates (2026-12-14)
Upstream references below are research evidence, not proof of installed runtime. Pin exact release, model revision, checksums and asset rights before enabling any adapter. No upstream code, weights, samples or binaries are bundled in CP04.

| Technology | Source and rights | Runtime status / decision |
|---|---|---|
| VoxCPM2 | https://github.com/OpenBMB/VoxCPM and https://huggingface.co/openbmb/VoxCPM2 : Apache-2.0 code and weights | NOT_RUN; optional voice design, verify CPU RAM and speed; no cloning without consent |
| VieNeu v3 Turbo | https://github.com/pnnbao97/VieNeu-TTS ; existing `voice_director/LICENSES.md` | Reuse CP03 v3 preset voices; no v2 NC voices, no proprietary v4 API. This environment has no vtts; NOT_RUN in CP04 |
| MOSS-TTS | https://github.com/OpenMOSS/MOSS-TTS : Apache-2.0 code and family model terms per upstream | NOT_RUN; pin individual model/card/tokenizer; benchmark before enabling |
| MPFB2 | https://github.com/makehumancommunity/mpfb2/blob/master/LICENSE.md : GPLv3 code, bundled assets CC0 | NOT_RUN; use separately installed Blender addon, verify any external clothes/textures/poses separately; retain GPL obligations if distributing addon |
| Stable Audio 3 | https://github.com/Stability-AI/stable-audio-3/blob/main/LICENSE : MIT code; https://stability.ai/license : model community terms subject to annual-revenue eligibility | CONDITIONAL/BLOCKED for generic redistribution pending terms and model-card verification; CPU inference NOT_RUN |
| ACE-Step 1.5 | https://github.com/ACE-Music/ACE-Step-1.5 : MIT code; exact model/checkpoint and dependency licenses must be pinned | NOT_RUN; upstream CPU inference slow; previous CP02 hardware failure is not a PASS; avoid duplicate installation |
| Soundbox/Mirli | https://github.com/mirli-ai/soundbox : MIT app; individual model and example assets have separate rights | NOT_RUN; optional local adapter only, not required; no auto-download |
| SuperCollider | https://github.com/supercollider/supercollider : GPLv3 | NOT_RUN; optional separate executable, no bundled source/binary; preserve GPL obligations |

Procedural baseline: 15 synthesis families × 12 parameterized slots = 180 recipes (60 music, 36 ambience, 84 foley). No external audio or melodies. Families include bamboo wind, rain on tile, insects, bamboo knock, and synthesized timbres inspired by gong and wooden mo. These are NOT recordings or authentic ethnomusicological reconstructions. Per-asset SHA-256, sample rate, source and settings written on approved batch generation. No runtime integration or human realism claim for untested candidates. Stop on unclear rights, missing CPU runtime, or failed QA.

Integration contract: `catalog()` supplies recipes; `plan(scenes,rows)` supplies cues; `mix(cues,rows,seconds,dialogue)` supplies float PCM 48k stereo. Use Voice Director dialogue.wav not master.wav, pad to exact duration, export separate stems if needed, then use existing renderer and master QA. Keep actual speech QA, visual QA and subjective evaluation separate. Private GitHub Actions: use only bounded software tests, not bulk commercial render, check remaining minutes/charges before dispatch. No automatic job on main.
