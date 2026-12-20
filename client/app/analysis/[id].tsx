import { Stack, useLocalSearchParams, useRouter } from "expo-router";
import { Check, Circle, Minimize2, Utensils, X } from "@/components/icons";
import { useEffect, useState } from "react";
import { ActivityIndicator, Linking, StyleSheet, useWindowDimensions, View } from "react-native";

import { impactNames, levelFromDelta, metricStatusNames, personalMetrics } from "@/components/food/foodOptions";
import { Card } from "@/components/ui/Card";
import { FavoriteFoodButton } from "@/components/food/FavoriteFoodButton";
import { Button } from "@/components/ui/Button";
import { Collapsible } from "@/components/ui/Collapsible";
import { Notice } from "@/components/ui/Notice";
import { Screen } from "@/components/ui/Screen";
import { Body, Caption, Display, Emphasis, Eyebrow, Title } from "@/components/ui/Text";
import { radius, space } from "@/constants/tokens";
import { api } from "@/lib/api";
import { errorMessage } from "@/lib/api-client";
import { formatNumber } from "@/lib/format";
import { useTheme, type Theme } from "@/lib/theme";
import type { AnalysisDetail, AnalysisMetric, Recommendation } from "@/lib/types";

// отчёт открывается по id с сервера — из истории, после перезапуска
// приложения или по прямой ссылке в вебе
export default function AnalysisScreen() {
  const theme = useTheme();
  const router = useRouter();
  const { width } = useWindowDimensions();
  const wide = width >= 980;
  const { id } = useLocalSearchParams<{ id: string }>();
  const [recommendation, setRecommendation] = useState<AnalysisDetail | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .analysis(Number(id))
      .then(setRecommendation)
      .catch((loadError) => setError(errorMessage(loadError, "Не удалось открыть анализ")));
  }, [id]);

  if (error) {
    return (
      <Screen>
        <Notice tone="error">{error}</Notice>
      </Screen>
    );
  }
  if (!recommendation) {
    return (
      <Screen>
        <ActivityIndicator color={theme.tint} />
      </Screen>
    );
  }

  const food = recommendation.food;
  const report = recommendation.analysis_report;
  const metrics = personalMetrics(report.metrics);
  const missing = report.missing ?? [];
  const compatibilityRules = recommendation.rule_results.filter((rule) => rule.section !== "composition");
  const compositionRules = recommendation.rule_results.filter((rule) => rule.section === "composition");
  const nutrients = Object.entries(food.declared_nutrients);
  const tone = toneColors(theme)[report.tone];
  const evidence = recommendation.usage_guidance.evidence;
  const evidenceLevel = evidence.label.split("·")[0].trim();

  return (
    <Screen maxWidth={1180}>
      <Stack.Screen options={{ title: "Анализ корма" }} />
      <View style={[styles.header, wide && styles.headerWide]}>
        <View style={styles.headerCopy}>
          <Eyebrow>
            {food.brand ? `${food.brand} · ` : ""}
            {recommendation.pet ? `питомец: ${recommendation.pet.name}` : "без питомца"}
          </Eyebrow>
          <Display>{food.name}</Display>
        </View>
        <View style={{ flexDirection: "row", flexWrap: "wrap", alignItems: "center", gap: space.sm }}>
        <FavoriteFoodButton foodId={food.id} />
        <Button
          title="Закрыть полный экран"
          variant="secondary"
          icon={Minimize2}
          onPress={() => (router.canGoBack() ? router.back() : router.replace("/history"))}
          style={styles.closeButton}
        />
        </View>
      </View>

      <Card style={[styles.verdict, { backgroundColor: tone.soft, borderColor: tone.soft }]}>
        <View style={[styles.verdictLayout, wide && styles.verdictLayoutWide]}>
          <View style={styles.verdictCopy}>
            <Eyebrow tone="muted">Итог по доступным данным</Eyebrow>
            <Title>{report.title}</Title>
            <Body>{report.summary}</Body>
          </View>
          <View style={[styles.evidenceCard, { backgroundColor: theme.card }] }>
            <Caption>Распознано данных</Caption>
            <Display style={styles.evidenceScore}>{evidence.score}%</Display>
            <Caption tone="default">{evidenceLevel}</Caption>
          </View>
        </View>
      </Card>

      {missing.length > 0 && (
        <Card>
          <Title>Чего не хватает для полной картины</Title>
          <Caption>На этикетке не указано или не распозналось. «Мало данных» — не значит «плохой корм».</Caption>
          {missing.map((entry) => (
            <View key={entry.item} style={[styles.usageItem, { borderLeftColor: theme.warning }]}>
              <Emphasis>{entry.item}</Emphasis>
              <Body tone="muted">{entry.why}</Body>
            </View>
          ))}
        </Card>
      )}

      <View style={styles.metricGrid}>
        {metrics.map((metric) => (
          <MetricCard key={metric.code} metric={metric} wide={wide} />
        ))}
      </View>

      <Card>
        <View style={styles.inline}>
          <Utensils color={theme.accent} size={20} />
          <Emphasis>Как использовать корм</Emphasis>
        </View>
        <UsageGuidance guidance={recommendation.usage_guidance} />
      </Card>

      {compatibilityRules.length > 0 && (
        <Card>
          <Title>Соответствие питомцу</Title>
          <RuleList rules={compatibilityRules} />
        </Card>
      )}

      {compositionRules.length > 0 && (
        <Card>
          <Title>Особенности состава</Title>
          <Caption>Эти наблюдения показываются отдельно и сами по себе не снижают соответствие специализированного рациона.</Caption>
          <RuleList rules={compositionRules} />
        </Card>
      )}

      {nutrients.length > 0 && (
        <Card>
          <Title>Показатели с упаковки</Title>
          {nutrients.map(([key, nutrient]) => (
            <View key={key} style={[styles.line, { borderBottomColor: theme.separator }]}>
              <Body style={styles.flex}>{nutrient.label}</Body>
              <Emphasis>
                {formatNumber(nutrient.value)} {nutrient.unit}
              </Emphasis>
            </View>
          ))}
          {food.energy_is_estimated && food.energy_kcal_per_100g && (
            <View style={[styles.line, { borderBottomColor: theme.separator }]}>
              <View style={styles.flex}>
                <Body>Калорийность</Body>
                <Caption>Расчёт по анализу — на упаковке не указана</Caption>
              </View>
              <Emphasis>≈ {formatNumber(Number(food.energy_kcal_per_100g))} ккал/100 г</Emphasis>
            </View>
          )}
        </Card>
      )}

      <Card>
        <Collapsible title="Распознанные ингредиенты" subtitle={`${food.ingredients.length} шт.`}>
          {food.ingredients.map((ingredient) => (
            <View key={ingredient.id} style={styles.ingredient}>
              <Body>{ingredient.raw_name}</Body>
              {ingredient.confidence < 0.55 ? (
                <Caption>Категория не определена · уверенность {Math.round(ingredient.confidence * 100)}%</Caption>
              ) : (
                <Caption>{ingredient.category_name} · уверенность {Math.round(ingredient.confidence * 100)}%</Caption>
              )}
            </View>
          ))}
        </Collapsible>
        {food.additives_text ? (
          <Collapsible title="Добавки с упаковки">
            <Body>{food.additives_text}</Body>
          </Collapsible>
        ) : null}
      </Card>

      {food.source_url ? (
        <Caption>
          Источник данных:{" "}
          <Caption tone="accent" onPress={() => Linking.openURL(food.source_url)} accessibilityRole="link">
            {food.source_title || "страница товара"}
          </Caption>
        </Caption>
      ) : food.source_title ? (
        <Caption>Источник данных: {food.source_title}</Caption>
      ) : null}
    </Screen>
  );
}

