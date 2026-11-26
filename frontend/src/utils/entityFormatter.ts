/**
 * AURORA Brazilian E-Commerce Entity Label Formatter
 * 
 * Verified against 1.55M records in backend/aurora.db:
 * - All 27 Brazilian Federated States (UFs) across customers, sellers, and geolocation
 * - 73 distinct product categories (including unmapped 'pc_gamer' and 'portateis_cozinha_e_preparadores_de_alimentos')
 * - 5 payment types ('credit_card', 'boleto', 'voucher', 'debit_card', 'not_defined')
 * - 8 order statuses ('delivered', 'shipped', 'canceled', 'unavailable', 'invoiced', 'processing', 'created', 'approved')
 */

export const BRAZILIAN_STATES: Record<string, string> = {
  AC: 'Acre',
  AL: 'Alagoas',
  AM: 'Amazonas',
  AP: 'Amapá',
  BA: 'Bahia',
  CE: 'Ceará',
  DF: 'Distrito Federal',
  ES: 'Espírito Santo',
  GO: 'Goiás',
  MA: 'Maranhão',
  MG: 'Minas Gerais',
  MS: 'Mato Grosso do Sul',
  MT: 'Mato Grosso',
  PA: 'Pará',
  PB: 'Paraíba',
  PE: 'Pernambuco',
  PI: 'Piauí',
  PR: 'Paraná',
  RJ: 'Rio de Janeiro',
  RN: 'Rio Grande do Norte',
  RO: 'Rondônia',
  RR: 'Roraima',
  RS: 'Rio Grande do Sul',
  SC: 'Santa Catarina',
  SE: 'Sergipe',
  SP: 'São Paulo',
  TO: 'Tocantins',
};

export const PAYMENT_TYPES: Record<string, string> = {
  credit_card: 'Credit Card',
  boleto: 'Boleto Bancário',
  voucher: 'Voucher',
  debit_card: 'Debit Card',
  not_defined: 'Not Defined',
};

export const ORDER_STATUSES: Record<string, string> = {
  delivered: 'Delivered',
  shipped: 'Shipped',
  canceled: 'Canceled',
  unavailable: 'Unavailable',
  invoiced: 'Invoiced',
  processing: 'Processing',
  created: 'Created',
  approved: 'Approved',
};

export const CATEGORY_OVERRIDES: Record<string, string> = {
  pc_gamer: 'PC Gamer',
  portateis_cozinha_e_preparadores_de_alimentos: 'Small Kitchen Appliances',
  health_beauty: 'Health & Beauty',
  bed_bath_table: 'Bed, Bath & Table',
  watches_gifts: 'Watches & Gifts',
  sports_leisure: 'Sports & Leisure',
  computers_accessories: 'Computers & Accessories',
  furniture_decor: 'Furniture & Decor',
  housewares: 'Housewares',
  auto: 'Automotive',
  garden_tools: 'Garden Tools',
  telephony: 'Telephony',
  toys: 'Toys',
  baby: 'Baby & Infant',
  stationery: 'Stationery & Office',
  fashion_bags_accessories: 'Fashion Bags & Accessories',
  cool_stuff: 'Cool Stuff',
  perfumery: 'Perfumery',
  pet_shop: 'Pet Supplies',
  luggage_accessories: 'Luggage & Travel',
  electronics: 'Electronics',
  home_appliances: 'Home Appliances',
  home_appliances_2: 'Small Appliances',
  construction_tools_construction: 'Construction Tools',
  home_construction: 'Home Improvement',
  audio: 'Audio Equipment',
  musical_instruments: 'Musical Instruments',
  books_general_interest: 'Books (General Interest)',
  books_technical: 'Technical Books',
  food: 'Food & Pantry',
  food_drink: 'Food & Beverage',
  drinks: 'Beverages',
  fashion_shoes: 'Fashion Shoes',
  fashion_male_clothing: "Men's Apparel",
  fashion_female_clothing: "Women's Apparel",
  fashion_underwear_beach: 'Underwear & Beachwear',
  market_place: 'Marketplace',
  costruction_tools_garden: 'Garden Construction Tools',
  costruction_tools_tools: 'Specialized Hardware',
  signaling_and_security: 'Signaling & Security',
  security_and_services: 'Security & Services',
  industry_commerce_and_business: 'Industry & Business',
  agro_industry_and_commerce: 'Agro-Industry & Commerce',
  air_conditioning: 'Air Conditioning',
};

