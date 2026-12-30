from django.contrib.auth import get_user_model
from django.db.models.signals import post_save
from django.db.models.signals import pre_save
from django.dispatch import receiver

from .models import Profile, UserRole


@receiver(pre_save, sender=get_user_model())
def normalizar_e_proteger_email(sender, instance, **kwargs):
    instance.email = (instance.email or "").strip().lower()
    if instance.email and not instance.username:
        instance.username = instance.email


@receiver(post_save, sender=get_user_model())
def criar_profile_e_papel(sender, instance, created, **kwargs):
    if not created:
        Profile.objects.filter(user=instance).update(email=instance.email)
        return
    Profile.objects.get_or_create(
        user=instance,
        defaults={"nome": instance.get_full_name() or instance.get_username(), "email": instance.email or ""},
    )
    role = UserRole.ADMIN if instance.is_superuser else UserRole.CLIENTE
    UserRole.objects.get_or_create(user=instance, role=role)
