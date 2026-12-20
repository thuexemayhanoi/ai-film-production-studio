# CHECKPOINT · STUDIO PHIM OFFLINE · CP01
## Đã nghiệm thu
1. Rà 19 repo trong MASTER_MATRIX.xlsx, cộng Vision của yêu cầu trước. Cài DirectorSKILL 2.1.0 bằng whitelist 45 tệp, chỉ bật tay trong project cách ly. Vision 1.3.1 bản pin được kiểm 29 tệp ở chế độ tham khảo chỉ đọc. Không chạy installer hàng loạt.
2. Lemo-Opuscar 2.0.0 và Blender 4.3.2 đã chạy ở lab riêng; xuất manifest/handoff Lemo/Blender. Không truy cập hay sửa runtime Lemon Video hoặc Claude/Toon Universe đang chạy. Không tuyên bố đã cài vào hệ thống đó.
3. THE LISTENING WINDOW: 8:00, 24 cảnh, 5.760 khung 768x432/12 FPS, 53 cue, 3 giọng Anh Flite, 71 SFX, nhạc gốc và phụ đề. FFmpeg giải mã cả master không lỗi. Smoke hình 45s và FFmpeg codec 30s đã chạy. Motion Remotion riêng 30s/720 khung qua Player + Chromium + FFmpeg; nhánh native renderMedia bị giới hạn interface máy.
4. Kiểm ID AX/Mara/Iri/Trạm, 24 mẫu hình không trùng, cue không đè, audio 48 kHz stereo. Đây là animatic 2D, không có lip-sync đầy đủ, không phải phim đã duyệt phát hành.
5. Tối ưu context xem OPTIMIZATION.md. Không thấy đồng hồ token/quota Claude. Đo lượng văn bản đọc, thời gian, RAM, cache; không gọi đó là quota. 0 đồng API.
## Phiên sau
Mở CONTEXT.md, xem MASTER_MATRIX đúng lane. Không chạy autopilot render batch hoặc publish. Khi đổi preset, thử 30–60 giây với đúng asset, giấy phép và chất lượng đích rồi mới làm dài. Chỉ thêm module hình/TTS/ASR nếu giải quyết nhu cầu cụ thể và kiểm CPU thực. Không ghi đè dự án cũ.

# CHECKPOINT · CP02 · Runtime CPU (2026-12-10)
## Đã nghiệm thu
1. Máy thử: 2 vCPU, RAM cgroup 6 GB, không GPU. Clone lại 19 repo ở commit giống CP01, quét tĩnh và đọc tay các cảnh báo nặng. Không repo nào chứa mã độc.
2. Cài và render thật: Manim, Remotion (CLI native), HyperFrames, whisper.cpp, VieNeu-TTS, Kokoro (ONNX và SDK), FFmpeg, ComfyUI (229 s/ảnh, chỉ chạy một mình), stable-diffusion.cpp (643 s/ảnh, RAM 1,9 GB). ACE-Step: BLOCKED vì phần cứng.
3. Bảy video mẫu 30–40 s, gồm hai bản ghép đủ hình + thoại + nhạc + phụ đề: T10 (khoa học, tiếng Việt) và T11 (whiteboard, tiếng Anh).
4. QA tự động bằng script của hai skill đã duyệt. Đã sửa: tag màu BT.709, chớp đen giữa panel, loudness −14 LUFS. Chưa sửa: đoạn đứng hình > 1 s trong T10, T11 (nhịp dừng của bản thử).
5. MASTER_MATRIX.xlsx: thêm sheet CP02_RUNTIME, CP02_BENCHMARK, CP02_PIPELINE, CP02_SECURITY, CP02_ENV. Sheet CP01 không đổi (script tự kiểm).
## Phiên sau
Đọc `runs/CP02-runtime-cpu/PRODUCTION_WORKFLOW.md` để chọn lane và ước tính thời gian render. Cài lại bằng `runs/CP02-runtime-cpu/setup/install_cpu_toolchain.sh` vào thư mục mới. Pilot dài nên dùng lane đã PASS: Manim (khoa học), HyperFrames (whiteboard), Remotion (2D/comic). Thoại làm trước, hình theo thoại.

