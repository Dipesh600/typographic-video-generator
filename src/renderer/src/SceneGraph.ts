export type AnimationIntent = 'snappy' | 'smooth' | 'aggressive' | 'float';
export type SegmentLayoutMode = 'kinetic-word' | 'phrase-block';
export type FontWeight = 'Regular' | 'Medium' | 'SemiBold' | 'Bold' | 'ExtraBold' | 'Black';

export interface SceneWord {
  id: string;
  text: string;
  startSeconds: number;
  endSeconds: number;
  modularScaleLevel: number;
  fontWeight: FontWeight;
  fontFamily: string; // The specific font family for this word
  color: string;
  intent: AnimationIntent;
  italic?: boolean;
}

export interface SceneSegment {
  id: string;
  layoutMode: SegmentLayoutMode;
  startSeconds: number;
  endSeconds: number;
  words: SceneWord[];
}

export interface SceneGraph {
  audioUrl: string;
  globalFonts: string[]; // Google Font names required for this scene (e.g. ["Inter", "Playfair Display"])
  backgroundColor: string; // Background canvas color
  segments: SceneSegment[];
}
