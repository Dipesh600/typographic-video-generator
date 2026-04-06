import React from 'react';
import { AbsoluteFill, Audio, staticFile } from 'remotion';
import { SceneGraph } from './SceneGraph';
import { SegmentAnimator } from './SegmentAnimator';

export const SceneManager: React.FC<{ sceneGraph: SceneGraph }> = ({ sceneGraph }) => {
  return (
    <AbsoluteFill style={{ backgroundColor: sceneGraph.backgroundColor || '#0F172A', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center' }}>
      {sceneGraph.audioUrl && <Audio src={staticFile(sceneGraph.audioUrl)} />}

      {/* Render all segments. SegmentAnimator will handle its own active-time logic */}
      {sceneGraph.segments.map((segment) => (
        <SegmentAnimator key={segment.id} segment={segment} />
      ))}
    </AbsoluteFill>
  );
};