/**
 * Checks whether a given column name represents a state or territory.
 */
export const isStateColumn = (columnName?: string): boolean => {
  if (!columnName) return false;
  const col = columnName.toLowerCase();
  return (
    col === 'state' ||
    col === 'uf' ||
    col.includes('_state') ||
    col.includes('customer_state') ||
    col.includes('seller_state') ||
    col.includes('geolocation_state')
  );
};

/**
 * Returns the full state name for a given 2-letter state code.
 * e.g., 'SP' -> 'São Paulo'
 */
export const getStateFullName = (code: string): string => {
  if (!code) return '';
  const upper = code.trim().toUpperCase();
  return BRAZILIAN_STATES[upper] || code;
};

/**
 * Returns the formatted state label: 'Full Name (CODE)'
 * e.g., 'SP' -> 'São Paulo (SP)'
 */
export const formatStateCode = (code: string): string => {
  if (!code) return '';
  const upper = code.trim().toUpperCase();
  const fullName = BRAZILIAN_STATES[upper];
  if (fullName) {
    return `${fullName} (${upper})`;
  }
  return code;
};

/**
 * Formats a product category code into clean title case.
 * e.g., 'health_beauty' -> 'Health & Beauty'
 */
export const formatCategoryName = (category: string): string => {
  if (!category) return '';
  const key = category.trim().toLowerCase();
  if (CATEGORY_OVERRIDES[key]) {
    return CATEGORY_OVERRIDES[key];
  }
  return key
    .split('_')
    .map((w) => (w === 'and' ? '&' : w.charAt(0).toUpperCase() + w.slice(1)))
    .join(' ');
};

/**
 * Formats a payment type identifier.
 * e.g., 'credit_card' -> 'Credit Card'
 */
export const formatPaymentType = (type: string): string => {
  if (!type) return '';
  const key = type.trim().toLowerCase();
  if (PAYMENT_TYPES[key]) {
    return PAYMENT_TYPES[key];
  }
  return key
    .split('_')
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(' ');
};

/**
 * Formats an order status identifier.
 * e.g., 'delivered' -> 'Delivered'
 */
export const formatOrderStatus = (status: string): string => {
  if (!status) return '';
  const key = status.trim().toLowerCase();
  if (ORDER_STATUSES[key]) {
    return ORDER_STATUSES[key];
  }
  return key
    .split('_')
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(' ');
};

/**
 * Universal entity formatter for tables, charts, KPI cards, and tooltips.
 * Formats state codes to "Full Name (CODE)" when in a state column or when
 * a standalone 2-letter code matches a verified Brazilian state UF.
 */
export const formatEntityLabel = (value: any, columnName?: string): string => {
  if (value === null || value === undefined) return '';
  const strVal = String(value).trim();
  if (!strVal) return '';

  const colLower = (columnName || '').toLowerCase();

  // 1. Explicit State Column
  if (isStateColumn(columnName)) {
    const upper = strVal.toUpperCase();
    if (BRAZILIAN_STATES[upper]) {
      return `${BRAZILIAN_STATES[upper]} (${upper})`;
    }
    return strVal;
  }

  // 2. Explicit Payment Column
  if (colLower.includes('payment') || colLower.includes('payment_type')) {
    return formatPaymentType(strVal);
  }

  // 3. Explicit Status Column
  if (colLower.includes('status') || colLower.includes('order_status')) {
    return formatOrderStatus(strVal);
  }

  // 4. Explicit Category Column
  if (colLower.includes('category') || colLower.includes('product_category')) {
    return formatCategoryName(strVal);
  }

  // 5. Standalone 2-letter State Code check
  if (strVal.length === 2) {
    const upper = strVal.toUpperCase();
    if (BRAZILIAN_STATES[upper]) {
      return `${BRAZILIAN_STATES[upper]} (${upper})`;
    }
  }

  // 6. Known payment type match
  if (PAYMENT_TYPES[strVal.toLowerCase()]) {
    return PAYMENT_TYPES[strVal.toLowerCase()];
  }

  // 7. Known order status match
  if (ORDER_STATUSES[strVal.toLowerCase()]) {
    return ORDER_STATUSES[strVal.toLowerCase()];
  }

  // 8. Known category match or snake_case format
  if (CATEGORY_OVERRIDES[strVal.toLowerCase()]) {
    return CATEGORY_OVERRIDES[strVal.toLowerCase()];
  }

  if (strVal.includes('_')) {
    return formatCategoryName(strVal);
  }

  return strVal;
};

