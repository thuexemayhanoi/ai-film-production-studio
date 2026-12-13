"""CP05 · Đạo diễn phim 6–8 phút "Ông lão đánh cá và con cá vàng" bằng Claude API.

Bước:
  python director.py screenplay   -> out/screenplay.json         (Opus viết kịch bản chuyển thể)
  python director.py engine       -> engine/world.js              (Opus viết engine three.js dùng chung)
  python director.py repair NOTE  -> engine/world.js (sửa, kèm ảnh test trong out/test/*.jpg)
Mọi lời gọi ghi vào out/api_ledger.json; vượt FILM_BUDGET_USD (mặc định 30) thì dừng.
Khoá: ANTHROPIC_API_KEY hoặc CLAUDE_API_KEY trong môi trường. Không in khoá, không in kịch bản ra log CI.
"""
import base64
import json
import os
import re
import sys
import time
from pathlib import Path

import anthropic

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "out"; OUT.mkdir(exist_ok=True)
ENG = ROOT / "engine"; ENG.mkdir(exist_ok=True)
LEDGER = OUT / "api_ledger.json"
MODEL = os.environ.get("FILM_MODEL", "claude-opus-5-5")
PRICE = {"claude-opus-5-5": (4.0, 20.0), "claude-sonnet-5-5": (2.0, 10.0)}
BUDGET = float(os.environ.get("FILM_BUDGET_USD", "30"))


def ledger():
    return json.loads(LEDGER.read_text()) if LEDGER.exists() else {"calls": [], "total_usd": 0.0}


def ask(step, system, content, effort="high", max_tokens=128000):
    led = ledger()
    if led["total_usd"] >= BUDGET:
        sys.exit(f"Dừng: đã dùng ${led['total_usd']:.2f} ≥ ngân sách ${BUDGET}")
    key = os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("CLAUDE_API_KEY")
    client = anthropic.Anthropic(api_key=key, max_retries=4)
    t0 = time.time()
    with client.messages.stream(model=MODEL, max_tokens=max_tokens, system=system,
                                messages=[{"role": "user", "content": content}],
                                thinking={"type": "adaptive"}, output_config={"effort": effort}) as st:
        msg = st.get_final_message()
    if msg.stop_reason == "refusal":
        sys.exit("Model từ chối yêu cầu (refusal)")
    pin, pout = PRICE.get(MODEL, (4.0, 20.0))
    u = msg.usage
    cost = (u.input_tokens * pin + u.output_tokens * pout) / 1e6
    led = ledger()  # đọc lại: có thể nhiều tiến trình chạy song song
    led["calls"].append({"step": step, "model": MODEL, "effort": effort, "in": u.input_tokens, "out": u.output_tokens,
                         "usd": round(cost, 4), "secs": round(time.time() - t0, 1), "stop": msg.stop_reason})
    led["total_usd"] = round(sum(c["usd"] for c in led["calls"]), 4)
    LEDGER.write_text(json.dumps(led, indent=1))
    print(f"[{step}] {u.input_tokens} in / {u.output_tokens} out  ${cost:.3f}  (tổng ${led['total_usd']:.2f})  stop={msg.stop_reason}")
    text = "".join(b.text for b in msg.content if b.type == "text")
    (OUT / f"raw_{step}.txt").write_text(text, encoding="utf-8")
    return text


def fenced(text, lang):
    m = re.findall(rf"```{lang}\s*\n(.*?)```", text, re.S)
    if not m and f"```{lang}" in text:  # khối bị cắt cụt
        sys.exit(f"Khối ```{lang}``` bị cắt cụt (max_tokens) — xem out/raw_*.txt")
    if not m:
        sys.exit(f"Không tìm thấy khối ```{lang}``` trong trả lời")
    return max(m, key=len)


