import type { Locale } from './types';
// 介面字串
const zhTW: Locale = {
  common: {
    save: '保存',
    'delete-all': "全部刪除",
    tip: `正在加載 ${count} 個項目`,
    long: '默認' +
      '設定',
  },
  network: { error: '网络错误，请重试' },
  plural: (n: number) => `${n} 個檔案`,
  ...shared,
};
export default zhTW;
