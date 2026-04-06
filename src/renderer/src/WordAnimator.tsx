import React from 'react';
import { interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { SceneWord, SegmentLayoutMode } from './SceneGraph';

// ── Premium Physics Profiles ───────────────────────────────────────────────
const PHYSICS: Record<string, { mass: number; damping: number; stiffness: number }> = {
  aggressive: { mass: 1.5, damping: 10, stiffness: 220 }, // Less stiff slam
  snappy:     { mass: 0.6, damping: 12, stiffness: 150 }, // Smoother pop
  float:      { mass: 2.5, damping: 20, stiffness:  30 }, // Silky drift
  smooth:     { mass: 1.2, damping: 14, stiffness:  80 }, // Very smooth glide
};

// Font weight string → CSS numeric
const WEIGHT_MAP: Record<string, number> = {
  Black: 900, ExtraBold: 800, Bold: 700, SemiBold: 600, Medium: 500, Regular: 400,
};

// Start and End Tracking maps for interpolation
const TRACKING_START: Record<string, number> = {
  aggressive: 0.05, // Start wide
  snappy:     0.02,
  smooth:     0.02,
  float:      0.08,
};

const TRACKING_END: Record<string, number> = {
  aggressive: -0.05, // Snap tight
  snappy:     -0.01,
  smooth:     0.0,
  float:      0.04,
};

function isAccentColor(color: string) {
    if (!color) return false;
    const upp = color.toUpperCase();
    return !['#F8FAFC', '#94A3B8', '#FFFFFF', '#000000', '#0F172A'].includes(upp);
}

// Phase 4: Mathematical Typographic Scaling (Golden Ratio)
const BASE_FONT_SIZE = 50;
const MODULAR_RATIO = 1.618;

function computeFontSize(level: number): number {
    return Math.round(BASE_FONT_SIZE * Math.pow(MODULAR_RATIO, level));
}

export const WordAnimator: React.FC<WordAnimatorProps> = ({ word, layoutMode }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const startFrame = word.startSeconds * fps;
  const endFrame   = word.endSeconds   * fps;

  const PRE_ROLL = 4; // frames before startFrame to begin spring warmup
  const EXIT_FRAMES = 8; // frames for fade-out after endSeconds

  // Early exit — nothing to render yet
  if (frame < startFrame - PRE_ROLL) return null;

  // High-end kinetic typography uses absolute Match Cuts.
  // If the layout is kinetic-word, the word must vanish INSTANTLY at its endFrame so the next word doesn't double-expose.
  if (layoutMode === 'kinetic-word' && frame >= endFrame) return null;

  const intent = word.intent || 'smooth';
  const physics = PHYSICS[intent] ?? PHYSICS.smooth;
  const isAccent = isAccentColor(word.color);

  // High modular scale equates to a Highlight hook
  const scaleLevel = word.modularScaleLevel ?? 0;
  const isHighlight = scaleLevel >= 2;

  const fontSize = computeFontSize(scaleLevel);

  // ── Entry spring ─────────────────────────────────────────────────────────
  const entrySpring = spring({
    frame: frame - startFrame,
    fps,
    config: physics,
  });

  // ── Opacity ──────────────────────────────────────────────────────────────
  let opacity = 1;

  if (frame < startFrame + 4) {
      opacity = interpolate(frame, [startFrame, startFrame + 4], [0, 1], {
        extrapolateLeft: 'clamp',
        extrapolateRight: 'clamp',
      });
  } // Removed fade-out for kinetic-word since it instantly vanishes on match cut

  // ── Entry scale (Wrapper) ─────────────────────────────────────────────────
  // We apply a gentle scale on the whole item to give it some 'pop'
  const wrapperScaleFrom = isHighlight ? 0.6 : 0.9;
  const wrapperScale = interpolate(entrySpring, [0, 1], [wrapperScaleFrom, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

  // ── Phase 1: MASKING & REVEAL ─────────────────────────────────────────────
  // The inner div slides up from exactly below its bounding box (Y: 100%) to 0%
  const startY = 110; // Start at 110% translation
  const endY = 0;
  const innerTranslateY = interpolate(entrySpring, [0, 1], [startY, endY], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

  // ── Phase 1: Kerning/Tracking Animation ───────────────────────────────────
  const tStart = TRACKING_START[intent] ?? 0;
  const tEnd = TRACKING_END[intent] ?? 0;
  const trackingEms = interpolate(entrySpring, [0, 1], [tStart, tEnd], {
     extrapolateLeft: 'clamp',
     extrapolateRight: 'clamp',
  });

  // ── Blur ──────────────────────────────────────────────────────────────────
  const blurRadius = (isHighlight && intent === 'aggressive')
    ? interpolate(entrySpring, [0, 0.6, 1], [15, 3, 0], {
        extrapolateLeft: 'clamp',
        extrapolateRight: 'clamp',
      })
    : 0;

  // ── Glow ──────────────────────────────────────────────────────────────────
  const glowIntensity = isAccent
    ? interpolate(entrySpring, [0, 0.5, 1], [0, 1.4, 1], {
        extrapolateLeft: 'clamp',
        extrapolateRight: 'clamp',
      })
    : 0;

  const glowSize     = glowIntensity * (isHighlight ? 50 : 20);
  const glowOpacity  = glowIntensity * 0.4;

  const textShadow = isAccent
    ? `0 0 ${glowSize}px ${word.color}${Math.round(glowOpacity * 255).toString(16).padStart(2, '0')}, 0 0 ${glowSize * 0.4}px ${word.color}88`
    : 'none';

  const filter = blurRadius > 0.5 ? `blur(${blurRadius}px)` : 'none';

  // WRAPPER: Handles positioning and masking boundary
  const wrapperTransform = layoutMode === 'kinetic-word'
    ? `translate(-50%, -50%) scale(${wrapperScale})`
    : `scale(${wrapperScale})`;

  const positionalStyles: React.CSSProperties = layoutMode === 'kinetic-word'
    ? { position: 'absolute', left: '50%', top: '50%', transformOrigin: 'center center' }
    : { display: 'inline-block', transformOrigin: 'center bottom' };

  return (
    <div
      style={{
        ...positionalStyles,
        opacity,
        transform: wrapperTransform,
        filter,
        overflow: 'hidden', // The Mask boundary!
        lineHeight: 1.1, // Tight bounding box
        padding: '0 4px', // slight padding for clipping glyph edges
      }}
    >
      <div
         style={{
            transform: `translateY(${innerTranslateY}%)`, // Slide up from outside the mask
            fontSize: `${fontSize}px`,
            fontWeight: WEIGHT_MAP[word.fontWeight] ?? 400,
            fontFamily: `"${word.fontFamily}", sans-serif`,
            fontStyle: word.italic ? 'italic' : 'normal',
            letterSpacing: `${trackingEms}em`,
            color: word.color,
            textShadow,
            whiteSpace: 'nowrap',
            willChange: 'transform, letter-spacing',
            fontOpticalSizing: 'auto',
            // Phase 4: Baseline Alignment handling (browser natively aligns text baselines well using line-height)
         }}
      >
        {word.text}
      </div>
    </div>
  );
};

interface WordAnimatorProps {
  word: SceneWord;
  layoutMode: SegmentLayoutMode;
}
