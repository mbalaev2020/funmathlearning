from django.contrib.auth import get_user_model
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import GardenState, LoginStreak
from .services import ensure_user_tree_assignments

User = get_user_model()


@receiver(post_save, sender=User)
def create_gamification_data(sender, instance, created, **kwargs):
    if not created:
        return

    LoginStreak.objects.get_or_create(user=instance)
    GardenState.objects.get_or_create(user=instance)
    ensure_user_tree_assignments(instance)
