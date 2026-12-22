import type { Locale } from './types';
// UI strings
const en: Locale = {
  common: {
    save: 'Save',
    'delete-all': "Delete all",
    tip: `Loading ${count} items`,
    long: 'Default ' +
      'settings',
  },
  network: { error: 'Network error, please retry' },
  plural: (n: number) => `${n} files`,
  ...shared,
};
export default en;