# CHECKPOINT · CP03 · Voice Director (2026-12-11)
## Đã nghiệm thu
1. Kiểm giấy phép: VieNeu-TTS 3.8.7 + v3 Turbo, Qwen3-TTS (code 022e286, model 1.7B/0.6B CustomVoice) đều Apache-2.0, không gated. Giọng VieNeu v2 (CC BY-NC) bị loại. agent-real-talk không có LICENSE → chỉ tham khảo kiến trúc, không chép mã, không dùng 2 giọng mẫu không rõ nguồn. Chi tiết: `voice_director/LICENSES.md`.
2. Cài Qwen3-TTS CPU trong venv riêng `/root/.cine3d/qwen-tts-venv` (torch CPU, `--no-deps`, không gradio). Model trong cache HF (1.7B 4,3 GB; 0.6B 2,4 GB), không vào Git. VieNeu dùng lại skill `vieneu-tts`, không cài thêm.
3. Mã mới `voice_director/vd.py`: tự phân vai theo hồ sơ nhân vật, voice bible khóa giọng qua nhiều tập, cảm xúc/nhịp/cười/nghỉ/chen ngang, cache theo hash (clip thô, hậu kỳ, khẩu hình, ASR), tự thu lại khi CER cao, SRT theo chữ kịch bản, khẩu hình Rhubarb, nhạc sidechain duck + SFX, master −14 LUFS/−1,5 dBTP, QA và manifest (`api_usd: 0`).
4. Bài thử 60 s "Gánh trà sáng" (5 nhân vật, Việt/Anh/Nhật): run3 QA PASS (60,22 s, −14,0 LUFS, CER 0,077), video thử BT.709 `film_qa.py` PASS. Chạy lại không đổi: 0 tổng hợp, 13,3 s, master giống từng byte.
5. Giới hạn đo thật: Qwen CPU RTF ~6, RSS ~5 GB; Qwen có thể sinh lan man (đã thêm giới hạn token); Whisper-small nghe sai câu Việt rất ngắn. Chi tiết `runs/CP03-voice-director/REPORT.md`.
## Phiên sau
Thoại nhiều nhân vật: `python3 voice_director/vd.py render …` theo `voice_director/README.md`. Giữ `voice_bible.lock.json` của từng bộ phim trong thư mục bộ phim đó và dùng lại cho mọi tập. Không chạy Qwen song song với render nặng trên máy ≤ 6 GB.

# CHECKPOINT · CP06 · Horror Production (2026-12-14)
## Đã nghiệm thu
1. Giấy phép (`runs/CP06-horror/LICENSES_AUDIT.md`): SuperCollider, MPFB2 + gói CC0, VieNeu v3 Turbo preset → USE. Stable Audio 3 Small → **BLOCKED_OWNER_DECISION** (weights gated, cần chủ dự án đăng ký Stability Community License + `HF_TOKEN`). ACE-Step 1.5, VoxCPM2, MOSS-TTS tiếng Việt → BLOCKED phần cứng runner 7 GB. Soundbox: không cài (vỏ app).
2. Thư viện **180 cue gốc** SuperCollider (60 bed, 24 ambience, 36 stinger/riser/hit, 42 SFX, 18 dân gian; 66 cue gắn nhãn Việt): QA 180/180 PASS (Actions run 49116119918 và máy phiên). Render 21 s + hậu kỳ 184–258 s trên 2 vCPU.
3. `horror_score.py`: chọn nhạc/ambience/SFX theo mood và địa điểm, im lặng trước cú hù, không gian (pan, ITD, xa/gần), duck thích nghi. Trên phim thật: thoại/nền min 13,0 dB, trung vị 14,1 dB; trước cú hù −52,7/−52,1 dBFS; cú hù bật 41,1/39,4 dB → PASS.
4. Người tả thực MPFB2 v2.0.18 (bpy 4.2, Cycles CPU): kịch bản Opus "Bốn Mươi Chín Ngày" (9 shot, 85 s, 0,0919 USD). Render 9 shot song song trên Actions run 49120030369: 1.020 khung 960x540 @12 fps, 24–48 s/khung, 45–96 phút/job (≈ 600 phút Actions). RSS ≈ 1,8 GB.
5. Lồng tiếng VieNeu v3 Turbo (Phạm Tuyên, Đoan Trang) + hậu kỳ thì thầm/run giọng: 7 câu, 45 s trên máy phiên. Ghép (máy phiên, 745 s): nội suy 24 fps, 1080p, grain/vignette, nâng gamma đoạn chớp, thẻ tên, phụ đề. **QA PASS** (`runs/CP06-horror/out/benchmark/qa.json`): 1920x1080, 24 fps, 84,91 s, −14,0 LUFS, TP −0,9 dBTP, BT.709, không khoảng đen, 7 câu phụ đề NFC khớp kịch bản. film.mp4 29,4 MB (sha256 trong `film.sha256`), không đưa vào Git.
6. Actions **hết hạn mức thanh toán** sau run 49120030369 (job bị từ chối: "recent account payments have failed or your spending limit needs to be increased"). Âm thanh + ghép chạy trên máy phiên (đã mở huggingface.co cho môi trường).
## Phiên sau
Duyệt hình bằng `mode: stills` trước mọi render dài. Phim kế tiếp: thêm khẩu hình/chớp mắt (face rig MPFB), gập gối khi đi, giảm s/khung (ít mẫu hơn, bỏ fill thừa) trước khi làm tập dài. Không render khi chưa xử lý hạn mức Actions.

