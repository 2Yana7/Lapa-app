from django.contrib import admin
from django.db import connection
from django.http import JsonResponse
from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenBlacklistView, TokenRefreshView

from apps.pets.api import PetViewSet, WeightRecordViewSet
from apps.care.api import CareEventViewSet
from apps.reminders.api import ReminderViewSet
from apps.nutrition.api import FoodViewSet
from apps.nutrition.feeding_api import FeedingPlanViewSet
from apps.recommendations.api import AnalysisViewSet
from apps.users.api import LoginView, MeView, RegisterView, ResendCodeView, VerifyEmailView
from apps.users.api import RequestPasswordResetView, ConfirmPasswordResetView


def health(_request):
    # для проверки после выкладки: процесс жив и база отвечает
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
    return JsonResponse({"ok": True})


router = DefaultRouter()
router.register("pets", PetViewSet, basename="pet")
router.register("weight-records", WeightRecordViewSet, basename="weight-record")
router.register("care-events", CareEventViewSet, basename="care-event")
router.register("reminders", ReminderViewSet, basename="reminder")
router.register("foods", FoodViewSet, basename="food")
router.register("feeding-plans", FeedingPlanViewSet, basename="feeding-plan")
router.register("analyses", AnalysisViewSet, basename="analysis")

from apps.users.privacy_api import PrivacyDocumentView, DeleteAccountView

urlpatterns = [
    path("api/privacy/", PrivacyDocumentView.as_view()),
    path("api/auth/delete-account/", DeleteAccountView.as_view()),
    path("admin/", admin.site.urls),
    path("api/health/", health, name="health"),
    path("api/", include(router.urls)),
    path("api/auth/register/", RegisterView.as_view(), name="register"),
    path("api/auth/login/", LoginView.as_view(), name="login"),
    path("api/auth/password-reset/", RequestPasswordResetView.as_view(), name="password-reset"),
    path("api/auth/password-reset/confirm/", ConfirmPasswordResetView.as_view(), name="password-reset-confirm"),
    path("api/auth/refresh/", TokenRefreshView.as_view(), name="token-refresh"),
    path("api/auth/logout/", TokenBlacklistView.as_view(), name="logout"),
    path("api/auth/me/", MeView.as_view(), name="me"),
    path("api/auth/verify-email/", VerifyEmailView.as_view(), name="verify-email"),
    path("api/auth/resend-code/", ResendCodeView.as_view(), name="resend-code"),
    path("api-auth/", include("rest_framework.urls")),
]


