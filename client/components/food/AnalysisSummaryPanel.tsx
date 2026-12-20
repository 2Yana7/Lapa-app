import { Maximize2 } from "@/components/icons";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Body, Caption, Emphasis, Eyebrow, Title } from "@/components/ui/Text";
import { radius, space } from "@/constants/tokens";
import { useTheme, type Theme } from "@/lib/theme";
import type { AnalysisDetail, AnalysisMetric } from "@/lib/types";
import { StyleSheet, View } from "react-native";
import { personalMetrics } from "@/components/food/foodOptions";
import { FavoriteFoodButton } from "@/components/food/FavoriteFoodButton";

type Props = {
  analysis: AnalysisDetail | null;
  onExpand?: () => void;
};

export function AnalysisSummaryPanel({ analysis, onExpand }: Props) {
  const theme = useTheme();

  if (!analysis) {
    return (
      <Card muted style={styles.empty}>
        <Eyebrow>Результат анализа</Eyebrow>
        <Title>Результат появится здесь</Title>
        <Body tone="muted">
          Добавьте сведения о корме и запустите анализ. Здесь появятся результаты и пояснения к ним.
        </Body>
      </Card>
    );
  }

  const report = analysis.analysis_report;
  const tone = toneColor(theme, report.tone);
  const evidence = analysis.usage_guidance.evidence;
  const evidenceLevel = evidence.label.split("·")[0].trim();

  return (
    <View style={styles.panel}>
      <View style={styles.panelHeader}>
        <View style={styles.panelHeading}>
          <Eyebrow>Результат анализа</Eyebrow>
          <Title numberOfLines={2}>{analysis.food.name}</Title>
        </View>
        <View style={styles.headerActions}>
          <FavoriteFoodButton foodId={analysis.food.id} />
          {onExpand ? <Button title="На весь экран" variant="secondary" icon={Maximize2} onPress={onExpand} /> : null}
        </View>
      </View>

      <Card style={[styles.verdict, { backgroundColor: tone.soft, borderColor: tone.border }] }>
        <Emphasis>{report.title}</Emphasis>
        <Body>{report.summary}</Body>
        <View style={styles.evidenceRow}>
          <View>
            <Caption>Распознано данных</Caption>
            <Caption tone="default">{evidenceLevel}</Caption>
          </View>
          <Emphasis>{evidence.score}%</Emphasis>
        </View>
      </Card>

      <View style={styles.metrics}>
        {personalMetrics(report.metrics).map((metric) => (
          <CompactMetric key={metric.code} metric={metric} />
        ))}
      </View>

      <Card>
        <Caption>Как использовать</Caption>
        <Emphasis>{analysis.usage_guidance.title}</Emphasis>
        <Body tone="muted">{analysis.usage_guidance.frequency}</Body>
      </Card>
    </View>
  );
}

function CompactMetric({ metric }: { metric: AnalysisMetric }) {
  const theme = useTheme();
  const color = metricColor(theme, metric.status);

  return (
    <Card style={styles.metric}>
      <View style={styles.metricTop}>
        <Emphasis style={styles.metricLabel}>{metric.label}</Emphasis>
        <Caption style={{ color: color.strong }}>{metric.score === null ? "—" : `${metric.score}/100`}</Caption>
      </View>
      <View style={[styles.track, { backgroundColor: theme.cardMuted }]}>
        <View style={[styles.fill, { width: `${metric.score ?? 0}%`, backgroundColor: color.strong }]} />
      </View>
      <Caption>{metric.summary}</Caption>
    </Card>
  );
}

function toneColor(theme: Theme, tone: AnalysisDetail["analysis_report"]["tone"]) {
  if (tone === "positive") return { soft: theme.positiveSoft, border: theme.positive };
  if (tone === "warning") return { soft: theme.warningSoft, border: theme.warning };
  if (tone === "critical") return { soft: theme.destructiveSoft, border: theme.destructive };
  return { soft: theme.cardMuted, border: theme.separator };
}

function metricColor(theme: Theme, status: AnalysisMetric["status"]) {
  if (status === "good") return { strong: theme.positive };
  if (status === "mixed") return { strong: theme.warning };
  if (status === "poor") return { strong: theme.destructive };
  return { strong: theme.secondaryText };
}

const styles = StyleSheet.create({
  panel: { gap: space.lg },
  empty: { minHeight: 260, justifyContent: "center", boxShadow: "none" },
  panelHeader: { flexDirection: "row", alignItems: "flex-start", justifyContent: "space-between", gap: space.md },
  headerActions: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", justifyContent: "flex-end", gap: space.sm, flexShrink: 1 },
  panelHeading: { flex: 1, gap: space.xs },
  verdict: { borderWidth: 1 },
  evidenceRow: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: space.md, paddingTop: space.md, borderTopWidth: StyleSheet.hairlineWidth, borderTopColor: "rgba(8,11,50,0.15)" },
  metrics: { gap: space.md },
  metric: { padding: space.lg, gap: space.sm },
  metricTop: { flexDirection: "row", alignItems: "center", gap: space.md },
  metricLabel: { flex: 1, fontSize: 15 },
  track: { height: 7, borderRadius: radius.pill, overflow: "hidden" },
  fill: { height: "100%", borderRadius: radius.pill },
});