# CHECKPOINT · CP07 · Phim trường 3D số STUDIO-01 "Làng Bãi Dâu" (2026-12-16)
Nhánh `claude/affectionate-knuth-miwpwe`. Kiến trúc: `studio/virtual/docs/ARCHITECTURE.md`. Máy phiên 4 vCPU / 15 GB, không GPU.
## Đã nghiệm thu
1. **VS00 kiểm kê**: không có Blender/bpy trên máy phiên, Actions hết hạn mức (CP06) ⇒ chọn một engine Three.js r170 cho cả trình xem lẫn render CPU (Chromium SwiftShader WebGL2 PASS). Một nguồn thế giới: `sets/STUDIO-01/set.json` (schema `studio.set/1`, v1.0.0, seed 1642).
2. **VS01**: cổng làng, đường gạch, giếng, đa, tre, sân, nhà ba gian với cửa then nhấc (bản lề tây, mở vào), bàn, ghế, bàn thờ, đèn dầu. Clip sân → nhà 240 khung render 29,7 s (3 job, 0,108 s/khung, RSS node 164 MB), 240/240 khung. Bằng chứng `runs/VS01-studio01/evidence/`.
3. **VS02**: clip trọn tuyến cổng → giếng → sân → nhà 480 khung, 48 s. Trình xem tiếng Việt (đi bộ có va chạm, khảo sát, ngày/đêm, mở cửa E, về điểm an toàn, Lưu/Mở cảnh `studio.scene/1`). `viewer_walk_test.mjs` 7/7 PASS: Q03 cửa đóng chặn / mở / qua ngưỡng, Q02 dừng ở tường, lưu-mở khớp, từ chối cảnh hỏng, 39 khối va chạm có ID. Bằng chứng `runs/VS02-route/`.
4. **Đạo diễn lần diễn**: `studio/virtual/director/performance.py` (20 unittest OK) bắt lỗi LAMP_STILL_OWNED, DOOR_LATCHED_PASS, CAMERA_ANCHOR_MISSING, UNKNOWN_ACTION kèm film/scene/frame/cách sửa.
5. **VS03 diễn viên MAI** (cảnh A04, set 1.0.1): `actors/body.js` (người thủ tục, mặt là một bề mặt liền) và `actors/actors.js` (bộ giải lần diễn đã biên dịch, thuần theo khung, nguồn sự thật cho cửa/đèn). `tests/actor_qa.mjs` 8/8 PASS: trượt chân 0 cm, tay–đích ≤ 0,7 cm, đặt đèn 0 cm, thân cách vật ≥ 0,199 m. Cú máy liền 15 s 360 khung, 40,4 s CPU. QA bắt và đã sửa 2 lỗi dữ liệu set (mốc đứng chồng cột, chỗ đứng ngoài tầm tay). Bằng chứng `runs/VS03-actors/`. Giới hạn: nhân vật cách điệu, chưa tả thực; khẩu hình còn giả lập; Mẹ chưa có lần diễn QA.
6. **VS04a lát cắt A04 có thoại** (15 s, 1080p): thoại VieNeu-TTS v3 Turbo ONNX int8 preset "Trúc Ly" (cài `/opt/vieneu-tts`, ngoài HOME; 1,94 s audio trong ~3 s). Khẩu hình từ dạng sóng (`post/sound.py lipsync`). Cue âm thanh lấy từ bộ giải (`post/export_cues.mjs`). 3 máy FOLLOW/INSIDE/SIDE đồng bộ khung. EDL `studio.edl/1`, mix foley tổng hợp numpy, master −14 LUFS bằng gain tuyến tính + limiter 192 kHz (`post/assemble.py`). `post/film_qa.py` 14/14 PASS trên file giao: H.264 1920×1080 24 fps yuv420p BT.709, AAC 48 kHz, −14,0 LUFS, −2,7 dBTP, foley lệch 0 khung, phụ đề lệch 0 khung. Bằng chứng `runs/VS04a-a04-slice/`.
7. Chi phí: runtime studio **0 USD**. Claude API dùng làm trợ lý viết code theo yêu cầu chủ dự án: 9,76 USD theo sổ (10 lượt, gồm 1,32 USD lượt bị cắt vì hết max_tokens) + 1 lượt bị dừng sau 30 phút không ghi sổ.
## Chưa xong
Lần diễn QA cho Mẹ (đòn gánh). VS04 còn: phim A 60 s (A01–A08, dùng lại đúng chuỗi VS04a cho từng cảnh) và phim B 20 s; khẩu hình theo âm vị thay cho RMS; khóa voice bible qua `voice_director/vd.py`. VS05–VS07; CLI mục 16 (doctor/tour/plan/preview/render/qa/package).
## Phiên sau
Chạy `node studio/virtual/tests/viewer_walk_test.mjs` trước khi sửa engine. Render dài: `still` trước, rồi `shot --jobs 3 --resume`. Phim có thoại: làm theo `runs/VS04a-a04-slice/README.md` (thoại → compile → lipsync → cue → render theo EDL → assemble → film_qa). Nếu Opus API làm trợ lý: effort medium, `--max-tokens 128000`, chia module < 600 dòng.

