export type WeightGoal = {
  weight_goal_min_kg: string | null;
  weight_goal_max_kg: string | null;
};

export type SavedWeightGoal = WeightGoal & { weight_goal_start_kg: string | null };

export type Pet = SavedWeightGoal & {
  id: number;
  name: string;
  species: "cat" | "dog";
  breed: string;
  birth_date: string;
  sex: "male" | "female";
  current_weight_kg: string;
  activity_level: "low" | "normal" | "high";
  is_neutered: boolean;
  avatar_url: string | null;
  notes: string;
  allergies: Array<{ id: number; name: string; notes: string }>;
  conditions: Array<{
    id: number;
    name: string;
    diagnosed_at: string | null;
    notes: string;
  }>;
};

export type PetDraft = {
  name: string;
  species: "cat" | "dog";
  breed: string;
  birth_date: string;
  sex: "male" | "female";
  current_weight_kg: string;
  activity_level: "low" | "normal" | "high";
  is_neutered: boolean;
  notes: string;
  allergies_input: string[];
  conditions_input: string[];
};

export type EnergyEstimate = {
  resting_kcal: number;
  daily_kcal: number;
  factor: number;
  explanation: string;
};

export type WeightRecord = {
  id: number;
  is_initial: boolean;
  pet: number;
  measured_at: string;
  weight_kg: string;
  notes: string;
  created_at: string;
};

export type WeightRecordDraft = {
  pet: number;
  measured_at: string;
  weight_kg: string;
  notes: string;
};

export type FoodDraft = {
  name: string;
  brand: string;
  source_url: string;
  source_title: string;
  target_species: "cat" | "dog";
  composition_text: string;
  life_stage: "all" | "junior" | "adult" | "senior";
  is_for_neutered: boolean;
  target_size: "any" | "small" | "medium" | "large";
  dietary_profile:
    | "standard"
    | "weight_control"
    | "hypoallergenic"
    | "sensitive_digestion"
    | "urinary"
    | "renal"
    | "joint_support"
    | "skin_coat"
    | "hairball"
    | "dental"
    | "cardiac"
    | "diabetic"
    | "hepatic";
  feeding_purpose: "unknown" | "complete" | "complementary" | "treat";
  food_form: "unknown" | "dry" | "wet";
  energy_kcal_per_100g: string | null;
};

export type Ingredient = {
  id: number;
  raw_name: string;
  normalized_name: string;
  position: number;
  predicted_category: string;
  category_name: string;
  confidence: number;
};

export type Food = FoodDraft & {
  is_favorite: boolean;
  id: number;
  source_retrieved_at: string | null;
  // калорийность рассчитана по анализу, на упаковке её нет
  energy_is_estimated: boolean;
  ingredients: Ingredient[];
  additives_text: string;
  declared_nutrients: Record<
    string,
    { label: string; value: number; unit: string }
  >;
};

export type FoodImportResult = Omit<
  FoodDraft,
  "target_size" | "energy_kcal_per_100g"
> & {
  energy_kcal_per_100g: number | null;
  warnings: string[];
};

export type AnalysisMetric = {
  code:
    "main_ration" | "nutrients" | "composition" | "safety" | "minerals" | "personal" | "special_support";
  label: string;
  score: number | null;
  status: "good" | "mixed" | "poor" | "unknown" | "not_applicable";
  summary: string;
  details: string[];
};

export type Recommendation = {
  id: number;
  // null — анализ без питомца, только по этикетке
  pet: number | null;
  food: number;
  score: number;
  verdict: "suitable" | "conditional" | "unsuitable";
  explanation: string;
  rule_results: Array<{
    code: string;
    passed: boolean;
    score_delta: number;
    message: string;
    section?: "compatibility" | "composition";
    level?: "positive" | "neutral" | "warning" | "critical";
  }>;
  score_breakdown: Array<{
    code: string;
    label: string;
    earned: number;
    maximum: number;
    explanation: string;
  }>;
  usage_guidance: {
    role: "daily" | "limited" | "unknown" | "avoid";
    title: string;
    frequency: string;
    items: Array<{
      level: "positive" | "neutral" | "warning" | "critical";
      title: string;
      text: string;
    }>;
    missing_data: string[];
    evidence: {
      score: number;
      level: "low" | "medium" | "high";
      label: string;
    };
  };
  analysis_report: {
    title: string;
    summary: string;
    tone: "positive" | "neutral" | "warning" | "critical";
    metrics: AnalysisMetric[];
    // чего не хватает на этикетке и зачем это нужно
    missing?: Array<{ item: string; why: string }>;
  };
};

export type LabelDraft = Omit<FoodDraft, "target_size" | "energy_kcal_per_100g"> & {
  energy_kcal_per_100g: number | null;
  warnings: string[];
};

export type Session = { access: string; refresh: string; username: string };

// регистрация и вход до подтверждения почты: сессии ещё нет, нужен код из письма
export type PendingVerification = {
  verification_required: true;
  username: string;
  email: string;
  demo_code?: string;
};

export type AnalysisListItem = {
  id: number;
  created_at: string;
  food: { id: number; name: string; brand: string };
  pet: { id: number; name: string; species: "cat" | "dog" } | null;
  title: string;
  tone: Recommendation["analysis_report"]["tone"];
  verdict: Recommendation["verdict"];
};

export type AnalysisDetail = Omit<Recommendation, "pet"> &
  Omit<AnalysisListItem, "food"> & { food: Food; created_at: string };
