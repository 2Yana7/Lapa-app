import { createContext, useContext } from "react";

import type { Reminder } from "@/lib/health-diary";

export const DiaryBadgeContext = createContext<(plans: Reminder[]) => void>(() => undefined);

export function useUpdateDiaryBadge() {
  return useContext(DiaryBadgeContext);
}
