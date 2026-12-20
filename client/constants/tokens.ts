export const space = {
  xs: 4,
  sm: 8,
  md: 12,
  lg: 16,
  xl: 20, // основной боковой отступ экрана
  xxl: 24,
  xxxl: 32,
  huge: 48,
} as const;

export const radius = {
  sm: 12,
  md: 16,
  lg: 26,
  pill: 999,
} as const;

export const fontSize = {
  caption: 13,
  body: 15,
  emphasis: 17,
  title: 22,
  display: 38,
} as const;

export const lineHeight = {
  caption: 18,
  body: 22,
  emphasis: 23,
  title: 28,
  display: 43,
} as const;

// ширина колонки контента в широком вебе: по центру и не шире
export const COLUMN_MAX = 1240;
// с этой ширины вкладки уезжают в боковую панель, как на старом сайте
export const WIDE_BREAKPOINT = 900;
