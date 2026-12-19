import React from 'react';

interface AuroraLogoProps {
  variant?: 'blue' | 'white';
  size?: 'sm' | 'md' | 'lg';
  showWordmark?: boolean;
}

export const AuroraLogo: React.FC<AuroraLogoProps> = ({
  variant = 'blue',
  size = 'md',
  showWordmark = true,
}) => {
  const iconHeights = { sm: 22, md: 28, lg: 34 };
  const fontSizes = { sm: '1.05rem', md: '1.35rem', lg: '1.65rem' };
  const h = iconHeights[size];
  const w = Math.round(h * 2);

  return (
    <span
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        gap: size === 'sm' ? 8 : 11,
        userSelect: 'none',
      }}
    >
      <svg
        width={w}
        height={h}
        viewBox="0 0 68 34"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        aria-hidden="true"
      >
        {variant === 'blue' ? (
          <>
            <polygon points="18,2 50,2 34,29" fill="#082B80" />
            <polygon points="0,32 18,2 34,32" fill="#2563EB" />
            <polygon points="34,32 50,2 68,32" fill="#38BDF8" />
          </>
        ) : (
          <>
            <polygon points="18,2 50,2 34,29" fill="rgba(255, 255, 255, 0.55)" />
            <polygon points="0,32 18,2 34,32" fill="#FFFFFF" />
            <polygon points="34,32 50,2 68,32" fill="rgba(255, 255, 255, 0.82)" />
          </>
        )}
      </svg>
      {showWordmark && (
        <span
          style={{
            fontFamily: 'var(--font-sans)',
            fontSize: fontSizes[size],
            fontWeight: 800,
            letterSpacing: '0.07em',
            lineHeight: 1,
            color: variant === 'blue' ? '#101828' : '#FFFFFF',
          }}
        >
          AURORA
        </span>
      )}
    </span>
  );
};
