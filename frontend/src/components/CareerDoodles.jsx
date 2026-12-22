/**
 * Re-exports calm Sage & Ivory brand mark and minimal loading indicator
 * without floating or distracting animations.
 */
import { BrandMark, LoadingState } from './ui/GlassUI';

export function DoodleBrandLogo({ size = 36 }) {
  return <BrandMark size={size} />;
}

export function GoogleDotsLoader({ label = 'Loading CareerVision workspace...' }) {
  return <LoadingState label={label} />;
}