# CHECKPOINT · CP08 · Thư viện 50 diễn viên 3D HQ (dừng sau vòng 7, 2026-12-16: 50/50 QA_FAILED)
Nhánh `claude/affectionate-knuth-miwpwe`. Thư mục `studio/virtual/cast_library/` (đọc `CAST_BIBLE.md`, `LICENSE_REGISTER.md`, `ANIMATION_LIBRARY.md`).
## Đã có
1. `build_registry.py` → `CAST_REGISTRY.json` (50 diễn viên A20/B6/C10/D14, ID phim cũ giữ: ANH_TRE, MAI, CHU_TRUNG, CO_TRUNG, ME, ONG_LAO; spec HQ của MAI/ME/ONG_LAO/CHU_TRUNG khoá vì phim HQ đang dùng) và đồng bộ `studio/virtual/hq/cast_hq.json`. Mặt riêng = 24 modifier MakeHuman tất định theo ID + lớp tuổi/giới/dáng; giọng VieNeu v3 preset + cao độ + seed khoá theo người.
2. Dựng HQ `studio/virtual/hq/mh_actor.py` (MakeHuman/MPFB CC0): áo bà ba/áo dài rộng/vạt váy sinh từ thân, giày CC0, nón lá, sừng D14, FX ma (alpha viền Fresnel, phát sáng, mắt trắng/đen, không mặt), da bớt sáp + rám nắng, răng người lớn, hiệu chỉnh chiều cao thật, **tóc sợi** `hair_strands.py` (Curves + Principled Hair mọc theo tấm tóc CC0).
3. `run_batch.py N`: dựng → 8 ảnh (4 mặt, đầu 3/4, toàn thân ngày/nghiêng/đêm) → bảng 1536×1464 → Claude Vision chấm 13 tiêu chí → QA_PASS chỉ khi mọi tiêu chí ≥ 7 (null = chưa đạt; chuyển động/đạo cụ/nhất quán không chấm được từ ảnh tĩnh). `gen_docs.py` → `CAST_BIBLE.md`, `profiles/<ID>.md`, `CAST_MASTER_MATRIX.xlsx` (CAST, QA_SCORES, BATCHES, API_COST).
4. Kết quả trung thực: lô 1 qua 3 vòng (`qa/batch_01_r1`, `_r2`, `batch_01`) và lô 2 đều **QA_FAILED**, điểm 2–6. Lỗi hệ thống Vision nêu: chung lưới gốc MakeHuman, dáng khó đọc dưới áo rộng, tóc khối (đã thay bằng tóc sợi sau lô 2), da nhựa, răng nhỏ.
5. Vòng 4 (lô 3 `qa/batch_03_r2`, lô 4 `qa/batch_04_r1`) vẫn QA_FAILED (2–6). Vision bắt được các lỗi hệ thống sau, **đã sửa ở vòng 5**:
   - tóc bạc ra vàng hoe: melanin thấp trong Cycles luôn ngả vàng. Nay trộn sợi đen melanin với sợi bạc tô màu trực tiếp theo tỉ lệ tuổi, mỗi loại một đối tượng Curves riêng (Cycles không đọc `material_index`);
   - `braid01` thực chất là bob mái lệch che mắt. Nay nữ từ 40 tuổi để `ponytail01` (búi sau);
   - râu shader trông như vết bầm. Nay dùng **râu sợi thật** `hq/facial_hair.py`: hệ hạt lông mọc trên da nên đi theo shape key khẩu hình; các loại lởm chởm, ria, chòm cằm, râu dài theo vai trong `FACIAL`;
   - màng xám bạc ở đỉnh đầu. Nay sợi đen nhám hơn, IOR 1,30, và hướng sợi không dựng ngược;
   - tay xòe cứng. Nay ngón tay khép tự nhiên bằng `Retarget.curl_fingers`, trục X cục bộ;
   - mặt giống nhau. Nay σ modifier 0,55 → 0,72 với 30 hạng mục, nét nam mạnh hơn.

   Đã thêm sau lô 3:
   - tóc tơ chân tóc (`add_hairline`);
   - `jawOpen = 0,32 × jaw_open` cộng lên viseme, ở cả `hq_render` lẫn `actor_sheet`;
   - răng người lớn phóng 22%;
   - da `old` từ 55 tuổi, `middleage` từ 33 tuổi;
   - `run_batch` chỉ cập nhật trạng thái/QA, không ghi đè spec.

   Vòng 5 lô 5 (trẻ em) và lô 6 vẫn QA_FAILED (1–6). Lỗi dựng thật Vision bắt được, **đã sửa sau lô 6** (kiểm bằng ảnh thử trong kho tạm, chưa qua Vision):
   - mất đùi giữa quần short và gối (B01, B03): mask ẩn da tính trên lưới gốc tỉ lệ người lớn, quần tính trên lưới đã áp dáng trẻ em. Nay mask dùng lưới chỉ áp shape key (tắt mọi modifier để giữ đủ chỉ số đỉnh);
   - nón lá thành đĩa dựng sau đầu (B02, C03): parent inverse bỏ qua hướng xương đầu. Nay tính đủ ma trận pose; nón tự nâng cho chóp phủ trên sợi tóc; vành đặt trên lông mày;
   - áo nam thiếu niên phồng dáng ngực (B05): nam dưới 30 giảm cơ ngực/đầu ngực; vải áo nam rủ thẳng từ ngực (taper 0,04 thay 0,12);
   - cạp quần khuyết chữ U lộ bụng: loại cánh tay theo trọng số xương tay thay vì loại cả vùng spine; áo đẩy phủ hết cạp;
   - **răng/lưỡi không theo khẩu hình** (C02–C04 trông như thè lưỡi): shape key jawOpen/viseme của răng, lưỡi chưa từng được điều khiển → hàm dưới đứng yên, lộ lợi. Nay `link_mouth_keys` gắn driver AVERAGE theo key của thân; phóng răng 22% giữ nguyên độ dịch key (không đâm xuyên cằm). Lỗi này có cả trong phim CP07-V3 đã render;
   - râu muối tiêu ra nâu (C01): nay tô xám trung tính theo tỉ lệ bạc (`salt_pepper_material`); chòm cằm 4000 sợi 20 mm, ria trên môi ngắn.

   Lô 7 (C05–C09) QA_FAILED (1–6). Sửa sau lô 7: nón lá nhỏ lại (R 0,21 m, nâng tối đa 3 cm, vành không che mắt); mày bạc theo tóc (`grey_brows`); rám nắng bớt cam; tuổi cảm nhận +0,07 macro từ 30–45 tuổi, da `middleage` từ 30, `old` từ 50; C09 đồng phục kaki; trẻ dưới 13 đi chân đất.

   Lô 8 (C10, D01–D04) QA_FAILED (1–6). Sửa sau lô 8: ma trong suốt giữ răng/lưỡi (trước đây ẩn -> khoang miệng phẳng); D02 "tóc phủ mặt" dùng `braid01`; D04 cô dâu: búi + **khăn vấn** thủ tục (`add_khan_van`) + áo dài đỏ thẫm.

   Lô 9 (D05–D09) QA_FAILED (2–5). Sửa sau lô 9: ma không mặt D08 làm phẳng vùng mặt trên lưới shape key (`faceless_smooth`, tắt key biểu cảm, ẩn răng/lưỡi); D07 chết đuối: tóc dài bết + `fx.wet` (mọi vật liệu ướt); trẻ dưới 12 đầu to hơn, tỉ lệ không lý tưởng hoá; D06 bà cụ búi tóc; bóng đen D09 bỏ lớp chân râu (vệt sáng ở cằm).

   Lô 10 (D10–D14) QA_FAILED (2–5): sai hồ sơ là lỗi chính. Sửa sau lô 10: D10 chết đuối `fx.wet`; D11 quan lại: búi tó + khăn xếp lĩnh đen, ma trong suốt nam nay mọc râu; D12 bị nhập: mắt đen, quầng mắt, nét mặt lệch (`fx.bake_keys`); D13 biến dạng thật trên lưới (`fx.warp`, `warp_head`: nửa mặt xệ, sọ lệch, hàm dài lệch, mắt/mày/răng theo cùng trường) + tay, ngón dài; khăn/nón dựng SAU fx (đặc, không nhận alpha ma).

   Lô 1 vòng 5 QA_FAILED (3–5). Sửa: A04 tóc nâu nhuộm (khác A02); da dưới viền cổ áo không bị ẩn (hết hốc đen ở cổ); áo nam mượt vùng ngực sau khi rủ (hết núm in lên vải).

   Đã thử nhưng bỏ: lớp phủ bóng giác mạc (làm tròng nâu ngả xanh xám).
   Bẫy hệ hạt đã gặp:
   - phải cấu hình đủ thông số trước khi gắn vào modifier;
   - độ dài sợi = độ lớn vận tốc. Setter `hair_length` không co `object_align_factor`. Hệ số thực đo 0,30;
   - đặt modifier ngay sau Armature, trước Subdivision;
   - mặt trước chỉ nằm trước tâm mắt khoảng 1–2 cm.