SOURCE = """Truyện thơ của A. Pushkin (1833, phạm vi công cộng). Cốt truyện: ông lão nghèo sống với vợ trong căn chòi
tồi tàn bên biển, 33 năm đánh cá. Ba lần kéo lưới: lần đầu bùn, lần hai rong rêu, lần ba được con cá vàng biết nói.
Cá xin thả, hứa đền ơn; ông thả mà không đòi gì. Vợ mắng, bắt ông ra xin máng lợn mới -> được. Rồi đòi nhà mới -> được.
Rồi đòi làm nhất phẩm phu nhân (dinh thự, kẻ hầu) -> được, bà đánh mắng người hầu, đuổi ông xuống chuồng ngựa.
Rồi đòi làm nữ hoàng (cung điện, quân lính, yến tiệc) -> được, lính đuổi ông đi. Cuối cùng đòi làm Long Vương/bà chúa
biển cả, bắt cá vàng hầu hạ. Mỗi lần ông ra biển, biển càng dữ: gợn sóng -> nổi sóng -> vẩn đục -> đen ngòm -> bão tố.
Lần cuối cá không đáp, lặn xuống. Ông về: lại thấy căn chòi cũ và bà vợ ngồi trước cái máng lợn sứt mẻ."""

SCREEN_SYS = """Bạn là biên kịch và đạo diễn phim hoạt hình 3D cho khán giả thanh niên/người lớn Việt Nam.
Viết chuyển thể NGUYÊN BẢN (không chép câu chữ của bất kỳ bản dịch nào). Tông: điện ảnh, trầm, ẩn dụ về lòng tham,
sự cam chịu và cái giá của im lặng; không trẻ con hoá, không bạo lực máu me, không nội dung nhạy cảm.
Bối cảnh Việt hoá nhẹ: làng chài miền Trung, nón lá, áo bà ba, nhà tranh, thuyền nan; dinh thự và cung điện mang
dáng kiến trúc cổ Việt (mái cong, cột gỗ son, đèn lồng). Bà vợ xưng 'tôi/ông'; ông lão hiền, ít lời."""

SCREEN_TASK = """Nguồn truyện:
{source}

Hãy viết kịch bản phim dài {dur_min}–{dur_max} giây (6–8 phút), 26–34 shot, mỗi shot 8–20 giây.
Trả lời gồm MỘT khối ```json``` duy nhất theo schema:
{{
 "title": str, "logline": str,
 "bible": {{
   "palette": str,
   "characters": {{"fisherman": {{"age":int,"look":str}}, "wife": {{"age":int,"look":str,"states":{{"poor":str,"rich":str,"noble":str,"queen":str}}}}, "fish": {{"look":str}}}},
   "sets": {{"hut":str, "house":str, "mansion":str, "palace":str, "shore":str, "sea":str}}
 }},
 "shots": [{{
   "id":"S01", "dur": float, "act": 1-6,
   "set": "hut|house|mansion|palace|shore|sea",
   "time": "dawn|day|dusk|night",
   "sea_mood": 0-5,            // 0 phẳng lặng xanh .. 5 bão đen (tăng theo mỗi điều ước)
   "wife_state": "poor|rich|noble|queen",
   "actors": ["fisherman","wife","fish","servants","guards"],   // ai xuất hiện
   "action": str,             // diễn tả ngắn, cụ thể, dựng được bằng 3D đơn giản (đi, đứng, ngồi, kéo lưới, chỉ tay, quỳ, cá nhảy lên…)
   "pose": {{"fisherman": "stand|walk|sit|kneel|pull_net|bow|none", "wife": "stand|sit|point|yell|throne|none"}},
   "camera": {{"type":"wide|medium|close|ots|drone|push_in|pull_out|orbit", "subject":"fisherman|wife|fish|set"}},
   "lines": [{{"at": float, "speaker":"narrator|fisherman|wife|fish", "text": str}}],   // at = giây tính từ đầu shot
   "sfx": [{{"type":"waves|wind|gulls|splash|shimmer|thunder|rain|creak|crowd|gong|door|footsteps","at":float}}],
   "music": "calm|wonder|tension|grand|storm|silence"
 }}]
}}
Ràng buộc: tổng thoại tối đa ~2,4 từ/giây của shot; câu ngắn, tự nhiên, đọc thành tiếng hay; người dẫn chuyện
giọng trầm người lớn; mở bằng hình ảnh biển và ông lão, kết bằng cảnh căn chòi và máng lợn vỡ, một câu kết đắt.
Không thoại ở 2 giây đầu và 2 giây cuối phim."""

