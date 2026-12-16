// Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
import { APP_NAME } from "../lib/brand";

/** "Product by CALE": "by" in the logo green, CALE as the logo's own wordmark. */
export default function BrandName({ size = 15, className = "" }: { size?: number; className?: string }) {
  return (
    <span className={`brand-full ${className}`} style={{ fontSize: size }}>
      <span className="brand-name">{APP_NAME}</span>
      <span className="brand-by">by</span>
      <img className="brand-cale" src="/brand/cale-wordmark.png" alt="CALE" style={{ height: size * 0.78 }} />
    </span>
  );
}