## Tiếp tục
- Lô chạy nền: `/opt/hqwork/cast/run_all.sh` (bỏ lô đã có `qa.json`), log `/opt/hqwork/cast/batchNN.log`, tiến độ `/opt/hqwork/cast/progress.txt`. Luôn chạy `chrt -i 0` VÀ `echo 19 > /proc/$$/autogroup` (Linux autogroup chia CPU theo phiên trước khi xét nice/SCHED_IDLE; thiếu bước này phim HQ chậm một nửa).
- Vòng 5 chạy theo thứ tự lô 4 3 5 6 7 8 9 10 1 2 (lô cũ đã đổi tên `_rN`). Sau mỗi lô: `gen_docs.py`, commit, push. Lô 7 trở đi dựng bằng code đã sửa một phần; khi vòng 5 xong, chạy vòng 6 cho mọi lô bằng code cuối.
- Vòng 5 xong (lô 1–10 QA_FAILED, 1–6 điểm). Vòng 6 đang chạy: `/opt/hqwork/cast/run_all6.sh` đổi `qa/batch_NN` → `batch_NN_v5` rồi dựng lại lô 1→10 bằng code cuối, log `batchNN_v6.log`, xong ghi `ALLDONE6` vào `progress.txt`. Không sửa code giữa vòng 6.
- **Vòng 6 xong 20:47** (10 lô, code cuối vòng 5, không sửa giữa vòng): toàn bộ QA_FAILED, 1–6 điểm. Lỗi lặp: mặt như sinh đôi, A06/A07/A08 trùng, dáng heavy/stocky không đọc được, tóc 'vỏ mũ', da cam (người già), 'sợ' đọc thành 'giận', ma rẻ (D01 ma-nơ-canh, D02 sai hồ sơ tóc, D04 không ra cô dâu).
- **Vòng 7 bắt đầu 20:48** (`/opt/hqwork/cast/run_all7.sh`, lô cũ đổi tên `_v6`, log `batchNN_v7.log`, xong ghi `ALLDONE7`). Code mới (bản sao ở `/opt/hqwork/cast/v7/`):
  - lỗi gốc: shape key của lông mày/lông mi/tóc chưa từng được lái → `link_mouth_keys` nối mọi lưới con;
  - `face_morph` (tỉ lệ mặt riêng + dấu tuổi + má hóp), `build_morph` (bụng/eo/hông/bắp tay/cổ theo cân nặng–cơ), `fringe_lift` (tóc bob/mái lệch dùng lại được), `hair_veil` (D02), khăn vấn mịn + hạ thấp, giảm bão hoà da theo tuổi;
  - `hair_strands`: sợi tách lớp, 30% sợi vượt mép tấm 1–2 cm (không ở trán);
  - `build_registry`: FRINGE chỉ còn bob01; A08 short03; ngực nam phẳng mọi tuổi (+ chống xệ ≥45); kẹp mũi hếch ±0,42; D02 long01 + hair_veil.
  - 21:00 dừng và khởi động lại vòng 7 (`run_all7b.sh`): ảnh lô 1 lộ 2 lỗi do chính code mới — (a) hạng 'môi dày/mỏng' kéo lưới khoang miệng xuyên da môi, (b) cổ dày/thon của `build_morph` lấn lên hàm → lợi răng xuyên da môi khi nói 'a' (A01); góc hàm rộng làm má sưng (A03). Đã bỏ hạng môi, giới hạn cổ theo nhóm đỉnh neck dưới xương đầu, góc hàm chỉ tác động ngoài vùng miệng.
  - **Vòng 7 xong 22:54**: 45/50 diễn viên chấm lại, toàn bộ QA_FAILED, điểm 1–6, chưa ô nào ≥ 7. Trung bình mọi ô: v5 4,20 → v6 4,22 → v7 4,33. Tăng rõ ở dáng (4,16→4,42), biểu cảm (4,38→4,56), khẩu hình (3,74→4,09), mắt (4,12→4,38). Tóc là hạng thấp nhất và không tăng (3,7→3,56).
  - Sửa sau vòng 7, chạy lại lô 3/4/6 (`run_redo7.sh`, lô cũ đổi tên `batch_NN_v7a`, log `batchNN_v7b.log`, xong ghi `ALLDONE7B`): bỏ modifier ngực nam ≥45 (A12 bị chấm 'sai giới tính'); râu dài 9500 sợi, ria ngắn (A18 bị che miệng); dấu tuổi nhẹ đi (C01 mặt dưới sưng, C03 rãnh sâu); kẹp thin/bulk ≤1, nữ bulk ×0,6.
  - Lỗi còn lại Vision nêu nhiều lần: mặt chung lưới gốc MakeHuman (trần ≈5–6), tóc 'vỏ mũ', da sáp, tay cứng; D09 bóng đen thành 'lưới hói sơn đen' (cần khói/silhouette); D02 màn tóc 'như băng dính' (cần sợi); D04 khăn vấn bóng như nhựa; D11 sai trang phục; D13 biến dạng còn nhẹ; D14 sừng nón trơn.
  - Lô 3 dựng lại (v7b, 23:05): vẫn QA_FAILED 2–6; A12 vẫn 'sai giới'. Kiểm ảnh nghiêng: thủ phạm là **áo**, không phải thân. `drape_loose` rủ vải thẳng xuống từ điểm nhô nhất của ngực; người gầy có ngực trên lõm vào cổ, nên mặt nghiêng thành gò ngực nữ. Thử ép phẳng ngực trên thân trong `build_morph`: không đổi gì trên ảnh, đã bỏ. Thử 2: lấp phần lõm từ đỉnh ngực lên cổ trong `drape_loose`, cũng không đổi. Đo lưới áo ở tư thế nghỉ thì mặt trước phẳng (y ≈ −14 cm từ z 1,12 đến 1,31 m), nên gò ngực chỉ hiện ra sau khi áo đi theo xương ở tư thế chữ A. Việc tiếp: đo lại áo sau Armature (tư thế dáng đứng), xem trọng số xương vai/ngực có kéo vải thành gò không. Đã giữ: nam gầy chỉ thon eo/bụng, không thon vai (chưa qua Vision).
  - **Chạy lại xong 23:27 (`ALLDONE7B`)**: lô 4 tổng điểm từng người nhích 1–4 (A18 34→38), lô 6 giữ nguyên trong biên dao động của Vision (±1–3). Vision xác nhận áo nam lộ gò ngực ở mọi diễn viên nam: lỗi hệ thống, ưu tiên số 1 vòng sau.
  - **Kết quả cuối CP08**: 50/50 diễn viên ở trạng thái QA_FAILED, điểm 1–6, 0 ô đạt ≥ 7, trung bình mọi ô 4,32. Bằng chứng từng vòng: `qa/batch_NN_r*`, `_v5`, `_v6`, `_v7a` (vòng 7 trước khi chạy lại) và `qa/batch_NN` (bản cuối); ảnh trước/sau ở `evidence/before_after/`. API ≈ 25,1 / 80 USD (67 lệnh gọi).
  - Thứ tự đề xuất vòng 8: (1) áo nam gò ngực (đo áo sau Armature); (2) tóc 'mũ bảo hiểm/len' (tăng sợi, bỏ texture sọc của tấm tóc); (3) C01 mặt dưới phình (age term + jowl); (4) D09 khói/silhouette; (5) A19 răng đen ăn trầu theo hồ sơ. Trần chung lưới mặt MakeHuman ≈ 5–6 điểm: muốn ≥ 7 cần mặt điêu khắc/scan có giấy phép, chờ Tổng Thống quyết.
  - Tắt từng phần bằng env `HQ_FACE_MORPH=0`, `HQ_BUILD_MORPH=0` để dựng lại diễn viên phim cũ y hệt.
