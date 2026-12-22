import type { PersonaType } from '../types';

export const CANONICAL_PERSONAS = new Set<PersonaType>([
  'farmer',
  'landlord',
  'transporter',
  'seller',
  'equipmentOwner',
  'milkSeller',
  'womenHub',
  'agriMarketSeller',
  'instructor',
  'superadmin',
]);

/**
 * Mapping of backend, mobile, and legacy persona aliases to canonical website PersonaType.
 */
export const PERSONA_ALIASES: Record<string, PersonaType> = {
  // Farm Landlord aliases
  farmLandlord: 'landlord',
  farm_landlord: 'landlord',
  'farm landlord': 'landlord',
  farmlandlord: 'landlord',
  landlord: 'landlord',

  // Equipment Owner aliases
  equipmentRental: 'equipmentOwner',
  equipment_rental: 'equipmentOwner',
  'equipment rental': 'equipmentOwner',
  equipmentrental: 'equipmentOwner',
  equipmentOwner: 'equipmentOwner',
  equipment_owner: 'equipmentOwner',
  'equipment owner': 'equipmentOwner',
  equipmentowner: 'equipmentOwner',

  // Transporter aliases
  transport: 'transporter',
  transporter: 'transporter',

  // Instructor aliases
  teacher: 'instructor',
  instructor: 'instructor',
  admin: 'superadmin',
  superadmin: 'superadmin',

  // Core personas
  farmer: 'farmer',
  seller: 'seller',
  milkSeller: 'milkSeller',
  milkseller: 'milkSeller',
  womenHub: 'womenHub',
  womenhub: 'womenHub',
  women_hub: 'womenHub',
  'women hub': 'womenHub',
  womanHub: 'womenHub',
  womanhub: 'womenHub',
  'woman hub': 'womenHub',
  agriMarketSeller: 'agriMarketSeller',
  agrimarketseller: 'agriMarketSeller',
  agri_market_seller: 'agriMarketSeller',
  'agri market seller': 'agriMarketSeller',
};

export function normalizePersona(raw: unknown): PersonaType {
  if (!raw || typeof raw !== 'string') return 'farmer';
  const clean = raw.trim();
  const compact = clean.toLowerCase().replace(/[\s_-]+/g, '');
  const mapped =
    PERSONA_ALIASES[clean] ||
    PERSONA_ALIASES[clean.toLowerCase()] ||
    PERSONA_ALIASES[compact];
  if (mapped) return mapped;
  return CANONICAL_PERSONAS.has(clean as PersonaType) ? (clean as PersonaType) : 'farmer';
}

/**
 * Checks if a target persona is in the user's linked list or active,
 * normalizing all candidate strings so backend aliases like 'farmLandlord'
 * correctly match website 'landlord'.
 */
export function isPersonaLinked(
  linkedList: (PersonaType | string)[] | undefined,
  target: PersonaType | string,
  active?: PersonaType | string
): boolean {
  const normTarget = normalizePersona(target);
  if (active && normalizePersona(active) === normTarget) {
    return true;
  }
  if (!Array.isArray(linkedList)) return false;
  return linkedList.some((item) => normalizePersona(item) === normTarget);
}

/** Canonical platform personas — the visibility/settings surface renders these. */
export const ALL_PERSONAS: { id: PersonaType; label: string; icon: string }[] = [
  { id: 'farmer', label: 'Farmer / Kisan', icon: '🌾' },
  { id: 'landlord', label: 'Farm Landlord', icon: '🏡' },
  { id: 'transporter', label: 'Transporter / Gadi', icon: '🚚' },
  { id: 'seller', label: 'Agri Vyapari', icon: '🏪' },
  { id: 'equipmentOwner', label: 'Equipment Owner', icon: '🚜' },
  { id: 'milkSeller', label: 'Milk Vendor / Doodh Vala', icon: '🫗' },
  { id: 'womenHub', label: 'Woman Hub', icon: '🪔' },
  { id: 'agriMarketSeller', label: 'Agri Market Seller', icon: '🛍️' },
  { id: 'instructor', label: 'Gurukul Instructor', icon: '🎓' },
];

/**
 * A persona is enabled unless the user explicitly hid it. Hiding is a display
 * switch — the profile and its data stay linked.
 */
export function isPersonaEnabled(
  disabledList: (PersonaType | string)[] | undefined,
  target: PersonaType | string
): boolean {
  const normTarget = normalizePersona(target);
  if (!Array.isArray(disabledList)) return true;
  return !disabledList.some((item) => normalizePersona(item) === normTarget);
}

/** Home route per persona — single source for login redirects, deep links, etc. */
export const PERSONA_HOME: Record<PersonaType, string> = {
  farmer: '/farmer',
  landlord: '/landlord',
  transporter: '/transporter',
  seller: '/seller',
  equipmentOwner: '/equipment',
  milkSeller: '/milkSeller',
  womenHub: '/womenHub',
  agriMarketSeller: '/agriMarketSeller',
  instructor: '/instructor',
  superadmin: '/superadmin',
};

export function personaHome(persona: PersonaType | string | undefined): string {
  return PERSONA_HOME[normalizePersona(persona)] || '/farmer';
}