ENGINE_SYS = """Bạn là technical director viết engine phim 3D bằng three.js r170 (ES module), chạy headless trong Chromium
dùng SwiftShader (CPU, không GPU). Code phải tất định (không Math.random không seed, không Date.now, không đồng hồ),
không tải gì từ mạng, chỉ import 'three' và 'three/addons/...' (đã có importmap). Ưu tiên chất lượng hình điện ảnh
nhưng chi phí render thấp: MeshStandardMaterial/MeshPhysicalMaterial vừa phải, 1 bóng đổ (PCFSoft 2048), fog,
ACESFilmic tone mapping, không post-processing nặng (cho phép UnrealBloomPass nhẹ)."""

ENGINE_TASK = """Đây là kịch bản phim (JSON):
{screenplay}

Viết file `world.js` (một ES module hoàn chỉnh) theo hợp đồng sau:
- `export async function setup(shot, film)` : dựng cảnh cho shot (object trong film.shots), renderer đã có sẵn ở
  `window.R` (THREE.WebGLRenderer, kích thước khung 1920x1080, shadowMap bật). Gắn camera vào `window.CAM`.
- `export function renderFrame(t)` : t = giây tính từ đầu shot (0..shot.dur). Đặt mọi chuyển động theo t rồi gọi
  `window.R.render(scene, camera)` (hoặc composer). Gọi lại với t bất kỳ, thứ tự bất kỳ, phải ra cùng ảnh.
- Dựng THỦ TỤC (không file mô hình ngoài):
  * Nhân vật người: tỷ lệ người lớn thật (đầu ≈ 1/7.5 chiều cao), thân/tay/chân nhiều đoạn bo tròn (CapsuleGeometry,
    LatheGeometry), khớp vai/khuỷu/hông/gối để tạo tư thế trong shot.pose (stand, walk có chu kỳ bước, sit, kneel,
    pull_net, bow, point, yell, throne). KHUÔN MẶT phải dễ nhìn, không méo, không 'đồ chơi': hốc mắt, mũi, lông mày,
    râu bạc cho ông lão, tóc búi cho bà lão, da màu ấm, mắt nhỏ có mí; nhân vật hơi stylized kiểu phim hoạt hình 3D
    người lớn. Môi mở/đóng nhẹ khi nhân vật đang nói (dựa trên shot.lines: speaker + at + độ dài ước lượng 0,32 s/từ).
  * Trang phục theo wife_state (poor: áo vá nâu; rich: áo lụa; noble: áo gấm, trâm vàng; queen: áo long phượng đỏ
    vàng, mũ miện). Ông lão: áo bà ba bạc màu, nón lá.
  * Người hầu/lính: dùng chung mô hình người, đơn giản hơn, xếp hàng.
  * Cá vàng: thân thon, vảy ánh kim (MeshPhysicalMaterial, iridescence), vây đuôi mềm uốn theo t, phát sáng nhẹ.
  * Biển: lưới mặt nước có sóng Gerstner dịch theo t; độ dữ và màu theo sea_mood (0 xanh trong → 5 đen, bọt trắng,
    mưa, chớp). Bầu trời gradient + mây theo time và sea_mood. Bờ cát, đá.
  * Bối cảnh: hut (chòi tranh, máng lợn gỗ vỡ), house (nhà ngói mới), mansion (dinh thự cột son, đèn lồng),
    palace (điện lớn, ngai vàng, thảm đỏ, cột rồng), shore, sea (thuyền nan giữa biển).
  * Camera theo shot.camera.type, chuyển động chậm mượt theo t (dolly/push/orbit), khung hình 16:9 chuẩn điện ảnh,
    chủ thể chiếm ≥ 1/3 khung, đường chân trời đặt theo 1/3, chừa 18% dưới đáy cho phụ đề (không đặt mặt ở đó).
  * Ánh sáng: key ấm + rim lạnh, hoàng hôn/đêm có đèn lồng; tránh cháy sáng (exposure 0.9–1.1).
- Hiệu năng: tổng ≤ 400k tam giác; setup ≤ 20 s; renderFrame ≤ 0,6 s trên SwiftShader 1080p.
Giữ code gọn (khoảng 1200–2000 dòng), dùng hàm dựng chung thay vì lặp. Suy nghĩ ngắn gọn rồi viết code.
Trả lời gồm MỘT khối ```javascript``` duy nhất chứa toàn bộ world.js (không lược bớt)."""