- Ngân sách Claude API nâng **40 → 80 USD** theo duyệt của Tổng Thống (2026-12-16); `.claude_api/config.json` (ngoài Git): total 80, daily 60, per-call 3. Đã dùng ≈ 21 USD khi nâng; ≈ 24,6 USD sau vòng 7 (sổ `.claude_api/ledger.jsonl`).
- Phim HQ (CP07-V3) **ĐÃ XONG**: 720 khung `/opt/hqwork/final900` → clip `/opt/hqwork/clip/HQ_A_30s.mp4` (ngoài Git). QA kỹ thuật PASS (−13,9 LUFS, −1,7 dBTP, BT.709, 720 khung). Đây là upscale 1600×900→1080p, không phải gốc 1080p. Vision 13 hạng mục: 4–6, 5 hạng mục null → **chưa đạt mục tiêu V3** (xem `runs/CP07-V3-hq/README.md`). Không sản xuất 400 phim khi chưa có Tổng Thống duyệt.

# CHECKPOINT · CP09 · Dây chuyền phim dài 2D Dark (2026-12-17)
Mục tiêu: sản xuất hết hàng QUEUE của Master Matrix kinh dị (HOR lô 4→7), mỗi phim 10–30 phút, bằng CPU.
QEDD-001..018 giữ HOLD vì chưa có quyền, không sản xuất. LVD-01..08 và HOR lô 3 đã có trên Studio.
## Đã có
- `studio/longfilm/`, thứ tự chạy cho mỗi phim:
  1. `write.py ID`: Claude viết kịch bản JSON (cảnh, nhịp, thoại, hành động, SFX).
  2. `art.py ID`: Claude vẽ rối SVG có khớp (data-pivot) và nền 4 lớp, cairosvg rasterize.
  3. `plan.py voice ID`: VieNeu lồng tiếng.
  4. `plan.py timeline ID`: dựng timeline theo độ dài thoại.
  5. `render.py ID`: ghép hình bằng PIL, ffmpeg song song theo đoạn, tag BT.709.
  6. `mix.py ID`: thoại, nền môi trường, nhạc u tối và SFX đều tổng hợp bằng numpy; master −14 LUFS / −1,5 dBTP; xuất SRT.
  7. `deliver.py ID`: QA kỹ thuật và Vision, thumbnail, 2 Shorts, mô tả YouTube có chương và công bố AI.
  8. `matrix.py ID`: cập nhật Master Matrix bản riêng.
