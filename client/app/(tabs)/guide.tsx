import { useState } from "react";
import { useRouter, type Href } from "expo-router";
import { Linking, Pressable, StyleSheet, Text, useWindowDimensions, View } from "react-native";

import { Activity, BookOpen, Check, ChevronRight, FlaskConical, HeartPulse, PawPrint, Scale, Utensils, X, type LucideIcon } from "@/components/icons";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Choice } from "@/components/ui/Choice";
import { Screen } from "@/components/ui/Screen";
import { Body, Caption, Display, Emphasis, Title } from "@/components/ui/Text";
import { TextField } from "@/components/ui/TextField";
import { radius, space } from "@/constants/tokens";
import { findGuideTopics, guideTopics, guideTour, type GuideTopic, type GuideTopicId } from "@/lib/guide";
import { useTheme } from "@/lib/theme";

const icons: Record<GuideTopicId, LucideIcon> = {
  weight: Scale, energy: Utensils, label: BookOpen, minerals: FlaskConical, rules: Activity, limits: HeartPulse,
};
const modes = [{ value: "knowledge", label: "О питании и здоровье" }, { value: "tour", label: "Как пользоваться Лапой" }] as const;

export default function GuideScreen() {
  const theme = useTheme();
  const wide = useWindowDimensions().width >= 1120;
  const [mode, setMode] = useState<"knowledge" | "tour">("knowledge");
  const [query, setQuery] = useState("");
  const [topicId, setTopicId] = useState<GuideTopicId | null>(null);
  const [step, setStep] = useState(0);
  const topic = guideTopics.find((item) => item.id === topicId);
  const topics = findGuideTopics(query);

  return <Screen key={topicId ?? mode} maxWidth={1120}>
    {topic ? <>
      <Button title="← Все темы" variant="plain" style={styles.start} onPress={() => setTopicId(null)} />
      <Caption>СПРАВОЧНИК · {guideTopics.findIndex((item) => item.id === topic.id) + 1} / {guideTopics.length}</Caption>
      <Display>{topic.title}</Display>
      <Body tone="muted">{topic.intro}</Body>
      <TopicDemo topic={topic.id} />
      <Card>
        <Title>Главное по теме</Title>
        {topic.facts.map((fact, index) => <View key={fact.title} style={styles.fact}>
          <NumberBadge value={index + 1} />
          <View style={styles.grow}><Emphasis>{fact.title}</Emphasis><Body style={styles.factText}>{fact.text}</Body></View>
        </View>)}
      </Card>
      <View style={[styles.grid, !wide && styles.stack]}>
        <Card style={[styles.half, { backgroundColor: theme.positiveSoft }]}>
          <View style={styles.inline}><Check size={22} color={theme.positive} /><Emphasis>Что поможет</Emphasis></View>
          <Body>{topic.takeaway}</Body>
        </Card>
        <Card style={[styles.half, { backgroundColor: theme.warningSoft }]}>
          <View style={styles.inline}><X size={22} color={theme.warning} /><Emphasis>Чего избегать</Emphasis></View>
          <Body>{topic.caution}</Body>
        </Card>
      </View>
      <Card><Caption>КАК ЭТО СВЯЗАНО С ЛАПОЙ</Caption><Body>{topic.inLapa}</Body></Card>
      <SourceList topic={topic} />
      <View style={styles.inline}>
        <Button title="К темам" variant="secondary" onPress={() => setTopicId(null)} />
        {guideTopics.findIndex((item) => item.id === topic.id) < guideTopics.length - 1 ?
          <Button title="Следующая тема" icon={ChevronRight} variant="plain"
            onPress={() => setTopicId(guideTopics[guideTopics.findIndex((item) => item.id === topic.id) + 1].id)} /> : null}
      </View>
    </> : <>
      <Display>Справочник</Display>
      <Choice value={mode} options={modes} onChange={setMode} />
      {mode === "tour" ? <ServiceTour step={step} onStep={setStep} wide={wide} /> : <>
        <View style={[styles.hero, { backgroundColor: theme.tint }]}>
          <View style={styles.grow}>
            <Text style={[styles.heroOverline, { fontFamily: theme.fonts.bodyStrong, color: theme.accent }]}>О ПИТАНИИ И ЗДОРОВЬЕ</Text>
            <Text style={[styles.heroTitle, { fontFamily: theme.fonts.display, color: theme.onTint }]}>{"О питании, весе\nи здоровье питомца"}</Text>
            <Text style={[styles.heroText, { fontFamily: theme.fonts.body, color: theme.onTint }]}>Что учитывать при выборе корма, как следить за весом и понимать результаты анализа.</Text>
          </View>
          {wide ? <View style={styles.heroSymbols}>
            {[BookOpen, Utensils, Scale].map((Icon, index) => <View key={index} style={[styles.heroSymbol, { backgroundColor: index === 1 ? theme.accent : "rgba(255,255,255,0.10)" }]}>
              <Icon size={30} color={index === 1 ? theme.text : theme.onTint} />
            </View>)}
          </View> : null}
        </View>
        <TextField label="Найти тему" placeholder="Например, порция, кальций или правила" value={query} onChangeText={setQuery} autoCorrect={false} />
        <View style={styles.grid}>
          {topics.map((item) => {
            const Icon = icons[item.id];
            return <Pressable key={item.id} accessibilityRole="button" accessibilityLabel={`Открыть тему: ${item.title}`}
              onPress={() => setTopicId(item.id)} style={({ pressed }) => [styles.topicWrap, wide ? styles.twoColumns : styles.full, pressed && { opacity: 0.75 }]}>
              <Card style={styles.topic}>
                <View style={styles.topicTop}><View style={[styles.topicIcon, { backgroundColor: theme.accentSoft }]}><Icon size={25} color={theme.text} /></View>
                  <Caption>0{guideTopics.findIndex((entry) => entry.id === item.id) + 1}</Caption></View>
                <Title>{item.title}</Title>
                <Body tone="muted">{item.question}</Body>
                <View style={[styles.inline, styles.topicLink]}><Caption tone="default">Разобраться</Caption><ChevronRight size={17} color={theme.text} /></View>
              </Card>
            </Pressable>;
          })}
        </View>
        {!topics.length ? <Card><Title>Тема не найдена</Title><Body>Попробуйте другое слово.</Body><Button title="Сбросить поиск" variant="secondary" style={styles.start} onPress={() => setQuery("")} /></Card> : null}
        <Caption>Источники указаны внутри тем. Научные рекомендации и собственные правила приложения обозначены отдельно.</Caption>
      </>}
    </>}
  </Screen>;
}

