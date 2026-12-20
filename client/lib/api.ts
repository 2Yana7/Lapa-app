import { apiClient } from "@/lib/api-client";
import type { SavedWeightGoal, WeightGoal } from "@/lib/types";
import type { AnalysisDetail, AnalysisListItem, EnergyEstimate, Food, FoodDraft, FoodImportResult, LabelDraft, PendingVerification, Pet, PetDraft, Recommendation, Session, WeightRecord, WeightRecordDraft } from "@/lib/types";

export const api = {
  login: (username: string, password: string) => apiClient.post<Session>("/api/auth/login/", { username, password }, { auth: false }),
  privacy: () => apiClient.get<{ version: string; ready: boolean; text: string }>("/api/privacy/", { auth: false }),
  deleteAccount: (password: string) => apiClient.post<void>("/api/auth/delete-account/", { password, confirm: true }),
  register: (username: string, email: string, password: string, consentVersion: string) =>
    apiClient.post<PendingVerification>("/api/auth/register/", { username, email, password, data_consent: true, consent_version: consentVersion }, { auth: false }),
  verifyEmail: (username: string, code: string) =>
    apiClient.post<Session>("/api/auth/verify-email/", { username, code }, { auth: false }),
  resendCode: (username: string) =>
    apiClient.post<{ detail: string; demo_code?: string }>("/api/auth/resend-code/", { username }, { auth: false }),
  // библиотека ML Kit на телефоне прочитала латинскую этикетку — серверу хватает текста
  readLabelText: (text: string) => apiClient.post<LabelDraft>("/api/foods/read-label-text/", { text }),
  refresh: (refresh: string) => apiClient.post<{ access: string; refresh: string }>("/api/auth/refresh/", { refresh }, { auth: false }),
  logout: (refresh: string) => apiClient.post<void>("/api/auth/logout/", { refresh }, { auth: false }),
  me: () => apiClient.get<{ username: string; email: string }>("/api/auth/me/"),

  pets: () => apiClient.get<Pet[]>("/api/pets/"),
  createPet: (pet: PetDraft) => apiClient.post<Pet>("/api/pets/", pet),
  updatePet: (petId: number, pet: PetDraft) => apiClient.put<Pet>(`/api/pets/${petId}/`, pet),
  uploadPetAvatar: (petId: number, form: FormData) => apiClient.post<Pet>(`/api/pets/${petId}/avatar/`, form, { timeoutMs: 30000 }),
  deletePet: (petId: number) => apiClient.delete<void>(`/api/pets/${petId}/`),
  energy: (petId: number) => apiClient.get<EnergyEstimate>(`/api/pets/${petId}/energy/`),
  saveWeightGoal: (petId: number, goal: WeightGoal) =>
    apiClient.put<SavedWeightGoal>(`/api/pets/${petId}/weight-goal/`, goal),
  weightRecords: (petId?: number) =>
    apiClient.get<WeightRecord[]>(`/api/weight-records/${petId ? `?pet=${petId}` : ""}`),
  createWeightRecord: (record: WeightRecordDraft) =>
    apiClient.post<WeightRecord>("/api/weight-records/", record),
  updateWeightRecord: (recordId: number, changes: Partial<Omit<WeightRecordDraft, "pet">>) =>
    apiClient.request<WeightRecord>("PATCH", `/api/weight-records/${recordId}/`, changes),
  deleteWeightRecord: (recordId: number) =>
    apiClient.delete<void>(`/api/weight-records/${recordId}/`),

  createFood: (food: FoodDraft) => apiClient.post<Food>("/api/foods/", food),
  food: (foodId: number) => apiClient.get<Food>(`/api/foods/${foodId}/`),
  favoriteFood: (foodId: number, is_favorite: boolean) =>
    apiClient.put<{ id: number; is_favorite: boolean }>(`/api/foods/${foodId}/favorite/`, { is_favorite }),
  // загрузка страницы и её разбор моделью выполняются последовательно
  // на сайтах с тяжёлой карточкой это занимает до минуты, поэтому здесь
  // нужен отдельный тайм-аут — обычные запросы API по-прежнему ждут 15 секунд
  importFoodUrl: (url: string) => apiClient.post<FoodImportResult>("/api/foods/import-url/", { url }, { timeoutMs: 90000 }),
  // нейросеть читает фото несколько секунд — таймаут длиннее обычного
  readLabel: (form: FormData) => apiClient.post<LabelDraft>("/api/foods/read-label/", form, { timeoutMs: 90000 }),
  // petId = null — анализ без питомца, только по этикетке
  analyzeFood: (foodId: number, petId: number | null) => apiClient.post<Recommendation>(`/api/foods/${foodId}/analyze/`, { pet: petId }),
  analyses: () => apiClient.get<AnalysisListItem[]>("/api/analyses/"),
  analysis: (id: number) => apiClient.get<AnalysisDetail>(`/api/analyses/${id}/`),
  deleteAnalysis: (id: number) => apiClient.delete<void>(`/api/analyses/${id}/`),
};