function MetricCard({ metric, wide }: { metric: AnalysisMetric; wide: boolean }) {
  const theme = useTheme();
  const color = statusColor(theme, metric.status);

  return (
    <Card style={[styles.metricCard, wide && styles.metricCardWide]}>
      <View style={styles.metricHead}>
        <Emphasis style={styles.flex}>{metric.label}</Emphasis>
        <View style={[styles.badge, { backgroundColor: color.soft }]}>
          <Caption style={{ color: color.strong }}>{metricStatusNames[metric.status]}</Caption>
        </View>
      </View>
      {metric.score !== null && (
        <View style={styles.scoreRow}>
          <View style={[styles.track, { backgroundColor: theme.cardMuted }]}>
            <View style={[styles.fill, { width: `${metric.score}%`, backgroundColor: color.strong }]} />
          </View>
          <Caption tone="default">{metric.score}/100</Caption>
        </View>
      )}
      <Body>{metric.summary}</Body>
      {metric.details.map((detail) => (
        <DetailLine key={detail} text={detail} />
      ))}
    </Card>
  );
}

// пункты проверок начинаются с «Плюс:», «Минус:», «Внимание:», «Опасно:» —
// по ним подсвечиваем строку, а саму метку убираем в значок
const DETAIL_PREFIXES = [
  { prefix: "Опасно:", level: "critical", Icon: X },
  { prefix: "Минус:", level: "critical", Icon: X },
  { prefix: "Внимание:", level: "warning", Icon: Circle },
  { prefix: "Плюс:", level: "positive", Icon: Check },
] as const;