function NumberBadge({ value }: { value: number }) {
  const theme = useTheme();
  return <View style={[styles.number, { backgroundColor: theme.accentSoft }]}><Emphasis>{String(value).padStart(2, "0")}</Emphasis></View>;
}

function TopicDemo({ topic }: { topic: GuideTopicId }) {
  const theme = useTheme();
  if (topic === "energy") return <PortionExample />;
  if (topic === "rules") return <RuleExample />;
  if (topic === "label") return <LabelExample />;
  if (topic === "weight") return <Card>
    <Caption>ПРИМЕР · НЕ ДАННЫЕ ВАШЕГО ПИТОМЦА</Caption>
    <Title>Как выглядит изменение веса</Title>
    <View style={styles.chart} accessibilityLabel="Учебный пример: вес меняется с 4,3 до 4,8 килограмма за пять измерений">
      {[4.3, 4.4, 4.4, 4.6, 4.8].map((value, index) => <View key={index} style={styles.barColumn}>
        <Caption tone="default">{String(value).replace(".", ",")} кг</Caption>
        <View style={[styles.bar, { height: 42 + (value - 4.3) * 120, backgroundColor: index === 4 ? theme.tint : theme.accent }]} />
        <Caption>{index + 1}-й замер</Caption>
      </View>)}
    </View>
    <View style={[styles.demoNote, { backgroundColor: theme.cardMuted }]}><Body>4,3 → 4,8 кг: изменение +0,5 кг. По этому графику нельзя поставить диагноз или определить идеальный вес.</Body></View>
  </Card>;
  if (topic === "minerals") return <Card>
    <Caption>ПРИМЕР · ОДИН ПРОДУКТ, ОДИНАКОВЫЕ ЕДИНИЦЫ</Caption>
    <View style={styles.formulaRow}>
      <Stat value="1,5 г" label="кальций на 100 г" />
      <Title>÷</Title><Stat value="1,1 г" label="фосфор на 100 г" /><Title>=</Title><Stat value="1,36 : 1" label="соотношение Ca : P" />
    </View>
    <Body tone="muted">Наличие соотношения ещё не подтверждает достаточное количество минералов и пригодность рациона.</Body>
  </Card>;
  return <Card>
    <Caption>ДВА РАЗНЫХ ВОПРОСА</Caption>
    <View style={styles.grid}>
      <View style={[styles.compare, { backgroundColor: theme.accentSoft }]}><Title>Что написано?</Title><Body>Состав, назначение, цифры на этикетке.</Body></View>
      <View style={[styles.compare, { backgroundColor: theme.cardMuted }]}><Title>Что происходит?</Title><Body>Аппетит, вес, самочувствие и история здоровья.</Body></View>
    </View>
    <Caption>Карточка товара отвечает на первый вопрос. Для второго нужны наблюдения и оценка животного.</Caption>
  </Card>;
}

