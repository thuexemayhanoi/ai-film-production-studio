import React from 'react';
import {Composition} from 'remotion';
import {ComicHistory} from './ComicHistory';
export const RemotionRoot: React.FC = () => (
  <Composition id="ComicHistory" component={ComicHistory} durationInFrames={40 * 30} fps={30} width={1920} height={1080} />
);