function DetailLine({ text }: { text: string }) {
  const theme = useTheme();
  const match = DETAIL_PREFIXES.find((entry) => text.startsWith(entry.prefix));
  const level = match?.level ?? implicitDetailLevel(text);
  const color = toneColors(theme)[level];
  const Icon = match?.Icon ?? (level === "positive" ? Check : level === "critical" ? X : Circle);

  return (
    <View style={styles.rule}>
      <View style={[styles.ruleIcon, { backgroundColor: color.soft }]}>
        <Icon color={color.strong} size={16} />
      </View>
      <Body style={styles.flex}>{match ? capitalize(text.slice(match.prefix.length).trim()) : text}</Body>
    </View>
  );
}

function implicitDetailLevel(text: string): "positive" | "neutral" | "warning" | "critical" {
  const normalized = text.toLowerCase();

  if (
    normalized.includes("не соответствует") ||
    normalized.includes("для другого вида") ||
    normalized.includes("обнаружены указанные аллергены") ||
    normalized.includes("не найдено сочетание") ||
    normalized.includes("выходит за базовый диапазон")
  ) {
    return "critical";
  }

  if (
    normalized.includes("точно соответствует") ||
    normalized.includes("предназначен для этого вида") ||
    normalized.includes("совпадений с указанными аллергиями не найдено") ||
    normalized.includes("заявлен как полнорационный") ||
    normalized.includes("заявлен для всех возраст") ||
    normalized.includes("назначение рациона совпадает") ||
    normalized.includes("маркировка назначения совпадает") ||
    normalized.includes("найдены компоненты поддержки") ||
    normalized.includes("состав содержит выраженную комбинацию") ||
    normalized.includes("в обычных пределах")
  ) {
    return "positive";
  }

  if (
    normalized.includes("не подтвержден") ||
    normalized.includes("не хватает") ||
    normalized.includes("не указано") ||
    normalized.includes("не посчитать") ||
    normalized.includes("не распознан")
  ) {
    return "warning";
  }

  return "neutral";
}

function capitalize(value: string) {
  return value.charAt(0).toUpperCase() + value.slice(1);
}

function UsageGuidance({ guidance }: { guidance: Recommendation["usage_guidance"] }) {
  const theme = useTheme();
  const colors = toneColors(theme);

  return (
    <View style={styles.gap}>
      <Emphasis>{guidance.title}</Emphasis>
      <Body tone="muted">{guidance.frequency}</Body>
      {guidance.items.map((item) => (
        <View key={`${item.title}-${item.text}`} style={[styles.usageItem, { borderLeftColor: colors[item.level].strong }]}>
          <Emphasis>{item.title}</Emphasis>
          <Body>{item.text}</Body>
        </View>
      ))}
    </View>
  );
}