function Stat({ value, label }: { value: string; label: string }) {
  return <View style={styles.stat}><Title>{value}</Title><Caption>{label}</Caption></View>;
}

function PortionExample() {
  const theme = useTheme();
  const [weight, setWeight] = useState("4");
  const [kcal, setKcal] = useState("400");
  const kg = Number(weight.replace(",", "."));
  const density = Number(kcal.replace(",", "."));
  const valid = kg > 0 && kg <= 200 && density > 0 && density <= 1500;
  const rer = 70 * kg ** 0.75;
  const daily = Math.round(rer * 1.2);
  const grams = valid ? new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 1 }).format(daily * 100 / density) : "—";
  return <Card>
    <Caption>ПОПРОБУЙТЕ НА ПРИМЕРЕ</Caption>
    <Title>Как калорийность влияет на порцию</Title>
    <Body tone="muted">Пример взрослой стерилизованной кошки с обычной активностью: коэффициент в Лапе — 1,2. Один полнорационный корм, без лакомств.</Body>
    <View style={styles.grid}>
      <View style={styles.input}><TextField label="Вес в примере, кг" keyboardType="decimal-pad" value={weight} onChangeText={setWeight} /></View>
      <View style={styles.input}><TextField label="Корм, ккал на 100 г" keyboardType="decimal-pad" value={kcal} onChangeText={setKcal} /></View>
    </View>
    <View style={[styles.demoNote, { backgroundColor: theme.accentSoft }]} accessibilityLiveRegion="polite">
      {valid ? <>
        <Caption tone="default">70 × {weight}⁰·⁷⁵ ≈ {Math.round(rer)} ккал покоя</Caption>
        <Caption tone="default">{Math.round(rer)} × 1,2 ≈ {daily} ккал в сутки</Caption>
        <Title>{grams} г в сутки</Title>
        <Body>{daily} ÷ {kcal} × 100 = {grams} г</Body>
      </> : <Body>Введите вес от 0 до 200 кг и калорийность от 0 до 1500 ккал/100 г, исключая ноль. Это границы учебного примера, а не нормы.</Body>}
    </View>
    <Caption>Пример не сохраняется в профиль. Это объяснение формулы, а не программа похудения.</Caption>
  </Card>;
}

function RuleExample() {
  const theme = useTheme();
  const [species, setSpecies] = useState("cat");
  const same = species === "cat";
  return <Card>
    <Caption>ПОПРОБУЙТЕ ПЕРЕКЛЮЧИТЬ ПИТОМЦА</Caption>
    <Title>Подойдёт ли кошачий корм собаке?</Title>
    <Choice label="В учебном примере" value={species} onChange={setSpecies} options={[{ value: "cat", label: "Кошка" }, { value: "dog", label: "Собака" }]} />
    <View style={styles.flow}>
      {["Данные корма", "Проверка вида", "Пояснение"].map((label, index) => <View key={label} style={styles.flowStep}><NumberBadge value={index + 1} /><Caption tone="default">{label}</Caption></View>)}
    </View>
    <View style={[styles.demoNote, { backgroundColor: same ? theme.positiveSoft : theme.destructiveSoft }]} accessibilityLiveRegion="polite">
      <View style={styles.inline}>{same ? <Check color={theme.positive} size={23} /> : <X color={theme.destructive} size={23} />}<Emphasis>{same ? "Вид совпадает" : "Несовпадение вида — не подходит"}</Emphasis></View>
      <Body>{same ? "Пройдена только одна проверка. Возраст, аллергии и остальные условия ещё нужно проверить." : "Положительные признаки состава не отменяют это ограничение. Сам корм по-прежнему отмечен как продукт для кошек."}</Body>
    </View>
    <Caption>Упрощённая демонстрация одного правила. Настройки ваших питомцев не меняются.</Caption>
  </Card>;
}