- Kịch bản, hình vẽ, âm thanh, video và matrix của từng phim nằm trong `private/` (gitignored). Repo chỉ chứa code.
- Tối ưu render:
  - tách cache phóng/nhuộm khỏi cache xoay;
  - cắt part theo alpha bbox;
  - lượng tử góc 1°;
  - đưa vignette và hạt nhiễu sang ffmpeg.
  - Kết quả: khoảng 0,2–0,6 s/khung/tiến trình, thay vì 1,0–1,8.
- Chi phí API khoảng 3–3,6 USD/phim: kịch bản 0,8, hình 2,7. Từ phim 2 hình vẽ chạy effort low.
## Phiên sau
- Chạy tiếp hàng đợi lô 4: HOR-015 → 034 → 025 → 014 → 042 → 047 → 018 → 004 → 036, rồi lô 5–7.
- Mỗi phim xong thì gửi MP4, SRT, thumbnail, Shorts và mô tả cho chủ kênh. Không tự đăng.

# CHECKPOINT · CP10 · Đồng bộ trạng thái QA diễn viên (2026-12-20)
**Trạng thái: ĐÃ GHI NHẬN BÁO CÁO — BLOCKED_MISSING_EVIDENCE cho nghiệm thu CP10.**

## Kết quả theo báo cáo CP10 do chủ dự án cung cấp
- 50/50 diễn viên PASS BASIC (6/10); 0/50 PASS PRODUCTION (≥7/10); 0 FAIL trong báo cáo.
- Báo cáo ghi nhận 200 ảnh Cycles, 3.350 khung mẫu chuyển động và mở lại 50 tệp Blender. D08, D09 là vai câm; chi phí API phát sinh của chặng này được báo là 0 USD.
- Phần tóc, da, khẩu hình và tương tác phức tạp cần nâng dần đến chuẩn sản xuất.

