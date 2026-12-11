"use client";

import Image from "next/image";
import { useEffect, useState, type ReactNode } from "react";

type CircuitTrackImageProps = {
  circuitId: string;
  alt: string;
  sizes: string;
  fallback: ReactNode;
  localSource?: string;
};

export function CircuitTrackImage({ circuitId, alt, sizes, fallback, localSource }: CircuitTrackImageProps) {
  const storedSource = `/api/v1/calendar/circuits/${encodeURIComponent(circuitId)}/track.svg`;
  const [source, setSource] = useState(storedSource);
  const [unavailable, setUnavailable] = useState(false);

  useEffect(() => {
    setSource(storedSource);
    setUnavailable(false);
  }, [storedSource]);

  if (unavailable) return fallback;
  return <Image
    src={source}
    alt={alt}
    fill
    sizes={sizes}
    unoptimized
    onError={() => {
      if (localSource && source !== localSource) setSource(localSource);
      else setUnavailable(true);
    }}
  />;
}