function RuleList({ rules }: { rules: Recommendation["rule_results"] }) {
  const theme = useTheme();
  const colors = toneColors(theme);

  return (
    <View style={styles.gap}>
      {rules.map((rule) => {
        const calculatedLevel = rule.level ?? levelFromDelta(rule.score_delta);
        const level = !rule.passed && calculatedLevel === "neutral" ? "critical" : calculatedLevel;
        const Icon = level === "positive" ? Check : level === "critical" ? X : Circle;
        const color = colors[level as keyof typeof colors] ?? colors.neutral;
        return (
          <View key={rule.code} style={styles.rule}>
            <View style={[styles.ruleIcon, { backgroundColor: color.soft }]}>
              <Icon color={color.strong} size={16} />
            </View>
            <View style={styles.flex}>
              <Body>{rule.message}</Body>
              <Caption style={{ color: color.strong }}>{impactNames[level] ?? "учтено"}</Caption>
            </View>
          </View>
        );
      })}
    </View>
  );
}

function toneColors(theme: Theme) {
  return {
    positive: { strong: theme.positive, soft: theme.positiveSoft },
    neutral: { strong: theme.secondaryText, soft: theme.cardMuted },
    warning: { strong: theme.warning, soft: theme.warningSoft },
    critical: { strong: theme.destructive, soft: theme.destructiveSoft },
  };
}

function statusColor(theme: Theme, status: AnalysisMetric["status"]) {
  const colors = toneColors(theme);
  if (status === "good") return colors.positive;
  if (status === "mixed") return colors.warning;
  if (status === "poor") return colors.critical;
  return colors.neutral;
}

const styles = StyleSheet.create({
  header: { gap: space.sm },
  headerWide: { flexDirection: "row", alignItems: "flex-start", justifyContent: "space-between", gap: space.xl },
  headerCopy: { flex: 1, gap: space.sm },
  closeButton: { alignSelf: "flex-start" },
  metricGrid: { flexDirection: "row", flexWrap: "wrap", gap: space.lg },
  metricCard: { width: "100%" },
  metricCardWide: { flexGrow: 1, flexBasis: 360, width: "auto" },
  verdict: { padding: space.xxl },
  verdictLayout: { gap: space.xl },
  verdictLayoutWide: { flexDirection: "row", alignItems: "center" },
  verdictCopy: { flex: 1, gap: space.md },
  evidenceCard: { width: 190, minHeight: 150, borderRadius: radius.lg, padding: space.lg, justifyContent: "center", alignItems: "center", gap: space.xs, boxShadow: "none" },
  evidenceScore: { fontSize: 40, lineHeight: 44 },
  inline: { flexDirection: "row", alignItems: "center", gap: space.sm },
  gap: { gap: space.md },
  flex: { flex: 1 },
  metricHead: { flexDirection: "row", alignItems: "center", gap: space.md },
  badge: { borderRadius: radius.pill, paddingHorizontal: space.md, paddingVertical: 2 },
  scoreRow: { flexDirection: "row", alignItems: "center", gap: space.md },
  track: { flex: 1, height: 8, borderRadius: radius.pill, overflow: "hidden" },
  fill: { height: "100%", borderRadius: radius.pill },
  usageItem: { borderLeftWidth: 3, paddingLeft: space.md, gap: 2 },
  rule: { flexDirection: "row", gap: space.md, alignItems: "flex-start" },
  ruleIcon: { width: 28, height: 28, borderRadius: 14, alignItems: "center", justifyContent: "center", marginTop: 2 },
  line: { flexDirection: "row", alignItems: "center", gap: space.md, paddingVertical: space.sm, borderBottomWidth: StyleSheet.hairlineWidth },
  ingredient: { gap: 2 },
});
