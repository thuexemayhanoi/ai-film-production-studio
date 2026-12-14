# CP05 source registry and installation decisions (2026-12-14)

Project-local vendoring only. No global installer, server, add-on, model weight, external sample or paid service has been installed. Research and licensing are separate from runtime QA. Upstream assets and weights need individual rights checks; MIT code does not automatically license external assets.

| Source | Verified license / pin | Decision |
|---|---|---|
| https://github.com/EL4CTEO/blender-skills | MIT; ab56338e2c785a959d99fbaf31424e3dbae301fd | 32 skills; current 5.2/5.3 requirements. Facial shapekeys/rigging/lookdev as reference; blocked until matching Blender runtime and complete dependency audit. |
| https://github.com/Guilherme-M-Mateus/keyframe-coach | MIT; 9d21312d4984f78188b7317df74c1890f64df812 | Selected complete 5-file skill and LICENSE for project-local, opt-in vendoring. Game-engine/export assumptions must be adapted for film. Read-only audit reviewed; not executed in Blender. No installer. |
| https://github.com/RobLe3/cc-blender-skill | MIT; a2634b588e80265e796aa53f8ab178d75105c2af | Selected standalone contact-sheet script and LICENSE; its full skill references other MCP docs and is not installed. Current pipeline makes its own contact sheets; upstream script is optional, not a duplicate runtime. |
| https://github.com/mromidev/claude-blender-skills | MIT; 567116bf3514ce0e469c2cb5cb04fa974fca217a | Reference cinematic night/forest workflows; Blender >=4.4 and GPU examples. Do not copy assets or install scripts. |
| https://github.com/ra100/blender-claude-plugin | MIT; 78e9151fdc9e01ce37f1d16a9b677c3047411885 | Reference rigging/constraints and rendering; 5.x MCP backend compatibility not verified. No plugin installation. |
| https://github.com/youichi-uda/blender-mcp-pro | README pinned 4144594ce992560f7681329a62756781ff95846c; 13 MIT skills separately published as https://github.com/abyo-software/bpy-recipes (MIT, pin 8ad0f4342d17176e11df5c3ad5e325a2dad69a83). Proprietary MCP Server excluded. | SOURCE VERIFIED; optional armature-skinning and rig-doctor identified, not vendored or executed to avoid duplicating the untested Blender lane. |
| https://github.com/makehumancommunity/mpfb2/blob/master/LICENSE.md | GPLv3+ program logic; bundled assets CC0; outputs do not carry code per project | BLOCKED missing Blender and model assets. Separate installed addon only after version/asset review; respect GPL redistribution obligations. |
| https://github.com/freemocap/freemocap/blob/main/LICENSE | AGPL-3.0 | BLOCKED runtime; separate-process optional capture only after compliance review. Do not embed or redistribute unknown dependencies. Only consented footage. |
| https://github.com/google-ai-edge/mediapipe | Apache-2.0 source; individual task-model and dataset terms require verification | BLOCKED actual face/pose inference. CP05 only uses named coefficient contract; not a MediaPipe integration or model download. |

CP01 documented Blender 4.3.2 in another lab, not in this container. Current preflight: Blender/bpy and vtts unavailable; FFmpeg, eSpeak, NumPy and OpenCV present. PyPI name resolution failed. No retry or system-wide changes. No new GitHub Actions run: CP04 gate failed without runner; diagnose account runner availability and charges first.

## Outputs and limits
- Rig preview: 30 seconds, 720 frames at 24fps, 640x360, 52 face fields / 16 active. Fixed limb length and zero planted-foot slide measured on joint coordinates only, not on skin or shoe geometry.
- Voice: original Vietnamese test line via eSpeak; envelope jaw control, not Rhubarb/real phonemes. Integrates existing CP04 sound via local import and measures encoded MP4 loudness/peak and ducking. The first master exceeded true peak; compressor and conservative pre-encode peak target fixed the delivery test.
- Blender bridge: validates explicit maps and writes only to a separate output blend. A real skinned rig, 52 actual deformations, natural acting, eyes/hands, cloth/hair, realistic materials, MPFB2, mocap, real lip sync, final render and human artistic QA remain NOT_RUN.
- Check `evidence/qa.json`, `evidence/preflight.json` and `evidence/bridge-validation.json` in repository. The package does not bundle third-party assets or runtime. Actual upstream project-local vendored copies are in `character-studio/vendor/` on GitHub; read manually, never auto-run installers.
