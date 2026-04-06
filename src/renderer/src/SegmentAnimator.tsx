import React from 'react';
import { interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { SceneSegment } from './SceneGraph';
import { WordAnimator } from './WordAnimator';

export const SegmentAnimator: React.FC<{ segment: SceneSegment }> = ({ segment }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const startFrame = segment.startSeconds * fps;
  const endFrame = segment.endSeconds * fps;

  const PRE_ROLL = 10;
  const EXIT_FRAMES = 15;

  if (frame < startFrame - PRE_ROLL || frame > endFrame + EXIT_FRAMES) {
    return null;
  }

  // Segment Entrance: Smoothly slide up the entire segment block
  const entrySpring = spring({
    frame: frame - startFrame,
    fps,
    config: { damping: 16, mass: 0.8, stiffness: 100 }
  });

  const entryTranslateY = interpolate(entrySpring, [0, 1], [40, 0]);

  // Segment Exit: Smoothly slide up and fade out to transition to the next scene
  let exitOpacity = 1;
  let exitTranslateY = 0;
  if (frame > endFrame) {
      exitOpacity = interpolate(frame, [endFrame, endFrame + EXIT_FRAMES], [1, 0], {
          extrapolateLeft: 'clamp',
          extrapolateRight: 'clamp'
      });
      // Slide up and away
      exitTranslateY = interpolate(frame, [endFrame, endFrame + EXIT_FRAMES], [0, -50], {
          extrapolateLeft: 'clamp',
          extrapolateRight: 'clamp'
      });
  }

  const baseStyle: React.CSSProperties = {
    position: 'absolute',
    width: '80%',
    height: '100%',
    display: 'flex',
    justifyContent: 'center',
    alignItems: 'center',
    opacity: exitOpacity,
    transform: `translateY(${entryTranslateY + exitTranslateY}px)`,
    willChange: 'transform, opacity'
  };

  if (segment.layoutMode === 'kinetic-word') {
    return (
      <div style={baseStyle}>
        {segment.words.map((word) => (
          <div key={word.id} style={{ position: 'absolute' }}>
            <WordAnimator word={word} layoutMode="kinetic-word" />
          </div>
        ))}
      </div>
    );
  }

  // layoutMode === 'phrase-block'
  return (
    <div style={baseStyle}>
       <div style={{
          display: 'flex',
          flexWrap: 'wrap',
          justifyContent: 'center',
          alignItems: 'center',
          gap: '12px 20px', // Vertical / Horizontal gap
          textAlign: 'center'
       }}>
          {segment.words.map((word) => (
            <WordAnimator key={word.id} word={word} layoutMode="phrase-block" />
          ))}
       </div>
    </div>
  );
};
