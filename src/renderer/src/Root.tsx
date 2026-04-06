import React, { useEffect, useState } from 'react';
import { Composition, continueRender, delayRender, AbsoluteFill } from 'remotion';
import { SceneManager } from './SceneManager';
import mockData from './mock.json';
import { SceneGraph } from './SceneGraph';

// ── Duration computation ───────────────────────────────────────────────────
const FPS = 30;
export const PORTRAIT_WIDTH  = 1080;
export const PORTRAIT_HEIGHT = 1920;
const TAIL_SECONDS = 2;

function computeDurationFrames(sceneGraph: SceneGraph, fps: number): number {
  let maxSeconds = 0;
  for (const seg of sceneGraph.segments) {
    if (seg.endSeconds > maxSeconds) maxSeconds = seg.endSeconds;
    for (const word of seg.words) {
       if (word.endSeconds > maxSeconds) maxSeconds = word.endSeconds;
    }
  }
  return Math.ceil((maxSeconds + TAIL_SECONDS) * fps);
}

const typedMockData = mockData as unknown as SceneGraph;
const durationInFrames = computeDurationFrames(typedMockData, FPS);

// ── Dynamic Font Loader ────────────────────────────────────────────────────
// Since the AI dynamically picks fonts, we cannot statically import them via @remotion/google-fonts.
// We instead inject a Google Fonts link tag and use delayRender.
const FontLoader: React.FC<{ fonts: string[], children: React.ReactNode }> = ({ fonts, children }) => {
  const [loaded, setLoaded] = useState(false);
  const [handle] = useState(() => delayRender("Loading dynamic fonts"));

  useEffect(() => {
    if (!fonts || fonts.length === 0) {
      continueRender(handle);
      setLoaded(true);
      return;
    }

    const families = fonts.map(f => `${f.replace(/ /g, '+')}:ital,wght@0,300;0,400;0,500;0,600;0,700;0,800;0,900;1,400;1,700`).join('&family=');
    const url = `https://fonts.googleapis.com/css2?family=${families}&display=swap`;
    
    const link = document.createElement('link');
    link.href = url;
    link.rel = 'stylesheet';
    
    link.onload = () => {
      // Small delay to ensure the browser has parsed the CSS and applied fonts
      setTimeout(() => {
        continueRender(handle);
        setLoaded(true);
      }, 500); 
    };

    link.onerror = () => {
      console.error("Failed to load Google Fonts:", url);
      continueRender(handle);
      setLoaded(true);
    }

    document.head.appendChild(link);

    // Cleanup
    return () => {
       // Typically in Remotion we don't need to unmount link tags, but good practice
       if (document.head.contains(link)) document.head.removeChild(link);
    }
  }, [fonts, handle]);

  if (!loaded) return null;
  return <>{children}</>;
};

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="KineticTypography"
        component={(props) => (
           <FontLoader fonts={props.sceneGraph.globalFonts}>
              <SceneManager {...props} />
           </FontLoader>
        )}
        durationInFrames={durationInFrames}
        fps={FPS}
        width={PORTRAIT_WIDTH}
        height={PORTRAIT_HEIGHT}
        defaultProps={{
          sceneGraph: typedMockData,
        }}
      />
    </>
  );
};
