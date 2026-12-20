from django.conf import settings
from django.contrib.auth import get_user_model
from datetime import timedelta
from django.db import IntegrityError
from rest_framework.exceptions import AuthenticationFailed
from django.utils import timezone
from rest_framework_simplejwt.authentication import JWTAuthentication
from .models import AccountPrivacy

VERSION = "2026-12-13"

def demo_enabled():
    return bool(settings.DEBUG and getattr(settings, "LEGAL_DEMO_MODE", False) and not getattr(settings, "LEGAL_DOCUMENTS_APPROVED", False))

def document():
    if demo_enabled():
        return demo_document()

    name = getattr(settings, "LEGAL_OPERATOR_NAME", "")
    address = getattr(settings, "LEGAL_OPERATOR_ADDRESS", "")
    email = getattr(settings, "LEGAL_CONTACT_EMAIL", "")
    ready = bool(name.strip() and address.strip() and email.strip())
    return {"version": VERSION, "ready": ready, "operator": name, "address": address, "email": email,
        "text": f"""Обработка персональных данных в «Лапе»
Версия {VERSION}
Оператор: {name or '[ФИО или наименование оператора не заполнено]'}
Адрес: {address or '[адрес оператора не заполнен]'}
Обращения: {email or '[контакт не заполнен]'}

Цель: создание и обслуживание аккаунта, сохранение профилей питомцев и истории ухода, предоставление функций приложения, отправка кодов доступа и служебных предупреждений.
Данные: имя пользователя, email, хеш пароля, сведения о согласии и активности, введённые пользователем записи и фотографии питомцев. Сведения о здоровье относятся к питомцам. Не указывайте в заметках сведения о здоровье людей и чужие персональные данные.
Действия: сбор, запись, хранение, использование, изменение, предоставление обслуживающим поставщикам в необходимом объёме и удаление. Обработка автоматизированная. Публичная публикация профилей не предусмотрена.
Согласие действует до отзыва либо удаления аккаунта. При двух годах отсутствия активности отправляется предупреждение. Удаление возможно не ранее чем через 30 дней после него; за 7 дней направляется повторное письмо. Возвращение в приложение отменяет удаление. Не получив подтверждения отправки первого письма, система не запускает срок удаления. Это выбранный порядок сервиса, а не установленный законом двухлетний срок.
Вы вправе запросить информацию об обработке и предоставлении данных, исправление, прекращение обработки и удаление при отсутствии иных законных оснований, отозвать согласие и обжаловать действия оператора в НЦЗПД. Для обращения используйте контакт выше. Отозвать согласие на работу аккаунта можно также его удалением в настройках. Отказ от согласия означает, что аккаунт не создаётся. Рекламные рассылки этим согласием не разрешаются.
Поставщики, страны хранения, условия трансграничной передачи и сроки удаления из резервных копий должны быть заполнены оператором перед открытием регистрации.
"""}

def registration_ready(request=None):
    if demo_enabled():
        # учебная регистрация доступна только при обращении с этой машины
        return bool(request is not None and request.META.get("REMOTE_ADDR") in {"127.0.0.1", "::1"} and request.get_host().split(":")[0] in {"127.0.0.1", "localhost"})
    return document()["ready"] and getattr(settings, "LEGAL_DOCUMENTS_APPROVED", False)

def touch(user):
    now = timezone.now()
    # чтение в autocommit не держит транзакцию до последующей записи
    # это устраняет конфликт обновления блокировок при параллельных GET в SQLite
    record = AccountPrivacy.objects.filter(user_id=user.pk).values(
        "last_seen_at", "warned_at", "reminded_at"
    ).first()
    if record is None:
        try:
            AccountPrivacy.objects.create(user_id=user.pk, last_seen_at=now)
        except IntegrityError:
            # другой запрос мог уже создать запись, либо аккаунт был удалён
            if not get_user_model().objects.filter(pk=user.pk).exists():
                raise AuthenticationFailed("Аккаунт удалён. Войдите заново.")
        return
    # для двухлетнего срока точности до пяти минут достаточно
    # предупреждение об удалении отменяется сразу при первом запросе
    if record["last_seen_at"] >= now - timedelta(minutes=5) and record["warned_at"] is None and record["reminded_at"] is None:
        return
    AccountPrivacy.objects.filter(user_id=user.pk).update(
        last_seen_at=now, warned_at=None, reminded_at=None
    )


def erase(user):
    from rest_framework_simplejwt.token_blacklist.models import OutstandingToken
    OutstandingToken.objects.filter(user=user).delete()
    user.delete()

class ActivityJWTAuthentication(JWTAuthentication):
    def authenticate(self, request):
        result = super().authenticate(request)
        if result:
            touch(result[0])
        return result


def demo_document():
    name = getattr(settings, "LEGAL_OPERATOR_NAME", "") or "Оператор демонстрационного проекта"
    email = getattr(settings, "LEGAL_CONTACT_EMAIL", "") or "privacy@example.invalid"
    return {"version": "demo-2026-12-13", "ready": False, "mode": "demo", "operator": name, "email": email, "text": f"""Условия использования учебного прототипа «Лапа»
Демонстрационная редакция от 13.12.2026

«Лапа» — учебная система персонализированного ухода за домашними животными.
Разработчик: {name}. Контактная почта: {email}.

Система позволяет создавать профили питомцев, вести историю веса и ухода, планировать события и анализировать состав кормов. Расчёты и рекомендации имеют информационный характер и не заменяют консультацию ветеринарного врача.
Для демонстрации используйте вымышленные сведения о питомцах и принадлежащие вам тестовые аккаунты. Не загружайте чужие персональные данные.

Обработка данных
Для работы аккаунта используются имя пользователя, электронная почта, хеш пароля, сведения об активности и согласии, а также записи, которые пользователь сохраняет в приложении.
Эти сведения нужны для авторизации, сохранения данных, выполнения расчётов, отправки кодов подтверждения и служебных предупреждений. Рекламные рассылки не предусмотрены. Профили и записи не предназначены для публичного просмотра.
Пользователь может удалить аккаунт и связанные записи через настройки. По вопросам обработки данных можно обратиться на указанную контактную почту.
В прототипе предусмотрен порядок удаления неактивных аккаунтов: после двух лет отсутствия активности — предупреждение за 30 дней и повторное предупреждение минимум за 7 дней до удаления. Возвращение в приложение отменяет удаление. Автоматическая очистка сейчас не включена.

Настоящий текст подготовлен для демонстрации учебного проекта. Перед публичным запуском необходимо уточнить реквизиты оператора, условия работы поставщиков инфраструктуры, трансграничной передачи и удаления резервных копий. Демонстрационная регистрация разрешена только локально и не означает утверждение документов для публичного запуска.
"""}
