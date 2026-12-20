import { makeAutoObservable } from "mobx";

// свой тост вместо системного: он подчиняется теме и одинаково выглядит в
// вебе, на Android и iOS. ToastHost рисует это состояние
class ToastStore {
  message: string | null = null;
  // растёт на каждый показ — ToastHost отличает новый тост с тем же текстом
  // от простого ре-рендера и перезапускает таймер
  id = 0;

  constructor() {
    makeAutoObservable(this);
  }

  show(message: string) {
    this.message = message;
    this.id += 1;
  }

  clear(forId: number) {
    if (this.id === forId) this.message = null;
  }
}

export const toastStore = new ToastStore();

export function showToast(message: string) {
  toastStore.show(message);
}
