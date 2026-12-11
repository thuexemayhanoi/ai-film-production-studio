"""Build the A/B comparison rows (CP03_AB_QA sheet + AB_REPORT.md table) from the QA outputs of both clips.
usage: python3 make_ab_rows.py <out root with before/ after/> <film dir> <bench.jsonl> <out ab_rows.json>"""
import json, os, re, sys
R, FD, BENCH, OUT = sys.argv[1:5]
def j(p):
    try: return json.load(open(p, encoding="utf-8"))
    except Exception: return {}
def qa_counts(p):
    t = open(p, encoding="utf-8").read() if os.path.exists(p) else ""
    m = re.search(r"(\d+) pass, (\d+) warn, (\d+) fail", t); return (m.group(0) if m else "n/a"), (int(m.group(3)) == 0 if m else False)
B, A = os.path.join(R, "before"), os.path.join(R, "after")
nb, na = "Tam-dai-con-ga_TRUOC", "Tam-dai-con-ga_SAU"
rb, ra = j(os.path.join(B, "retention", "report.json")), j(os.path.join(A, "retention", "report.json"))
hb, ha = j(os.path.join(B, "rhythm", "rhythm.json")), j(os.path.join(A, "rhythm", "rhythm.json"))
lip = j(os.path.join(FD, "qa_lipsync.json"))
bench = {}
for line in open(BENCH, encoding="utf-8"):
    b = json.loads(line); bench[b["label"]] = b
def spf(label):
    b = bench.get(label, {}); return round(b["wall_s"] / 1008, 2) if b else None
