export function petDiarySummary(
  history: readonly { occurred_at: string }[], plans: readonly { due_at: string }[], now = new Date(),
) {
  const sameDay = (timestamp: string) => {
    const date = new Date(timestamp);
    return date.getFullYear() === now.getFullYear() && date.getMonth() === now.getMonth() && date.getDate() === now.getDate();
  };
  return { events: history.filter((entry) => sameDay(entry.occurred_at)).length
    + plans.filter((entry) => sameDay(entry.due_at)).length, reminders: plans.length };
}
