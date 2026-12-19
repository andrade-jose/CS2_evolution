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
      strokeWidth={1.8}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      aria-hidden="true"
    >
      <path d="M12 3L4.5 6.2v5.4c0 4.6 3.2 8.4 7.5 9.6 4.3-1.2 7.5-5 7.5-9.6V6.2L12 3Z" />
      <path d="M12 7.5v8.5" opacity="0.65" />
      <path d="M8.5 10.5L12 7.5l3.5 3" />
    </svg>
  );
}

/** Insígnia geométrica autoral representando o lado TR (Ataque). */
export function TrStarIcon({ className = "h-4 w-4" }: IconProps) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.8}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      aria-hidden="true"
    >
      <path d="M12 3l3.2 6.2L21 12l-5.8 2.8L12 21l-3.2-6.2L3 12l5.8-2.8L12 3Z" />
      <circle cx="12" cy="12" r="2" fill="currentColor" stroke="none" />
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
      strokeWidth={1.8}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      aria-hidden="true"
    >
      <path d="M8.5 4.5L12 11l3.5-6.5" />
      <path d="M6.5 19.5l4-7.5" />
      <path d="M17.5 19.5l-4-7.5" />
      <circle cx="12" cy="12" r="1.6" fill="currentColor" stroke="none" />
      <path d="M5 12h2.2M16.8 12H19" opacity="0.55" />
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
      strokeWidth={1.7}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      aria-hidden="true"
    >
      <circle cx="12" cy="12" r="8.5" opacity="0.7" />
      <circle cx="12" cy="12" r="4.5" opacity="0.45" />
      <path d="M12 3.5V12l5.8-4.2" />
      <circle cx="12" cy="12" r="1.2" fill="currentColor" stroke="none" />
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
      strokeWidth={1.9}
      strokeLinecap="round"
      className={className}
      aria-hidden="true"
    >
      <path d="M12 3v5M12 16v5M3 12h5M16 12h5" />
      <circle cx="12" cy="12" r="1.4" fill="currentColor" stroke="none" />
    </svg>
  );
}