function LabelExample() {
  const theme = useTheme();
  const [answer, setAnswer] = useState<string | null>(null);
  return <Card>
    <Caption>ВОПРОС ПО ТЕМЕ</Caption><Title>«Мясо первое в составе — значит корм точно подходит»?</Title>
    <View style={styles.inline}>
      <Button title="Да" variant={answer === "yes" ? "primary" : "secondary"} onPress={() => setAnswer("yes")} />
      <Button title="Нет" variant={answer === "no" ? "primary" : "secondary"} onPress={() => setAnswer("no")} />
    </View>
    {answer ? <View style={[styles.demoNote, { backgroundColor: theme.accentSoft }]} accessibilityLiveRegion="polite">
      <Emphasis>{answer === "no" ? "Верно: одного признака мало" : "Одного признака недостаточно"}</Emphasis>
      <Body>Даже такой продукт нужно проверить по виду животного, возрасту и полноценности. По одной позиции состава нельзя установить баланс всего рациона.</Body>
    </View> : <Caption>Выберите ответ — появится объяснение.</Caption>}
  </Card>;
}

function SourceList({ topic }: { topic: GuideTopic }) {
  const theme = useTheme();
  const [failed, setFailed] = useState(false);
  return <Card><Title>Откуда эти сведения</Title>
    <Caption>{topic.id === "rules" ? "Принципы питания — из источников ниже. Схема проверок и шкала баллов — реализация приложения." : "Краткий пересказ для знакомства с темой. Полные материалы доступны по ссылкам; оригиналы на английском."}</Caption>
    {topic.sources.map((source) => <Pressable key={source.url} accessibilityRole="link" accessibilityLabel={`Открыть источник: ${source.name}`}
      onPress={() => { setFailed(false); void Linking.openURL(source.url).catch(() => setFailed(true)); }}
      style={({ pressed }) => [styles.source, { borderTopColor: theme.separator, opacity: pressed ? 0.7 : 1 }]}>
      <View style={styles.grow}><Emphasis>{source.name} ↗</Emphasis><Caption style={styles.factText}>{source.note}</Caption></View>
    </Pressable>)}
    {failed ? <Body tone="danger">Не удалось открыть источник. Попробуйте ещё раз.</Body> : null}
  </Card>;
}

function ServiceTour({ step, onStep, wide }: { step: number; onStep: (value: number) => void; wide: boolean }) {
  const theme = useTheme();
  const router = useRouter();
  const item = guideTour[step];
  const tourIcons = [PawPrint, FlaskConical, BookOpen, Utensils, Scale, HeartPulse];
  const Icon = tourIcons[step];
  return <>
    <Title>С чего начать</Title>
    <Body tone="muted">Посмотрите, как устроена Лапа: от добавления питомца до рациона и записей о здоровье. Шаги можно открывать в любом порядке.</Body>
    <View style={styles.tourSteps} accessibilityRole="radiogroup" accessibilityLabel="Шаг знакомства">
      {guideTour.map((entry, index) => <Pressable key={entry.section} accessibilityRole="radio" accessibilityLabel={`Шаг ${index + 1}: ${entry.section}`}
        accessibilityState={{ checked: step === index }} aria-checked={step === index} onPress={() => onStep(index)}
        style={[styles.tourTab, { backgroundColor: step === index ? theme.tint : theme.card, borderColor: theme.ruleStrong }]}>
        <Text style={{ fontFamily: theme.fonts.bodyStrong, color: step === index ? theme.onTint : theme.text }}>{index + 1}. {entry.section}</Text>
      </Pressable>)}
    </View>
    <Card key={step}>
      <View style={styles.inline}><View style={[styles.topicIcon, { backgroundColor: theme.accentSoft }]}><Icon size={26} color={theme.text} /></View><Caption>ШАГ {step + 1} ИЗ {guideTour.length}</Caption></View>
      <Display style={styles.tourTitle}>{item.title}</Display>
      <View style={[styles.grid, !wide && styles.stack]}>
        <View style={[styles.compare, { backgroundColor: theme.cardMuted }]}><Emphasis>Что сделать</Emphasis><Body>{item.action}</Body></View>
        <View style={[styles.compare, { backgroundColor: theme.accentSoft }]}><Emphasis>Зачем</Emphasis><Body>{item.why}</Body></View>
      </View>
      <View style={styles.fact}><Check size={24} color={theme.positive} /><Body style={styles.grow}>{item.result}</Body></View>
      <Button title={`Открыть «${item.section}»`} variant="secondary" style={styles.start} onPress={() => router.push(item.route as Href)} />
    </Card>
    <View style={styles.tourNav}><Button title="Назад" variant="plain" disabled={step === 0} onPress={() => onStep(step - 1)} />
      <Caption>{step + 1} / {guideTour.length}</Caption>
      <Button title={step === guideTour.length - 1 ? "К началу" : "Дальше"} icon={ChevronRight} onPress={() => onStep(step === guideTour.length - 1 ? 0 : step + 1)} />
    </View>
  </>;
}

