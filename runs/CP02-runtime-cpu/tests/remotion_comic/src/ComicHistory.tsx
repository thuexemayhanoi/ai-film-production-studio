import React from 'react';
import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig, Sequence} from 'remotion';

const FONT = '"DejaVu Sans", sans-serif';
const INK = '#1b1b1b';
const PAPER = '#f4ead5';

const Halftone: React.FC<{color: string}> = ({color}) => (
  <AbsoluteFill style={{backgroundColor: color, backgroundImage: 'radial-gradient(rgba(0,0,0,0.12) 2px, transparent 2.5px)', backgroundSize: '14px 14px'}} />
);

const Caption: React.FC<{text: string; delay?: number}> = ({text, delay = 8}) => {
  const f = useCurrentFrame();
  const {fps} = useVideoConfig();
  const s = spring({frame: f - delay, fps, config: {damping: 14}});
  return (
    <div style={{position: 'absolute', left: 60, top: 50, maxWidth: 1100, padding: '18px 28px', background: '#fff7c2', border: `5px solid ${INK}`,
      fontFamily: FONT, fontSize: 46, fontWeight: 700, color: INK, transform: `scale(${s})`, transformOrigin: 'top left', boxShadow: '8px 8px 0 #1b1b1b'}}>
      {text}
    </div>
  );
};

const River: React.FC<{tide: number}> = ({tide}) => {
  const f = useCurrentFrame();
  const waves = Array.from({length: 9}, (_, i) => {
    const y = 640 + i * 48 + tide;
    const dx = (f * 3 + i * 40) % 240;
    return <path key={i} d={`M ${-240 + dx} ${y} q 60 -18 120 0 t 120 0 t 120 0 t 120 0 t 120 0 t 120 0 t 120 0 t 120 0 t 120 0 t 120 0 t 120 0 t 120 0 t 120 0 t 120 0 t 120 0 t 120 0 t 120 0 t 120 0`} stroke="#ffffff" strokeOpacity={0.55} strokeWidth={4} fill="none" />;
  });
  return (
    <svg width={1920} height={1080} style={{position: 'absolute'}}>
      <rect x={0} y={600 + tide} width={1920} height={600} fill="#3f7fb3" stroke={INK} strokeWidth={6} />
      {waves}
    </svg>
  );
};

const Stakes: React.FC<{reveal: number}> = ({reveal}) => (
  <svg width={1920} height={1080} style={{position: 'absolute'}}>
    {Array.from({length: 14}, (_, i) => {
      const x = 160 + i * 120;
      const top = 700 - reveal * 160 + (i % 3) * 12;
      return (
        <g key={i}>
          <rect x={x} y={top} width={22} height={420} fill="#7a4b26" stroke={INK} strokeWidth={4} />
          <polygon points={`${x - 4},${top} ${x + 26},${top} ${x + 11},${top - 40}`} fill="#9aa3ad" stroke={INK} strokeWidth={4} />
        </g>
      );
    })}
  </svg>
);

const Boat: React.FC<{x: number; y: number; color: string; flip?: boolean; tilt?: number}> = ({x, y, color, flip, tilt = 0}) => (
  <svg width={1920} height={1080} style={{position: 'absolute'}}>
    <g transform={`translate(${x} ${y}) rotate(${tilt}) scale(${flip ? -1 : 1} 1)`}>
      <path d="M -150 0 L 150 0 L 110 60 L -110 60 Z" fill={color} stroke={INK} strokeWidth={6} />
      <rect x={-6} y={-170} width={12} height={170} fill={INK} />
      <path d="M 6 -165 L 120 -60 L 6 -60 Z" fill="#f2f2f2" stroke={INK} strokeWidth={5} />
    </g>
  </svg>
);

const Panel: React.FC<{children: React.ReactNode; dur: number}> = ({children, dur}) => {
  const f = useCurrentFrame();
  const zoom = interpolate(f, [0, dur], [1.0, 1.08]);
  // Hard comic cut between panels: no fade through black (QA flagged 1-frame flashes at 10 s / 20 s).
  return (
    <AbsoluteFill style={{backgroundColor: INK}}>
      <AbsoluteFill style={{margin: 24, border: `8px solid ${INK}`, overflow: 'hidden', background: PAPER}}>
        <AbsoluteFill style={{transform: `scale(${zoom})`}}>{children}</AbsoluteFill>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

export const ComicHistory: React.FC = () => {
  const P = 300; // 10 s per panel
  return (
    <AbsoluteFill style={{backgroundColor: INK}}>
      <Sequence durationInFrames={P}>
        <Panel dur={P}>
          <Halftone color="#f6c66b" />
          <River tide={0} />
          <Boat x={1400} y={600} color="#b33a3a" flip />
          <Boat x={1650} y={640} color="#b33a3a" flip />
          <Caption text="Năm 938 – quân Nam Hán kéo vào sông Bạch Đằng." />
        </Panel>
      </Sequence>
      <Sequence from={P} durationInFrames={P}>
        <Panel dur={P}>
          <Halftone color="#cfe3b8" />
          <Stakes reveal={0} />
          <River tide={0} />
          <Caption text="Ngô Quyền cho cắm cọc gỗ đầu bịt sắt dưới lòng sông." />
        </Panel>
      </Sequence>
      <Sequence from={P * 2} durationInFrames={P}>
        <Panel dur={P}>
          <PanelTide />
        </Panel>
      </Sequence>
      <Sequence from={P * 3} durationInFrames={P}>
        <Panel dur={P}>
          <Halftone color="#f4ead5" />
          <AbsoluteFill style={{justifyContent: 'center', alignItems: 'center', fontFamily: FONT}}>
            <div style={{fontSize: 120, fontWeight: 800, color: INK, textShadow: '6px 6px 0 #e0a030'}}>CHIẾN THẮNG</div>
            <div style={{fontSize: 64, fontWeight: 700, color: INK, marginTop: 20}}>Bạch Đằng · 938</div>
            <div style={{fontSize: 34, color: '#444', marginTop: 40}}>Comic History – bản thử kỹ thuật</div>
          </AbsoluteFill>
        </Panel>
      </Sequence>
    </AbsoluteFill>
  );
};

const PanelTide: React.FC = () => {
  const f = useCurrentFrame();
  const tide = interpolate(f, [0, 150], [0, 160], {extrapolateRight: 'clamp'});
  const reveal = interpolate(f, [0, 150], [0, 1], {extrapolateRight: 'clamp'});
  const tilt = interpolate(f, [120, 220], [0, 22], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  return (
    <>
      <Halftone color="#f0a58a" />
      <River tide={tide} />
      <Stakes reveal={reveal} />
      <Boat x={760} y={600 + tide * 0.6} color="#b33a3a" flip tilt={tilt} />
      <Boat x={1180} y={620 + tide * 0.6} color="#b33a3a" flip tilt={-tilt} />
      <Caption text="Thủy triều rút – thuyền giặc mắc cọc, vỡ trận." />
    </>
  );
};
