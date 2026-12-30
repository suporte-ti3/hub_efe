from rest_framework.routers import DefaultRouter

from .api import EmpresaViewSet, QuestionarioViewSet

router = DefaultRouter()
router.register("empresas", EmpresaViewSet, basename="empresa")
router.register("questionarios", QuestionarioViewSet, basename="questionario")

urlpatterns = router.urls
