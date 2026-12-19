interface IconProps {
  className?: string;
}

/** Escudo geométrico autoral representando o lado CT (Defesa). */
export function CtShieldIcon({ className = "h-4 w-4" }: IconProps) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.85}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      aria-hidden="true"
    >
      <path d="M12 2.8L4.2 6v5.6c0 4.8 3.3 8.6 7.8 9.8 4.5-1.2 7.8-5 7.8-9.8V6L12 2.8Z" fill="currentColor" fillOpacity={0.14} />
      <path d="M12 7v9.2" opacity={0.7} />
      <path d="M8.2 10.6L12 7l3.8 3.6" />
      <path d="M9.4 14.4h5.2" opacity={0.6} />
    </svg>
  );
}

/** Emblema geométrico autoral representando o lado TR (Ataque). */
export function TrStarIcon({ className = "h-4 w-4" }: IconProps) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.85}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      aria-hidden="true"
    >
      <path
        d="M12 2.8l3.1 6.1 6.1 3.1-6.1 3.1-3.1 6.1-3.1-6.1-6.1-3.1 6.1-3.1L12 2.8Z"
        fill="currentColor"
        fillOpacity={0.16}
      />
      <path d="M12 7.6v8.8M7.6 12h8.8" opacity={0.55} />
      <circle cx="12" cy="12" r="2" fill="currentColor" stroke="none" />
    </svg>
  );
}

/** Silhueta autoral de rifle tático (Combate & Mira / K/D). */
export function RifleIcon({ className = "h-4 w-4" }: IconProps) {
  return (
    <svg
      viewBox="0 0 32 16"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.5}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      aria-hidden="true"
    >
      <path
        d="M2.5 11.8l1.2-4.6 4.8-0.8h10.2l1.4-1.3h3.2v1.3H29v1.6h-5.6l-0.7 1.2h-4.6l-1 4.2h-2.1l0.8-4.2h-2.4l-1.5 2.9-2-0.7 1.1-2.2H7.6l-2.3 3.2-2.8-0.6Z"
        fill="currentColor"
        fillOpacity={0.22}
      />
      <path d="M10.5 5.2h4.2" opacity={0.85} />
      <path d="M29 7.2h1.6" opacity={0.9} />
    </svg>
  );
}

/** Ícone autoral de granada de fumaça / utilitária. */
export function GrenadeSmokeIcon({ className = "h-4 w-4" }: IconProps) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.75}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      aria-hidden="true"
    >
      <rect x="7" y="7.5" width="10" height="12.5" rx="2.8" fill="currentColor" fillOpacity={0.14} />
      <path d="M9.5 7.5V5.2h5v2.3" />
      <path d="M14.5 5.8h2.2l1.5 3.6" />
      <circle cx="7.4" cy="5.2" r="1.4" />
      <path d="M7 11.5h10M7 16h10" opacity={0.55} />
      <path d="M18.6 3.5c1.1 0.8 1.5 1.8 1.2 2.9" opacity={0.55} />
    </svg>
  );
}

/** Ícone minimalista autoral de alicate/kit de desarme (Kit CT). */
export function DefuseKitIcon({ className = "h-4 w-4" }: IconProps) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.85}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      aria-hidden="true"
    >
      <path d="M8.2 4.2L12 11.2l3.8-7" />
      <path d="M6.2 19.6l4.1-7.6" />
      <path d="M17.8 19.6l-4.1-7.6" />
      <circle cx="12" cy="11.8" r="1.9" fill="currentColor" fillOpacity={0.9} stroke="none" />
      <path d="M4.2 12h2.8M17 12h2.8" opacity={0.55} />
    </svg>
  );
}

/** Ícone minimalista autoral de radar tático de mapa. */
export function TacticalRadarIcon({ className = "h-4 w-4" }: IconProps) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.75}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      aria-hidden="true"
    >
      <circle cx="12" cy="12" r="8.6" fill="currentColor" fillOpacity={0.08} />
      <circle cx="12" cy="12" r="4.6" opacity={0.5} />
      <path d="M12 3.4V12l5.8-4.4" />
      <path d="M12 19.2v1.4M3.4 12H4.8M19.2 12h1.4" opacity={0.45} />
      <circle cx="12" cy="12" r="1.4" fill="currentColor" stroke="none" />
    </svg>
  );
}

/** Mira tática compacta para marcações de lance (Round X · frame Y). */
export function CrosshairTickIcon({ className = "h-3.5 w-3.5" }: IconProps) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.95}
      strokeLinecap="round"
      className={className}
      aria-hidden="true"
    >
      <path d="M12 2.8v5.4M12 15.8v5.4M2.8 12h5.4M15.8 12h5.4" />
      <circle cx="12" cy="12" r="1.5" fill="currentColor" stroke="none" />
    </svg>
  );
}
