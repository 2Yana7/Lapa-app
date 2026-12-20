import { useEffect, useState } from "react";
import { Screen } from "@/components/ui/Screen";
import { Body, Display } from "@/components/ui/Text";
import { api } from "@/lib/api";
export default function PrivacyScreen() {
  const [text, setText] = useState("Загрузка условий…");
  useEffect(() => { api.privacy().then(v => setText((v.ready ? "" : "ПРОЕКТ ДОКУМЕНТА. РЕГИСТРАЦИЯ ЗАКРЫТА.\n\n") + v.text)).catch(() => setText("Не удалось загрузить условия. Проверьте соединение.")); }, []);
  return <Screen safeTop maxWidth={850}><Display>Персональные данные</Display><Body>{text}</Body></Screen>;
}