const styles = StyleSheet.create({
  start: { alignSelf: "flex-start" }, grow: { flex: 1, minWidth: 0 },
  inline: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", gap: space.md },
  grid: { flexDirection: "row", flexWrap: "wrap", gap: space.lg }, stack: { flexDirection: "column" },
  half: { flex: 1, minWidth: 0 }, full: { width: "100%" }, twoColumns: { width: "48.5%", flexGrow: 1 },
  hero: { borderRadius: radius.lg, padding: space.xxxl, gap: space.xl, flexDirection: "row", alignItems: "center" },
  heroOverline: { fontSize: 11, letterSpacing: 1.8, marginBottom: space.md },
  heroTitle: { fontSize: 31, lineHeight: 39 }, heroText: { fontSize: 14, lineHeight: 22, marginTop: space.lg, opacity: 0.8 },
  heroSymbols: { flexDirection: "row", gap: space.sm, transform: [{ rotate: "-8deg" }] },
  heroSymbol: { width: 62, height: 84, borderRadius: 24, alignItems: "center", justifyContent: "center" },
  topicWrap: { minWidth: 0 }, topic: { flex: 1, gap: space.md },
  topicTop: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  topicIcon: { width: 48, height: 48, borderRadius: 17, alignItems: "center", justifyContent: "center" },
  topicLink: { marginTop: space.sm }, fact: { flexDirection: "row", alignItems: "flex-start", gap: space.lg, marginTop: space.md },
  factText: { marginTop: space.sm }, number: { width: 40, height: 40, borderRadius: 14, alignItems: "center", justifyContent: "center" },
  chart: { flexDirection: "row", alignItems: "flex-end", gap: space.sm, paddingVertical: space.lg },
  barColumn: { flex: 1, alignItems: "center", gap: space.sm }, bar: { width: "65%", borderRadius: 10 },
  demoNote: { padding: space.xl, borderRadius: radius.md, gap: space.md },
  formulaRow: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", justifyContent: "space-around", gap: space.md, paddingVertical: space.xl },
  stat: { alignItems: "center", gap: space.sm }, input: { flex: 1, minWidth: 180 },
  flow: { flexDirection: "row", flexWrap: "wrap", justifyContent: "space-between", gap: space.md, paddingVertical: space.lg },
  flowStep: { gap: space.sm, alignItems: "center", flex: 1, minWidth: 80 },
  compare: { flex: 1, minWidth: 220, borderRadius: radius.md, padding: space.xl, gap: space.md },
  source: { borderTopWidth: 1, paddingVertical: space.md, flexDirection: "row" },
  tourSteps: { flexDirection: "row", flexWrap: "wrap", gap: space.sm },
  tourTab: { borderWidth: 1, borderRadius: radius.pill, paddingHorizontal: space.lg, paddingVertical: space.md },
  tourTitle: { fontSize: 32, lineHeight: 39 },
  tourNav: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: space.md },
});