## Đối chiếu GitHub
- Đã có mã kiểm tra CP10 và thăm dò thoại tại commit `1b682001ccd92cb3e52b70af2a16cc93b2545052`.
- Tại mốc đối chiếu `79c88a95`: đủ 50 hồ sơ duy nhất và 50 ảnh QA CP08 theo registry; 50/50 QA_FAILED ở CP08, trung bình 4,32 trên 498 ô điểm đã chấm.
- Bộ review CP10 gốc chưa hiện diện tại `studio/virtual/cast_library/qa/cp10/`. Chưa xác minh điểm, hash, ảnh, motion hay tệp Blender CP10; **0 PASS CP10 được xác minh, 50 chờ đối chiếu** (không phải 50 FAIL CP10).
- Bảng đối chiếu 50 ID: [CP10_QA_SYNC.json](studio/virtual/cast_library/CP10_QA_SYNC.json). Không sửa điểm và trạng thái CP08 trong CAST_REGISTRY hoặc hai workbook khi thiếu dữ liệu gốc.

## Tiếp tục
1. Nhập đúng bộ QA CP10 đã được chủ dự án cho phép chia sẻ (bỏ thông tin vận hành riêng tư, không đẩy video hoặc tệp Blender lớn vào Git).
2. Đối chiếu từng cast_id, đủ 13 tiêu chí, 10 batch × 5 diễn viên, review motion và SHA-256; chạy `test_cp10.py` khi có đủ bundle. Không tính test bị skip là PASS.
3. Sau khi có bằng chứng, cập nhật CAST_REGISTRY, CAST_MASTER_MATRIX, MASTER_MATRIX và checkpoint đồng bộ; tách PASS BASIC ≥6 khỏi PASS PRODUCTION ≥7 theo `qa_policy.py`.
4. Chỉ nâng chất lượng có kiểm thử, không gọi API trả phí hoặc render dài khi chưa được duyệt.