REPAIR_TASK = """Đây là world.js hiện tại:
```javascript
{code}
```
Kết quả render thử các shot (ảnh đính kèm theo thứ tự: {captions}).
Lỗi console/log: {errors}
Ghi chú của đạo diễn: {note}
Sửa world.js để khắc phục mọi vấn đề nhìn thấy (bố cục, mặt nhân vật, ánh sáng, chủ thể bị che/lệch khung, lỗi JS)
mà vẫn giữ hợp đồng setup/renderFrame. Trả lời gồm MỘT khối ```javascript``` chứa TOÀN BỘ world.js mới."""


def main():
    step = sys.argv[1]
    if step == "screenplay":
        txt = ask("screenplay", SCREEN_SYS, SCREEN_TASK.format(source=SOURCE, dur_min=380, dur_max=470), effort="high")
        sp = json.loads(fenced(txt, "json"))
        dur = sum(s["dur"] for s in sp["shots"])
        (OUT / "screenplay.json").write_text(json.dumps(sp, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"screenplay: {len(sp['shots'])} shot, {dur:.0f} s, {sum(len(s['lines']) for s in sp['shots'])} câu thoại")
    elif step == "engine":
        sp = (OUT / "screenplay.json").read_text(encoding="utf-8")
        txt = ask("engine", ENGINE_SYS, ENGINE_TASK.format(screenplay=sp), effort="high")
        (ENG / "world.js").write_text(fenced(txt, "javascript"), encoding="utf-8")
        print("world.js", (ENG / "world.js").stat().st_size, "bytes")
    elif step == "module":
        name = sys.argv[2]
        sp = json.loads((OUT / "screenplay.json").read_text(encoding="utf-8"))
        brief = json.dumps({"bible": sp["bible"], "sets_used": sorted({x["set"] for x in sp["shots"]}),
                            "poses": sorted({v for x in sp["shots"] for v in x["pose"].values()}),
                            "cameras": sorted({x["camera"]["type"] for x in sp["shots"]})}, ensure_ascii=False, indent=1)
        task = (ROOT / "engine" / "CONTRACT.md").read_text(encoding="utf-8")
        txt = ask(f"module_{name}", ENGINE_SYS,
                  f"Tóm tắt phim:\n{brief}\n\nHợp đồng engine (đọc kỹ):\n{task}\n\nNHIỆM VỤ: viết file `{name}.js` đúng hợp đồng trên. "
                  "Gọn (≤ 900 dòng), suy nghĩ ngắn rồi viết code ngay. Trả lời MỘT khối ```javascript``` chứa toàn bộ file.",
                  effort=os.environ.get("FILM_EFFORT", "medium"), max_tokens=64000)
        (ENG / f"{name}.js").write_text(fenced(txt, "javascript"), encoding="utf-8")
        print(f"{name}.js", (ENG / f"{name}.js").stat().st_size, "bytes")
    elif step == "repair":
        mod = sys.argv[2]                       # people|sets|camera
        note = sys.argv[3] if len(sys.argv) > 3 else ""
        f = ENG / f"{mod}.js"
        imgs = sorted((OUT / "test").glob("*.jpg"))
        errors = (OUT / "test" / "errors.txt").read_text() if (OUT / "test" / "errors.txt").exists() else "không"
        content = [{"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                                 "data": base64.b64encode(p.read_bytes()).decode()}} for p in imgs]
        content.append({"type": "text", "text": "Hợp đồng engine:\n" + (ENG / "CONTRACT.md").read_text(encoding="utf-8") + "\n\n" +
                        REPAIR_TASK.replace("world.js", f"{mod}.js").format(code=f.read_text(), captions=", ".join(p.stem for p in imgs),
                                                                            errors=errors[-4000:], note=note)})
        n = len(list(ENG.glob(f"{mod}.v*.js")))
        (ENG / f"{mod}.v{n}.js").write_text(f.read_text())
        txt = ask(f"repair_{mod}{n}", ENGINE_SYS, content, effort=os.environ.get("FILM_EFFORT", "medium"), max_tokens=int(os.environ.get("FILM_MAXTOK", "64000")))
        f.write_text(fenced(txt, "javascript"), encoding="utf-8")
        print(f"{mod}.js", f.stat().st_size, "bytes")

if __name__ == "__main__":
    main()
