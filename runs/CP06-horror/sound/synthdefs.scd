// CP06 Horror · bộ nhạc cụ SuperCollider tự viết (không mẫu âm thanh bên ngoài).
// Mọi âm thanh được tổng hợp thuần bằng thuật toán => output thuộc quyền studio.
// Quy ước: mọi SynthDef có out, amp, pan, dur (giây) và tự giải phóng (doneAction:2).
// Tham số "seed" để Rand/LFNoise tất định: dùng RandSeed ở đầu.

~defs = [

// ---------- NỀN / DRONE ----------
SynthDef(\drone, {|out=0, amp=0.2, dur=20, f=55, det=0.6, cut=900, move=0.07, seed=1, atk=4, rel=5|
	var env, sig, lfo;
	RandSeed.ir(1, seed);
	env = EnvGen.kr(Env([0,1,1,0],[atk, (dur-atk-rel).max(0.1), rel],\sin), doneAction:2);
	lfo = LFNoise2.kr(move!2).range(0.4, 1.6);
	sig = Mix.fill(5, {|i| Saw.ar(f * [1, 1.5, 2, 2.997, 4.01][i] * (1 + Rand(det.neg, det)*0.01)) * [1, 0.5, 0.35, 0.2, 0.1][i]});
	sig = sig + (SinOsc.ar(f*0.5) * 0.6);
	sig = RLPF.ar(sig!2 * [1, 1.01], cut * lfo, 0.35);
	sig = sig + (LPF.ar(BrownNoise.ar(0.15!2), 300));
	Out.ar(out, Splay.ar(sig) * env * amp);
}),

SynthDef(\rumble, {|out=0, amp=0.3, dur=15, f=32, seed=2, atk=3, rel=4|
	var env, sig;
	RandSeed.ir(1, seed);
	env = EnvGen.kr(Env([0,1,1,0],[atk, (dur-atk-rel).max(0.1), rel]), doneAction:2);
	sig = LPF.ar(BrownNoise.ar([1,1]), LFNoise1.kr(0.2).range(60, 180)) * 1.5;
	sig = sig + SinOsc.ar(f * LFNoise1.kr(0.1).range(0.97, 1.03), 0, 0.5);
	Out.ar(out, sig * env * amp);
}),

SynthDef(\pad_cluster, {|out=0, amp=0.15, dur=20, f=110, spread=0.03, seed=3, atk=6, rel=6, bright=1800|
	var env, sig;
	RandSeed.ir(1, seed);
	env = EnvGen.kr(Env([0,1,1,0],[atk, (dur-atk-rel).max(0.1), rel],\sin), doneAction:2);
	sig = Mix.fill(8, {|i| var r = [1, 1.0595, 1.1225, 1.4983, 1.5874, 2, 2.1189, 2.9966][i];
		Pan2.ar(VarSaw.ar(f*r*(1+Rand(spread.neg,spread)*0.1), 0, LFNoise1.kr(0.1).range(0.2,0.8)), Rand(-0.8,0.8), 0.15)});
	sig = LPF.ar(sig, LFNoise2.kr(0.05).range(bright*0.4, bright));
	Out.ar(out, sig * env * amp);
}),

SynthDef(\wind, {|out=0, amp=0.25, dur=20, seed=4, gust=0.15, cut=700, atk=3, rel=4|
	var env, sig, g;
	RandSeed.ir(1, seed);
	env = EnvGen.kr(Env([0,1,1,0],[atk, (dur-atk-rel).max(0.1), rel]), doneAction:2);
	g = LFNoise2.kr(gust!2).range(0.2, 1);
	sig = BPF.ar(PinkNoise.ar([1,1]), cut * g * 1.6 + 120, 0.25) * g * 2;
	sig = sig + (HPF.ar(WhiteNoise.ar(0.02!2), 4000) * g.squared);
	Out.ar(out, sig * env * amp);
}),

SynthDef(\rain, {|out=0, amp=0.25, dur=20, dens=400, seed=5, atk=2, rel=3|
	var env, sig;
	RandSeed.ir(1, seed);
	env = EnvGen.kr(Env([0,1,1,0],[atk, (dur-atk-rel).max(0.1), rel]), doneAction:2);
	sig = BPF.ar(Dust.ar([dens, dens]) * 0.6, LFNoise0.kr([20,23]).range(2000, 7000), 0.5);
	sig = sig + LPF.ar(PinkNoise.ar(0.25!2), 3500);
	Out.ar(out, sig * env * amp);
}),

SynthDef(\insects, {|out=0, amp=0.12, dur=20, rate=18, f=4800, seed=6, atk=2, rel=3|
	// côn trùng đêm, dế
	var env, sig;
	RandSeed.ir(1, seed);
	env = EnvGen.kr(Env([0,1,1,0],[atk, (dur-atk-rel).max(0.1), rel]), doneAction:2);
	sig = Mix.fill(4, {|i| var c = LFPulse.kr(rate*Rand(0.8,1.3), 0, 0.4) * LFPulse.kr(Rand(0.3,0.9), 0, Rand(0.3,0.7));
		Pan2.ar(SinOsc.ar(f*Rand(0.85,1.2)) * Lag.kr(c, 0.004), Rand(-0.9,0.9), 0.25)});
	Out.ar(out, sig * env * amp);
}),

// ---------- NHẠC CỤ DÂN GIAN VIỆT (tổng hợp) ----------
SynthDef(\danbau, {|out=0, amp=0.3, pan=0, dur=3, f=220, bend=0.0, bendt=0.6, harm=2, vib=5, vibd=0.012|
	// đàn bầu: gảy tại nút bồi âm (harm) + cần uốn cao độ (bend, quãng bán cung)
	var env, freq, sig, ex;
	freq = f * harm * EnvGen.kr(Env([1, 1, (2**(bend/12))], [0.15, bendt], \sin));
	freq = freq * (1 + SinOsc.kr(vib * Line.kr(0.5, 1.2, dur), 0, Line.kr(0, vibd, dur*0.6)));
	ex = Decay2.ar(Impulse.ar(0), 0.002, 0.02) * PinkNoise.ar(0.6);
	sig = CombL.ar(ex, 0.05, 1/freq, dur*1.2);
	sig = sig + (SinOsc.ar(freq, 0, 0.5) * EnvGen.kr(Env.perc(0.005, dur*0.9)));
	sig = LPF.ar(sig, freq * 6) ;
	env = EnvGen.kr(Env([0,1,0.6,0],[0.005, dur*0.5, dur*0.5], -3), doneAction:2);
	Out.ar(out, Pan2.ar(sig * env * amp, pan));
}),

SynthDef(\dannhi, {|out=0, amp=0.25, pan=0, dur=3, f=440, f2=440, glide=0.8, vib=5.5, vibd=0.015|
	// đàn nhị: dây kéo, mũi vĩ, luyến (f -> f2)
	var env, freq, sig, bow;
	freq = EnvGen.kr(Env([f, f, f2], [dur*0.35, glide], \sin));
	freq = freq * (1 + SinOsc.kr(vib, 0, vibd * EnvGen.kr(Env([0,0,1],[0.3, dur*0.4]))));
	bow = LFNoise2.kr(8).range(0.85, 1.0);
	sig = Saw.ar(freq) * bow + (Pulse.ar(freq, 0.3, 0.3));
	sig = BPF.ar(sig, [freq*2, 1200, 2700], [0.6, 0.5, 0.4], [1, 0.8, 0.4]).sum;
	sig = sig + (BPF.ar(PinkNoise.ar(0.06), freq*3, 0.3));
	env = EnvGen.kr(Env([0,1,0.85,0],[0.12, dur-0.5, 0.38], \sin), doneAction:2);
	Out.ar(out, Pan2.ar(sig * env * amp, pan));
}),

SynthDef(\sao, {|out=0, amp=0.25, pan=0, dur=2, f=660, f2=660, vib=5, breath=0.25|
	// sáo trúc
	var env, freq, sig;
	freq = EnvGen.kr(Env([f, f, f2],[dur*0.5, dur*0.3], \sin)) * (1 + SinOsc.kr(vib, 0, 0.008));
	sig = SinOsc.ar(freq) + (SinOsc.ar(freq*2, 0, 0.15)) + (SinOsc.ar(freq*3, 0, 0.05));
	sig = sig + BPF.ar(WhiteNoise.ar(breath), freq*1.5, 0.4);
	env = EnvGen.kr(Env([0,1,0.8,0],[0.08, dur-0.4, 0.32], \sin), doneAction:2);
	Out.ar(out, Pan2.ar(sig * env * amp, pan));
}),

SynthDef(\mo, {|out=0, amp=0.4, pan=0, f=900|
	// mõ gỗ chùa
	var sig = Klank.ar(`[[1, 2.31, 3.84], [1, 0.4, 0.15], [0.12, 0.06, 0.03]], Decay.ar(Impulse.ar(0), 0.003, WhiteNoise.ar(0.3)), f);
	DetectSilence.ar(sig, 0.0005, 0.2, doneAction:2);
	Out.ar(out, Pan2.ar(sig * amp, pan));
}),

SynthDef(\chuong, {|out=0, amp=0.3, pan=0, f=180, decay=9|
	// chuông chùa đồng: phổ không điều hòa, tắt dài
	var ex = Decay.ar(Impulse.ar(0), 0.01, PinkNoise.ar(0.5));
	var sig = Klank.ar(`[[0.5, 1, 1.19, 1.56, 2.0, 2.51, 2.66, 3.01, 4.1], [0.6,1,0.6,0.5,0.4,0.3,0.25,0.2,0.1], decay*[1.4,1,0.8,0.6,0.5,0.4,0.35,0.3,0.2]], ex, f);
	sig = sig * (1 + SinOsc.kr(1.3, 0, 0.15));
	DetectSilence.ar(sig, 0.0002, 0.5, doneAction:2);
	Out.ar(out, Pan2.ar(sig * amp * 0.25, pan));
}),

SynthDef(\chieng, {|out=0, amp=0.35, pan=0, f=95, decay=6|
	// chiêng/cồng: có núm, cao độ chùng nhẹ sau khi đánh
	var ex = Decay2.ar(Impulse.ar(0), 0.004, 0.05, BrownNoise.ar(1));
	var bend = EnvGen.kr(Env([1.04, 1], [0.4], -4));
	var sig = Klank.ar(`[[1, 1.52, 2.0, 2.47, 3.1, 4.3], [1, 0.5, 0.6, 0.3, 0.2, 0.1], decay*[1, 0.7, 0.6, 0.4, 0.3, 0.2]], ex, f*bend);
	DetectSilence.ar(sig, 0.0002, 0.5, doneAction:2);
	Out.ar(out, Pan2.ar(sig * amp * 0.3, pan));
}),

SynthDef(\trong, {|out=0, amp=0.5, pan=0, f=70, decay=0.8|
	// trống da
	var env = EnvGen.kr(Env.perc(0.002, decay), doneAction:2);
	var sig = SinOsc.ar(f * EnvGen.kr(Env([2.2, 1], [0.06], -4))) * env;
	sig = sig + (BPF.ar(WhiteNoise.ar, 1800, 0.5) * EnvGen.kr(Env.perc(0.001, 0.05)) * 0.4);
	Out.ar(out, Pan2.ar(sig * amp, pan));
}),

SynthDef(\voice_ru, {|out=0, amp=0.2, pan=0, dur=3, f=330, f2=300, vow=0, breathy=0.4|
	// tiếng "à ơi" ru con (formant tổng hợp, không phải người thật)
	var env, freq, src, sig, fm;
	freq = EnvGen.kr(Env([f, f, f2],[dur*0.5, dur*0.4], \sin)) * (1 + SinOsc.kr(5, 0, 0.012));
	src = Blip.ar(freq, 30) * (1-breathy) + (PinkNoise.ar(breathy*0.5));
	fm = Select.kr(vow, [[800, 1150, 2900], [500, 900, 2500], [350, 1900, 2600]]);  // a / ơ / i
	sig = Mix(BPF.ar(src, Lag.kr(fm, 0.3), [0.08, 0.1, 0.12], [1, 0.6, 0.25]));
	env = EnvGen.kr(Env([0,1,0.9,0],[0.25, dur-0.85, 0.6], \sin), doneAction:2);
	Out.ar(out, Pan2.ar(sig * env * amp * 3, pan));
}),

// ---------- TIẾNG ĐỘNG KINH DỊ ----------
SynthDef(\whisper, {|out=0, amp=0.25, pan=0, dur=2.5, rate=7, seed=7, pmove=0.5|
	var env, sig, fm, gate;
	RandSeed.ir(1, seed);
	gate = Lag.kr(LFPulse.kr(rate*LFNoise0.kr(3).range(0.6,1.3), 0, 0.55), 0.03);
	fm = LFNoise0.kr(rate).range(0, 1);
	sig = Mix(BPF.ar(WhiteNoise.ar, [fm.linexp(0,1,500,900), fm.linexp(0,1,1100,2400), 3000], [0.12, 0.15, 0.2], [1, 0.8, 0.4])) * gate;
	sig = sig + HPF.ar(WhiteNoise.ar(0.15) * gate, 5000);
	env = EnvGen.kr(Env([0,1,1,0],[0.2, dur-0.6, 0.4]), doneAction:2);
	Out.ar(out, Pan2.ar(sig * env * amp * 2, (pan + LFNoise1.kr(0.4, pmove)).clip(-1,1)));
}),

SynthDef(\heartbeat, {|out=0, amp=0.6, dur=8, bpm=60, accel=1.4|
	var env = EnvGen.kr(Env([0,1,1,0],[0.5, dur-1, 0.5]), doneAction:2);
	var rate = Line.kr(bpm, bpm*accel, dur) / 60;
	var t1 = Impulse.kr(rate), t2 = DelayN.kr(t1, 1, 0.22);
	var beat = {|t, g| SinOsc.ar(EnvGen.kr(Env([90, 45],[0.08]), t)) * EnvGen.kr(Env.perc(0.005, 0.14), t) * g};
	var sig = LPF.ar(beat.(t1, 1) + beat.(t2, 0.6), 160);
	Out.ar(out, (sig * env * amp)!2);
}),

SynthDef(\creak, {|out=0, amp=0.3, pan=0, dur=2.5, f=120, f2=60, rough=40, seed=8|
	// bản lề cửa gỗ / sàn kẽo kẹt: ma sát dính-trượt
	var env, freq, stick, sig;
	RandSeed.ir(1, seed);
	freq = EnvGen.kr(Env([f, f*1.3, f2],[dur*0.4, dur*0.6], \sin)) * LFNoise1.kr(rough).range(0.9, 1.1);
	stick = Impulse.ar(freq) * LFNoise1.kr(15).range(0.3, 1);
	sig = Klank.ar(`[[1, 2.7, 4.4, 6.1], [1, 0.5, 0.3, 0.2], [0.05, 0.03, 0.02, 0.01]], stick, 400);
	sig = HPF.ar(sig, 150);
	env = EnvGen.kr(Env([0,1,1,0],[0.05, dur-0.3, 0.25]), doneAction:2);
	Out.ar(out, Pan2.ar(sig * env * amp * 0.5, pan));
}),

SynthDef(\step, {|out=0, amp=0.4, pan=0, f=180, surface=0|
	// bước chân trên gỗ (0) hoặc đất/lá (1)
	var ex = Decay2.ar(Impulse.ar(0), 0.002, 0.04, WhiteNoise.ar(1));
	var wood = Klank.ar(`[[1, 2.2, 3.7], [1, 0.4, 0.2], [0.08, 0.05, 0.03]], ex, f);
	var dirt = LPF.ar(ex * 2, 1500) + (BPF.ar(Dust.ar(300) * EnvGen.kr(Env.perc(0.001, 0.12)), 3000, 0.5));
	var sig = SelectX.ar(surface, [wood * 0.5, dirt]);
	DetectSilence.ar(sig, 0.0005, 0.1, doneAction:2);
	Out.ar(out, Pan2.ar(sig * amp, pan));
}),

SynthDef(\knock, {|out=0, amp=0.5, pan=0, f=140|
	var ex = Decay2.ar(Impulse.ar(0), 0.001, 0.02, BrownNoise.ar(2));
	var sig = Klank.ar(`[[1, 1.9, 3.1, 4.6], [1, 0.6, 0.3, 0.2], [0.15, 0.1, 0.06, 0.04]], ex, f);
	DetectSilence.ar(sig, 0.0005, 0.1, doneAction:2);
	Out.ar(out, Pan2.ar(LPF.ar(sig, 2500) * amp, pan));
}),

SynthDef(\drip, {|out=0, amp=0.3, pan=0, f=1400|
	var env = EnvGen.kr(Env.perc(0.001, 0.25), doneAction:2);
	var sig = SinOsc.ar(f * EnvGen.kr(Env([0.6, 1.4], [0.06], 3))) * env;
	Out.ar(out, Pan2.ar(sig * amp, pan));
}),

SynthDef(\gecko, {|out=0, amp=0.3, pan=0, f=1100, n=5|
	// tắc kè: tiếng "tắc" rồi chuỗi "kè" chậm dần
	var t = TDuty.kr(Dseq([0, 0.55] ++ ({|i| 0.45 + (i*0.06)}!7), 1), 0, 1);
	var note = Demand.kr(t, 0, Dseq([1.25] ++ (1!8), 1));
	var env = EnvGen.kr(Env([1,1,0],[0.55 + (n*0.5), 0.3]), doneAction:2);
	var sig = Saw.ar(f * note * EnvGen.kr(Env([1.15, 0.9], [0.18]), t)) * EnvGen.kr(Env.perc(0.01, 0.22), t);
	sig = BPF.ar(sig, f*2, 0.6) * 2;
	Out.ar(out, Pan2.ar(sig * env * amp, pan));
}),

SynthDef(\owl, {|out=0, amp=0.25, pan=0, f=380|
	var t = Impulse.kr(0) + DelayN.kr(Impulse.kr(0), 1, 0.9);
	var sig = SinOsc.ar(f * EnvGen.kr(Env([1, 1.06, 0.92],[0.1, 0.35]), t)) * EnvGen.kr(Env([0,1,0],[0.08,0.45], \sin), t);
	sig = LPF.ar(sig + (BPF.ar(PinkNoise.ar(0.05), f, 0.2)), 1200);
	DetectSilence.ar(sig, 0.0005, 1.5, doneAction:2);
	Out.ar(out, Pan2.ar(sig * amp, pan));
}),

SynthDef(\howl, {|out=0, amp=0.2, pan=0, dur=4, f=420|
	// chó tru xa
	var freq = EnvGen.kr(Env([f*0.8, f*1.25, f*1.1, f*0.7],[dur*0.3, dur*0.4, dur*0.3], \sin)) * (1 + SinOsc.kr(5.5, 0, 0.02));
	var sig = Mix(BPF.ar(Saw.ar(freq), [freq*2, 1100, 2400], [0.3, 0.4, 0.5], [1, 0.5, 0.2]));
	var env = EnvGen.kr(Env([0,1,0.8,0],[0.4, dur-1.4, 1], \sin), doneAction:2);
	Out.ar(out, Pan2.ar(LPF.ar(sig, 2500) * env * amp, pan));
}),

SynthDef(\thunder, {|out=0, amp=0.5, dur=7, seed=9|
	var env, sig;
	RandSeed.ir(1, seed);
	env = EnvGen.kr(Env([0,1,0.5,0],[0.02, 0.8, dur-0.82], -4), doneAction:2);
	sig = LPF.ar(BrownNoise.ar([1,1]) * (1 + (Dust.kr(18) * 3).lag(0.05)), XLine.kr(4000, 200, dur*0.6));
	Out.ar(out, sig * env * amp);
}),

SynthDef(\static, {|out=0, amp=0.15, pan=0, dur=3, seed=10|
	// radio/TV nhiễu, sóng chập chờn
	var env, sig;
	RandSeed.ir(1, seed);
	env = EnvGen.kr(Env([0,1,1,0],[0.05, dur-0.2, 0.15]), doneAction:2);
	sig = BPF.ar(WhiteNoise.ar, 2500, 1.5) * LFPulse.kr(LFNoise0.kr(6).range(4, 40), 0, 0.7).lag(0.002);
	sig = sig + (SinOsc.ar(LFNoise0.kr(2).range(300, 1600), 0, 0.15) * LFNoise0.kr(3).range(0,1));
	Out.ar(out, Pan2.ar(sig * env * amp, pan));
}),

SynthDef(\scrape, {|out=0, amp=0.3, pan=0, dur=2, f=900, seed=11|
	// móng cào lên gỗ/kính
	var env, sig;
	RandSeed.ir(1, seed);
	env = EnvGen.kr(Env([0,1,1,0],[0.05, dur-0.25, 0.2]), doneAction:2);
	sig = RHPF.ar(PinkNoise.ar * LFNoise1.kr(30).range(0.2,1), XLine.kr(f, f*1.8, dur) * LFNoise1.kr(12).range(0.9,1.1), 0.05);
	Out.ar(out, Pan2.ar(sig * env * amp * 0.5, pan));
}),

SynthDef(\breath, {|out=0, amp=0.25, pan=0, dur=3, rate=0.6|
	var env = EnvGen.kr(Env([0,1,1,0],[0.2, dur-0.5, 0.3]), doneAction:2);
	var ph = LFTri.kr(rate).range(0, 1).squared;
	var sig = BPF.ar(PinkNoise.ar, ph.linexp(0, 1, 600, 1500), 0.8) * ph;
	Out.ar(out, Pan2.ar(sig * env * amp * 2, pan));
}),

SynthDef(\stinger, {|out=0, amp=0.5, f=55, dur=3|
	// "jump scare": cụm nốt nghịch + nhiễu bùng + sub
	var env = EnvGen.kr(Env([0,1,0.4,0],[0.005, 0.4, dur-0.4], -5), doneAction:2);
	var sig = Mix.fill(6, {|i| Saw.ar(f * [4, 4.24, 5.66, 6, 8.48, 11.3][i] * LFNoise1.kr(8).range(0.99,1.01))}) * 0.15;
	sig = sig + (HPF.ar(WhiteNoise.ar(0.5), 2000) * EnvGen.kr(Env.perc(0.001, 0.25)));
	sig = sig + (SinOsc.ar(f * EnvGen.kr(Env([2, 0.7],[0.3]))) * 0.8);
	Out.ar(out, (sig * env * amp)!2);
}),

SynthDef(\riser, {|out=0, amp=0.35, dur=6, f=80, f2=640, seed=12|
	// căng thẳng dâng lên trước cao trào
	var env, freq, sig;
	RandSeed.ir(1, seed);
	env = EnvGen.kr(Env([0,1,0],[dur*0.98, 0.02], 3), doneAction:2);
	freq = XLine.kr(f, f2, dur);
	sig = Mix.fill(4, {|i| Saw.ar(freq * (1 + (i*0.0125)) * [1, 1.5, 2.12, 3][i])}) * 0.2;
	sig = sig + (BPF.ar(WhiteNoise.ar(0.6), freq*4, 0.5));
	sig = RLPF.ar(sig, XLine.kr(300, 7000, dur), 0.3);
	Out.ar(out, Splay.ar([sig, DelayN.ar(sig, 0.02, 0.013)]) * env * amp);
}),

SynthDef(\reverse_swell, {|out=0, amp=0.35, f=110, dur=2.5|
	// tiếng hút ngược trước khi ma hiện
	var env = EnvGen.kr(Env([0.0001, 1, 0],[dur-0.02, 0.02], [6, 0]), doneAction:2);
	var sig = Klank.ar(`[[1, 1.19, 1.56, 2.0, 2.51], [1, 0.6, 0.5, 0.4, 0.3], [2,2,2,2,2]], PinkNoise.ar(0.02!2), f);
	Out.ar(out, sig * env * amp);
}),

SynthDef(\sub_hit, {|out=0, amp=0.6, f=40|
	var env = EnvGen.kr(Env.perc(0.005, 2.5, 1, -6), doneAction:2);
	var sig = SinOsc.ar(f * EnvGen.kr(Env([2.5, 1], [0.12], -6))) * env;
	Out.ar(out, (sig * amp)!2);
}),

SynthDef(\glass, {|out=0, amp=0.3, pan=0, f=2300|
	// ly/ chén sứ lách cách, rung lâu
	var ex = Decay.ar(Impulse.ar(0), 0.001, WhiteNoise.ar(0.4));
	var sig = Klank.ar(`[[1, 2.76, 5.4, 8.9], [1, 0.4, 0.2, 0.1], [1.8, 1.2, 0.7, 0.4]], ex, f);
	DetectSilence.ar(sig, 0.0003, 0.3, doneAction:2);
	Out.ar(out, Pan2.ar(sig * amp * 0.3, pan));
}),

SynthDef(\clock, {|out=0, amp=0.25, pan=0, dur=8, rate=1|
	var env = EnvGen.kr(Env([1,1,0],[dur-0.1, 0.1]), doneAction:2);
	var t = Impulse.ar(rate*2);
	var sig = Klank.ar(`[[1, 2.4, 3.9], [1, 0.4, 0.2], [0.03, 0.02, 0.01]], t * Select.ar(PulseCount.ar(t) % 2, [K2A.ar(1), K2A.ar(0.7)]), Select.kr(LFPulse.kr(rate, 0, 0.5), [2600, 3100]));
	Out.ar(out, Pan2.ar(sig * env * amp, pan));
}),

SynthDef(\water, {|out=0, amp=0.2, dur=20, seed=13, atk=2, rel=3|
	// sông/ao: nước vỗ
	var env, sig;
	RandSeed.ir(1, seed);
	env = EnvGen.kr(Env([0,1,1,0],[atk, (dur-atk-rel).max(0.1), rel]), doneAction:2);
	sig = LPF.ar(PinkNoise.ar([1,1]), LFNoise2.kr([0.3,0.35]).range(300, 1200)) * LFNoise2.kr([0.5,0.6]).range(0.3, 1);
	sig = sig + (BPF.ar(Dust.ar([6,7]), LFNoise0.kr(4).range(500,1500), 0.2) * 2);
	Out.ar(out, sig * env * amp);
}),

SynthDef(\fire, {|out=0, amp=0.2, dur=20, seed=14, atk=1, rel=2|
	// đèn dầu/ bếp lửa lách tách
	var env, sig;
	RandSeed.ir(1, seed);
	env = EnvGen.kr(Env([0,1,1,0],[atk, (dur-atk-rel).max(0.1), rel]), doneAction:2);
	sig = LPF.ar(BrownNoise.ar([0.5,0.5]), 500) + (HPF.ar(Dust.ar([12,14]), 1500) * 1.5);
	Out.ar(out, sig * env * amp);
}),

];

~defs.do(_.store);