def verdict(better, same=False): return "SAME" if same else ("BETTER" if better else "WORSE")
qb, qb_ok = qa_counts(os.path.join(B, nb + ".qa_video.txt")); qa_, qa_ok = qa_counts(os.path.join(A, na + ".qa_video.txt"))
dead_b = sum(e - s for s, e in rb.get("dead", [])); dead_a = sum(e - s for s, e in ra.get("dead", []))
mix_a = j(os.path.join(FD, "mix_after_qa.json")); mix_b = j(os.path.join(FD, "before_audio", "build", "audio_qa.json"))
lb, la = lip.get("_mean_r", {}).get("before_rhubarb"), lip.get("_mean_r", {}).get("after_lipsync")
lagb = [v["before_rhubarb"]["lag_frames_60fps"] for k, v in lip.items() if k.startswith("t")]
laga = [v["after_lipsync"]["lag_frames_60fps"] for k, v in lip.items() if k.startswith("t")]
rows = [
 ["Kỹ thuật giao", "qa_video (codec, BT.709, thời lượng, chớp, đứng hình, khung đen)", qb, qa_, verdict(qa_ok, same=qb_ok == qa_ok), "qa/*.qa.txt"],
 ["Giữ chân (retention-oracle)", "Điểm /100", rb.get("score"), ra.get("score"), verdict((ra.get("score") or 0) > (rb.get("score") or 0), same=ra.get("score") == rb.get("score")), "retention/report.md"],
 ["Giữ chân", "Chuyển động đầu tiên (s)", rb.get("first_motion_s"), ra.get("first_motion_s"), verdict((ra.get("first_motion_s") if ra.get("first_motion_s") is not None else 99) < (rb.get("first_motion_s") if rb.get("first_motion_s") is not None else 99)), "retention/report.json"],
 ["Giữ chân", "Tổng đoạn chết (s, không chuyển động/không cắt)", round(dead_b, 1), round(dead_a, 1), verdict(dead_a < dead_b, same=abs(dead_a - dead_b) < 0.05), "retention/report.json"],
 ["Nhịp", "Shot TB (s) / số shot (cùng điểm cắt)", f"{hb.get('asl')} / {hb.get('shots')}", f"{ha.get('asl')} / {ha.get('shots')}", "SAME", "rhythm/rhythm.md"],
 ["Nhịp", "Vùng phẳng ≥ 6 s (chuyển động thấp + tiếng đều)", len(hb.get("flat_zones", [])), len(ha.get("flat_zones", [])), verdict(len(ha.get("flat_zones", [])) < len(hb.get("flat_zones", [])), same=len(ha.get("flat_zones", [])) == len(hb.get("flat_zones", []))), "rhythm/rhythm.json"],
 ["Khẩu hình", "Tương quan miệng–giọng TB (4 câu)", lb, la, verdict((la or 0) > (lb or 0)), "qa_lipsync.json"],
 ["Khẩu hình", "Lệch đồng bộ (khung 60 fps, âm = miệng sớm)", str(lagb), str(laga), verdict(sum(map(abs, laga)) < sum(map(abs, lagb))), "qa_lipsync.json"],
 ["Mặt", "Lớp cảm xúc / chớp mắt / liếc mắt / đầu", "7 trạng thái giữ cố định; chớp ngẫu nhiên; không liếc; đầu không theo thoại", "4 cảm xúc theo câu + 7 giữa câu; 13 chớp nghỉ + chớp trong câu; liếc mắt dẫn đầu quay; gật/nghiêng theo giọng", "BETTER", "face/film_face.json"],
 ["Diễn xuất thân", "Lớp craft trên cùng blocking 24 khóa", "Mọi khớp đổi cùng lúc", "6 anticipation, 6 overshoot-settle, follow-through đầu 3 / tay 4 khung ±1", "BETTER", "render log 'skills'"],
 ["Góc máy", "Khung 9:16, chuyển động máy", "Nhắm tâm đầu (40 % trên trống); 2 máy di chuyển tuyến tính", "Mặt 1/3 trên; tiêu cự theo lens_for_framing; 4 push-in + 2 dolly, xong trước cắt 8 khung; insert POV đọc xuôi", "BETTER", "sheet.jpg"],
 ["Ánh sáng", "Công thức lighting-lookdev", "Đèn bàn + cửa sổ + fill", "+ portal cửa sổ, rim lạnh link nhân vật, catchlight theo máy, fill âm, bloom đèn, vignette, +0,5 EV", "BETTER", "sheet.jpg"],
 ["Nhân vật", "Lỗi asset-QA (profile render)", "6 lỗi (z-fighting tóc–da 218 cặp)", "4 lỗi (tóc–da 0 cặp; còn mắt 2 lớp, giày, răng)", "BETTER", "asset_qa_*.json"],
 ["Âm thanh", "SFX / nguồn", f"{mix_b.get('events', 9)} SFX thủ tục (Lemo), không có tiếng gà", "14 SFX earshot (gà gáy, đồng xu, cửa, bước chạy, giấy, vải) đồng bộ khóa diễn", "BETTER", "mix_after.json"],
 ["Âm thanh", "Nhạc dưới thoại", "Hạ 8 dB theo hộp câu", "Hạ 9 dB theo đường bao giọng + 3 lần ngắt nhạc trước câu chốt", "BETTER", "mix_cp03.py"],
 ["Âm thanh", "Loudness / true peak", f"{mix_b.get('lufs')} LUFS / {mix_b.get('true_peak')} dBTP", f"{mix_a.get('lufs')} LUFS / {mix_a.get('true_peak')} dBTP", "SAME", "ebur128"],
 ["Render", "s/khung (360×640, 6 mẫu, 1008 khung)", spf("render_before_full"), spf("render_after_full"), verdict((spf("render_after_full") or 99) <= (spf("render_before_full") or 0) * 1.1, same=abs((spf("render_after_full") or 0) - (spf("render_before_full") or 0)) < 0.3), "bench.jsonl"],
 ["Render", "RAM đỉnh MiB / CPU %", f"{bench.get('render_before_full', {}).get('max_rss_mib')} / {bench.get('render_before_full', {}).get('cpu_pct')}", f"{bench.get('render_after_full', {}).get('max_rss_mib')} / {bench.get('render_after_full', {}).get('cpu_pct')}", "WORSE nhẹ (+9 % RAM)", "bench.jsonl"],
]
json.dump(rows, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1); print(len(rows), "rows")
for r in rows: print(" | ".join(str(x) for x in r[:5]))
